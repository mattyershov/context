from pathlib import Path
import sys
import json
import serial
from evdev import InputDevice, list_devices, ecodes
import threading
import time
import gpiozero
import trill_lib as trill
from gpiozero.pins.lgpio import LGPIOFactory
from PySide6.QtCore import QObject, Signal, Property, QThread, Slot, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

gpiozero.Device.pin_factory = LGPIOFactory()

# with open("config.json", "r", encoding="utf-8") as file:
#     config = json.loads(file)

BASE_DIR = Path(__file__).resolve().parent


class RadioWorker(QObject):

    vfo_a_freq = Signal(str)
    vfo_b_freq = Signal(str)

    rx_focus = Signal(str)  # {A, B}
    tx_focus = Signal(str)  # {A, B}

    fil = Signal(str)  # {A, B}
    nr_status = Signal(int)  # {0, 1, 2} (NR is independent of VFO focus)
    mode = Signal(str) # {LSB, USB, CW, CW-R}
    tx_status = Signal(int) # {0, 1}

    def __init__(self, port, baud):
        super().__init__()
        self.port = port
        self.baud = baud
        self.ser = None
        self._lock = threading.Lock()
        self.timer = None
        self._rx_buffer = bytearray()

    @Slot(str)
    def send_cmd(self, cmd):
        if self.ser and self.ser.is_open:
            if not cmd.endswith(";"):
                cmd += ";"
            with self._lock:
                self.ser.write(cmd.encode("ascii"))


    def parse(self, buffer):
        if len(buffer) < 2:
            return

        try:
            match buffer[:2]:
                case "FA":  # VFO A freq
                    freq_a = float(buffer[2:])
                    self.vfo_a_freq.emit(f"{freq_a / 1e3:.3f}")

                case "FB":  # VFO B freq
                    freq_b = float(buffer[2:])
                    self.vfo_b_freq.emit(f"{freq_b / 1e3:.3f}")

                case "FR":  # RX VFO
                    if int(buffer[2:]) == 0:
                        self.rx_focus.emit("A")
                    elif int(buffer[2:]) == 1:
                        self.rx_focus.emit("B")

                case "FT":  # TX VFO
                    if int(buffer[2:]) == 0:
                        self.tx_focus.emit("A")
                    elif int(buffer[2:]) == 1:
                        self.tx_focus.emit("B")

                case "NR":  # Noise Reduction status
                    self.nr_status.emit(int(buffer[2:]))
                
                case "MD": # Mode (differentiation of VFO A vs. B happens later, in RadioBackend)
                    mode = ""
                    match int(buffer[2:]):
                        case 1:
                            mode = "LSB"
                        case 2:
                            mode = "USB"
                        case 3:
                            mode = "CW"
                        case 7:
                            mode = "CW-R"
                        case _:
                            mode = "N"
                    self.mode.emit(mode)

                case "FL":
                    if int(buffer[2:]) == 0:
                        self.fil.emit("A")
                    elif int(buffer[2:]) == 1:
                        self.fil.emit("B")

                case "TX":
                    self.tx_status.emit(int(buffer[2:]))

                case _:
                    pass

        except ValueError:
            pass

    def run(self):
        try:
            self.ser = serial.Serial(self.port, self.baud, timeout=0.1)
            with self._lock:
                self.ser.write(b"AI2;")

            self.timer = QTimer()
            self.timer.timeout.connect(self._read_serial)
            self.timer.start(10) # Fires every 10ms (Replaces time.sleep(0.01))

        except Exception as e:
            print(f"Radio Serial Error: {e}")

    def _read_serial(self):
        if not self.ser or not self.ser.is_open:
            return
        with self._lock:
            if self.ser.in_waiting > 0:
                self._rx_buffer.extend(self.ser.read(self.ser.in_waiting))
        latest_cmds = {}
        
        while b";" in self._rx_buffer:
            cmd_bytes, _, self._rx_buffer = self._rx_buffer.partition(b";")
            cmd_ascii = cmd_bytes.decode("ascii", errors="ignore").strip()
            
            if len(cmd_ascii) >= 2:
                latest_cmds[cmd_ascii[:2]] = cmd_ascii
                
        # Only parse and emit the most recent states to the GUI
        for cmd in latest_cmds.values():
            self.parse(cmd)

    @Slot()
    def stop(self):
        if self.timer:
            self.timer.stop()
        
class TrillWorker(QObject):
    trill_touch_updated = Signal(float)

    def __init__(self, bus=1, tt="bar", addr=0x20):
        super().__init__()
        self.bus = bus
        self.tt = tt
        self.addr = addr
        self.device = None
        self.timer = None
        self._last_pos = None

    @Slot()
    def run(self):
        try:
            self.device = trill.TrillLib(self.bus, self.tt, self.addr)
            self.timer = QTimer()
            self.timer.timeout.connect(self._read_trill_device)
            self.timer.start(16)
        except BaseException as e:
            print(f"Trill I2C Error: {e}")

    def _read_trill_device(self):
        try:
            self.device.readI2C()
            if self.device.getNumTouches() > 0:
                pos = self.device.touchLocation(0)
                if self._last_pos is not None and pos != self._last_pos:
                    delta = pos - self._last_pos
                    self.trill_touch_updated.emit(pos - self._last_pos)
                self._last_pos = pos
            else:
                self._last_pos = None
            
        except OSError as e:
            print(f"Trill Read Error: {e}")
        
    @Slot()
    def stop(self):
        if self.timer:
            self.timer.stop()

class FootswitchWorker(QObject):
    footsw_pressed = Signal(int, str)

    def __init__(self, pin=23, mode="MOL"):
        super().__init__()
        self.footsw_pin = pin
        self.footsw_mode = mode
        self.gpio_switch = gpiozero.Button(self.footsw_pin, pull_up=True, bounce_time=0.05)
        self.gpio_switch.when_pressed = lambda: self.footsw_pressed.emit(1, self.footsw_mode)
        self.gpio_switch.when_released = lambda: self.footsw_pressed.emit(0, self.footsw_mode)

    def stop(self):
        self.gpio_switch.close()

class ShuttleProWorker(QObject):
    jog_moved = Signal(int)         # {-1, +1} (relative)
    # shuttle_moved = Signal(int)     # [-7, +7] (absolute)
    button_pressed = Signal(list)    # [Button ID (0 thru 14), status (1=pressed, 0=released)]

    def __init__(self):
        super().__init__()
        # self.spv2_path = config["shuttleprov2"]["port"]
        self.spv2_path = "/dev/input/by-id/usb-Contour_Design_ShuttlePRO_v2-event-mouse"
        self._last_jog_pos = None
        self.delta = None
        self._is_running = True

    @staticmethod
    def _to_signed_8bit(val):
        """Converts evdev unsigned 8-bit byte (0..255) to signed int (-128..127)."""
        return val - 256 if val > 127 else val

    @Slot()
    def stop(self):
        self._is_running = False

    def run(self):
        if not self.spv2_path:
            return
        
        if not self._is_running:
            return
        try:
            spv2 = InputDevice(self.spv2_path)
            spv2.grab()
            for event in spv2.read_loop():
                
                # Jog
                if event.type == ecodes.EV_REL and event.code == ecodes.REL_DIAL:
                    current_pos = event.value

                    if self._last_jog_pos != None:
                        self.delta = self._to_signed_8bit((current_pos - self._last_jog_pos) & 0xFF)
                        if self.delta != 0:
                            self.jog_moved.emit(self.delta)

                    self._last_jog_pos = current_pos

                # Shuttle
                # elif event.type == ecodes.EV_REL and event.code == ecodes.REL_WHEEL:
                #     self.shuttle_moved.emit(event.value)

                elif event.type == ecodes.EV_KEY:
                    btn_idx = event.code
                    if 256 <= btn_idx <= 270:
                        if event.value == 1:
                            self.button_pressed.emit([btn_idx, 1])
                        elif event.value == 0:
                            self.button_pressed.emit([btn_idx, 0])
        except Exception as e:
            print(f"ShuttlePro Error: {e}")

class RS485Worker(QObject):
    rs485_rx_data_changed = Signal(str)

    def __init__(self, port="/dev/serial0", baud=9600):
        super().__init__()
        self.port = port
        self.baud = baud
        self.ser = None
        self._lock = threading.Lock()
        self.timer = None

    @Slot()
    def run(self):
        try:
            self.ser = serial.Serial(self.port, self.baud, timeout=0.1)
            self.timer = QTimer()
            self.timer.timeout.connect(self._read_rs485)
            self.timer.start(10)

        except Exception as e:
            print(f"RS485 Serial Error: {e}")

    def _read_rs485(self):
        if self.ser.in_waiting > 0:
            with self._lock:
                raw_data = self.ser.read(self.ser.in_waiting)

            if raw_data:
                data = raw_data.decode('ascii', errors="ignore")
                self.rs485_rx_data_changed.emit(data)
            
    @Slot(str)
    def send(self, data):
        if self.ser and self.ser.is_open:
            with self._lock:
                formatted_data = data + '\n'
                self.ser.write(formatted_data.encode('ascii'))
                self.ser.flush()

    @Slot()
    def stop(self):
        if self.timer:
            self.timer.stop()

class RadioBackend(QObject):
    freq_a_changed = Signal(str)
    freq_b_changed = Signal(str)
    rx_focus_changed = Signal(str)
    tx_focus_changed = Signal(str)
    nr_status_changed = Signal(int)
    mode_a_changed = Signal(str)
    mode_b_changed = Signal(str)
    fil_a_changed = Signal(str)
    fil_b_changed = Signal(str)
    mol_status_changed = Signal(int)
    tx_status_changed = Signal(int)

    jog_mode_changed = Signal(int)
    jog_step_changed = Signal(int)

    rs485_rx_data_changed = Signal(str)
    send_rs485_data = Signal(str)

    tx_ant_changed = Signal(int)
    ant0_changed = Signal(str)
    ant1_changed = Signal(str)
    ant2_changed = Signal(str)
    ant3_changed = Signal(str)

    rx_dsp_mode_changed = Signal(int)

    send_cat_cmd = Signal(str)

    def __init__(self, port="/dev/ttyUSB0", baud=115200):
        super().__init__()
        self._freq_a = "00000.000"
        self._freq_b = "00000.000"
        self._rx_focus = "N"
        self._tx_focus = "N"
        self._nr_status = 0
        self._mode_a = "N"
        self._mode_b = "N"
        self._fil_a = "N"
        self._fil_b = "N"
        self._mol_status = 0
        self._tx_status = 1

        self._split_count = 0
        self._jog_mode = 0
        self._jog_steps = [50, 100, 200, 500]
        self._jog_step_idx = 0

        self._tx_ant = 0
        self._ant0 = "N"
        self._ant1 = "N"
        self._ant2 = "N"
        self._ant3 = "N"

        self._rx_dsp_mode = 0

        self.radio_thread = QThread()
        self.shuttlepro_thread = QThread()
        self.rs485_thread = QThread()
        self.trill_thread = QThread()

        self.radio_worker = RadioWorker(port, baud)
        self.shuttlepro_worker = ShuttleProWorker()
        self.footswitch_worker = FootswitchWorker(pin=23)
        self.rs485_worker = RS485Worker()
        self.trill_worker = TrillWorker()

        self.radio_worker.moveToThread(self.radio_thread)
        self.shuttlepro_worker.moveToThread(self.shuttlepro_thread)
        self.rs485_worker.moveToThread(self.rs485_thread)
        self.trill_worker.moveToThread(self.trill_thread)

        self.send_rs485_data.connect(self.rs485_worker.send)

        self.radio_thread.started.connect(self.radio_worker.run)
        self.shuttlepro_thread.started.connect(self.shuttlepro_worker.run)
        self.rs485_thread.started.connect(self.rs485_worker.run)
        self.trill_thread.started.connect(self.trill_worker.run)

        self.radio_worker.vfo_a_freq.connect(self.set_vfo_a)
        self.radio_worker.vfo_b_freq.connect(self.set_vfo_b)
        self.radio_worker.rx_focus.connect(self.set_rx_focus)
        self.radio_worker.tx_focus.connect(self.set_tx_focus)
        self.radio_worker.nr_status.connect(self.set_nr_status)
        self.radio_worker.mode.connect(self.set_mode)
        self.radio_worker.fil.connect(self.set_fil)
        self.footswitch_worker.footsw_pressed.connect(self.handle_footswitch)
        self.trill_worker.trill_touch_updated.connect(self.handle_trill)

        self.shuttlepro_worker.jog_moved.connect(self.handle_jog)
        # self.shuttlepro_worker.shuttle_moved.connect(self.handle_shuttle)
        self.shuttlepro_worker.button_pressed.connect(self.handle_button)

        self.send_cat_cmd.connect(self.radio_worker.send_cmd)

        self.radio_thread.start()
        self.shuttlepro_thread.start()
        self.rs485_thread.start()
        self.trill_thread.start()
        self.antennas()

    def get_vfo_a(self):
        return self._freq_a

    def get_vfo_b(self):
        return self._freq_b

    def get_rx_focus(self):
        return self._rx_focus

    def get_tx_focus(self):
        return self._tx_focus

    def get_nr_status(self):
        return self._nr_status

    def get_mode_a(self):
        return self._mode_a

    def get_mode_b(self):
        return self._mode_b

    def get_fil_a(self):
        return self._fil_a

    def get_fil_b(self):
        return self._fil_b

    def get_mol_status(self):
        return self._mol_status

    def get_tx_status(self):
        return self._tx_status

    def get_jog_mode(self):
        return self._jog_mode

    def get_jog_step(self):
        return self._jog_steps[self._jog_step_idx]

    def get_tx_ant(self):
        return self._tx_ant

    def get_ant0(self):
        return self._ant0
    
    def get_ant1(self):
        return self._ant1

    def get_ant2(self):
        return self._ant2

    def get_ant3(self):
        return self._ant3

    def get_rx_dsp_mode(self):
        return self._rx_dsp_mode

    def set_vfo_a(self, new_freq):
        if self._freq_a != new_freq:
            self._freq_a = new_freq
            self.freq_a_changed.emit(self._freq_a)

    def set_vfo_b(self, new_freq):
        if self._freq_b != new_freq:
            self._freq_b = new_freq
            self.freq_b_changed.emit(self._freq_b)

    def set_rx_focus(self, new_rx_focus):
        if self._rx_focus != new_rx_focus:
            self._rx_focus = new_rx_focus
            self.rx_focus_changed.emit(self._rx_focus)

    def set_tx_focus(self, new_tx_focus):
        if self._tx_focus != new_tx_focus:
            self._tx_focus = new_tx_focus
            self.tx_focus_changed.emit(self._tx_focus)

    def set_nr_status(self, new_nr_status):
        if self._nr_status != new_nr_status:
            self._nr_status = new_nr_status
            self.nr_status_changed.emit(self._nr_status)
    
    def set_mode(self, new_mode):
        if self._rx_focus == "A":
            if self._mode_a != new_mode:
                self._mode_a = new_mode
                self.mode_a_changed.emit(self._mode_a)

        elif self._rx_focus == "B":
            if self._mode_b != new_mode:
                self._mode_b = new_mode
                self.mode_b_changed.emit(self._mode_b)

    def set_fil(self, new_fil):
        if self._rx_focus == "A":
            if self._fil_a != new_fil:
                self._fil_a = new_fil
                self.fil_a_changed.emit(self._fil_a)

        elif self._rx_focus == "B":
            if self._fil_b != new_fil:
                self._fil_b = new_fil
                self.fil_b_changed.emit(self._fil_b)
    
    def set_mol_status(self, new_status):
        if self._mol_status != new_status:
            self._mol_status = new_status
            self.mol_status_changed.emit(self._mol_status)

    def set_tx_status(self, new_status):
        if self._tx_status != new_status:
            self._tx_status = new_status
            self.tx_status_changed.emit(self._tx_status)
        
    def set_jog_mode(self, new_jog_mode):
        if self._jog_mode != new_jog_mode:
            self._jog_mode = new_jog_mode
            self.jog_mode_changed.emit(self._jog_mode)

    def set_jog_step(self, new_jog_step_idx):
        if self._jog_step_idx != new_jog_step_idx:
            self._jog_step_idx = new_jog_step_idx
            self.jog_step_changed.emit(self._jog_steps[self._jog_step_idx])

    def set_tx_ant(self, new_tx_ant):
        if self._tx_ant != new_tx_ant:
            self._tx_ant = new_tx_ant
            self.tx_ant_changed.emit(new_tx_ant)

    def set_ant0(self, new_ant0):
        if self._ant0 != new_ant0:
            self._ant0 = new_ant0
            self.ant0_changed.emit(new_ant0)

    def set_ant1(self, new_ant1):
        if self._ant1 != new_ant1:
            self._ant1 = new_ant1
            self.ant1_changed.emit(new_ant1)

    def set_ant2(self, new_ant2):
        if self._ant2 != new_ant2:
            self._ant2 = new_ant2
            self.ant2_changed.emit(new_ant2)

    def set_ant3(self, new_ant3):
        if self._ant3 != new_ant3:
            self._ant3 = new_ant3
            self.ant3_changed.emit(new_ant3)

    def set_rx_dsp_mode(self, new_mode):
        if self._rx_dsp_mode != new_mode:
            self._rx_dsp_mode = new_mode
            self.rx_dsp_mode_changed.emit(new_mode)

    def send_cmd(self, cmd):
        self.send_cat_cmd.emit(cmd)

    @Slot(int)
    def handle_jog(self, jog_step):
        match self._jog_mode: 
            case 0: # Opposite VFO
                tuning_step = self._jog_steps[self._jog_step_idx] / 1000
                target_vfo = None
                new_freq = None
                
                if self._rx_focus == "A":
                    new_freq = round((float(self._freq_b)) + float(tuning_step * jog_step), 3)

                    self.set_vfo_b(f"{new_freq:.3f}")
                    self.send_cmd(f"FB{int(new_freq * 1000):011d}")

                elif self._rx_focus == "B":
                    new_freq = round((float(self._freq_a)) + float(tuning_step * jog_step), 3)

                    self.set_vfo_a(f"{new_freq:.3f}")
                    self.send_cmd(f"FA{int(new_freq * 1000):011d}")

            case 1: # Main VFO
                tuning_step = self._jog_steps[self._jog_step_idx] / 1000
                target_vfo = None
                new_freq = None
                
                if self._rx_focus == "A":
                    new_freq = round((float(self._freq_a)) + float(tuning_step * jog_step), 3)

                    self.set_vfo_a(f"{new_freq:.3f}")
                    self.send_cmd(f"FA{int(new_freq * 1000):011d}")

                elif self._rx_focus == "B":
                    new_freq = round((float(self._freq_b)) + float(tuning_step * jog_step), 3)

                    self.set_vfo_b(f"{new_freq:.3f}")
                    self.send_cmd(f"FB{int(new_freq * 1000):011d}")
            case _:
                return

    def split_macro(self, status):
        if status == 1:
            # Assuming running on B and S&Ping on A
            self.send_cmd("FR0;FT1") # LISTEN: Turn on split to listen to unidentified signal while maintaining run freq
        elif status == 2:
            self.send_cmd("FR0") # WORK: Then, set TX and RX to A to work station
        elif status == 3:
            self.send_cmd("FR1") # CANCEL: Cancel split if someone responds to your CQ call

    @Slot(list)
    def handle_button(self, button):
        id, status = button[0], button[1]

        match id:
            
            case 262:
                # A/B
                if status == 1:
                    if self._rx_focus == "B":
                        self.send_cmd("FR0;")
                    elif self._rx_focus == "A":
                        self.send_cmd("FR1;")

            case 263:
                # Swap A and B
                if status == 1:
                    temp_freq_b = float(self._freq_b)
                    self.send_cmd(f"FB{int(float(self._freq_a) * 1000):011d}")
                    self.send_cmd(f"FA{int(temp_freq_b * 1000):011d}")

            case 264:
                # NR
                if status == 1:
                    self.send_cmd(f"NR{(self._nr_status + 1) % 3}")
                    
            case 269:
                # MOL
                if self._rx_focus != self._tx_focus:
                    self.send_cmd(f"TS{status}")
                else:
                    temp_freq_b = float(self._freq_b)
                    self.send_cmd(f"FB{int(float(self._freq_a) * 1000):011d}")
                    self.send_cmd(f"FA{int(temp_freq_b * 1000):011d}")
                    
                self._mol_status = status

            case 265:
                # Split Macro stages
                if status == 1:
                    if self._split_count > 2:
                        self._split_count = 0
                    self.split_macro(self._split_count)
                    self._split_count += 1

            case 267:
                # Cancel Split Macro
                if status == 1:
                    self.split_macro(3)
                    self._split_count = 0
                    
            case 260:
                # CW/CW-R
                if status == 1:

                    if self.get_rx_focus() == "A":
                        if self._mode_a == "CW":
                            self.send_cmd("MD7")
                        elif self._mode_a == "CW-R":
                            self.send_cmd("MD3")

                    elif self.get_rx_focus() == "B":
                        if self._mode_b == "CW":
                            self.send_cmd("MD7")
                        elif self._mode_b == "CW-R":
                            self.send_cmd("MD3")

            case 261:
                # A=B
                if status == 1:
                    if self.get_rx_focus() == "A":
                        self.send_cmd(f"FB{int(float(self._freq_a) * 1000):011d}")
                    elif self.get_rx_focus() == "B":
                        self.send_cmd(f"FA{int(float(self._freq_b) * 1000):011d}")

            case 270:
                # Jog mode
                if status == 1:
                    self.set_jog_mode(self._jog_mode + 1)
                    if self._jog_mode > 1:
                        self.set_jog_mode(0)

            case 266:
                # Jog step up
                if status == 1:
                    new_idx = self._jog_step_idx + 1
                    if new_idx >= len(self._jog_steps):
                        new_idx = 0
                    
                    self.set_jog_step(new_idx)

            case 268:
                # Jog step down
                if status == 1:
                    new_idx = self._jog_step_idx - 1
                    if new_idx < 0:
                        new_idx = len(self._jog_steps) - 1
                        
                    self.set_jog_step(new_idx)

            case _:
                return
    @Slot(int, str)
    def handle_footswitch(self, status, mode):
            if mode == "MOL":
                if self._rx_focus != self._tx_focus:
                    self.send_cmd(f"TS{status}")
                else:
                    temp_freq_b = float(self._freq_b)
                    self.send_cmd(f"FB{int(float(self._freq_a) * 1000):011d}")
                    self.send_cmd(f"FA{int(temp_freq_b * 1000):011d}")
                    
                self._mol_status = status


            elif mode == "split_macro":
                if status == 1:
                    if self._split_count > 2:
                        self._split_count = 0
                    self.split_macro(self._split_count)
                    self._split_count += 1

    @Slot(float)
    def handle_trill(self, delta):
        match self._jog_mode: 
            case 0: # Opposite VFO
                tuning_step = self._jog_steps[self._jog_step_idx] / 1000
                target_vfo = None
                new_freq = None
                if delta != 0:
                    if self._rx_focus == "A":
                        new_freq = round((float(self._freq_b)) + float(tuning_step * delta * 100), 3)

                        self.set_vfo_b(f"{new_freq:.3f}")
                        self.send_cmd(f"FB{int(new_freq * 1000):011d}")

                    elif self._rx_focus == "B":
                        new_freq = round((float(self._freq_a)) + float(tuning_step * delta * 100), 3)

                        self.set_vfo_a(f"{new_freq:.3f}")
                        self.send_cmd(f"FA{int(new_freq * 1000):011d}")

            case 1: # Main VFO
                tuning_step = self._jog_steps[self._jog_step_idx] / 1000
                target_vfo = None
                new_freq = None
                if delta != 0:
                    if self._rx_focus == "A":
                        new_freq = round((float(self._freq_a)) + float(tuning_step * delta * 100), 3)

                        self.set_vfo_a(f"{new_freq:.3f}")
                        self.send_cmd(f"FA{int(new_freq * 1000):011d}")

                    elif self._rx_focus == "B":
                        new_freq = round((float(self._freq_b)) + float(tuning_step * delta * 100), 3)

                        self.set_vfo_b(f"{new_freq:.3f}")
                        self.send_cmd(f"FB{int(new_freq * 1000):011d}")
            case _:
                return

    def encode_rs485(self, address, subaddr, value):
        if len(address) == 1:
            address = '0' + str(address)
        if len(subaddr) == 1:
            subaddr = '0' + str(subaddr)

        self.send_rs485_data.emit(str(address) + str(subaddr) + str(value))

    @Slot(int)
    def switch_ant(self, number):
        self.set_tx_ant(number)
        self.encode_rs485(address="00", subaddr=f"0{str(number)}", value="2")

    def antennas(self):
        # for i in range(0, len(config["antennas"])):
        #     if self._freq_a >= config["antennas"]["lowerFreq"] and self._freq_a <= ["antennas"]["upperFreq"]:
        #         match 
        self.set_ant0("Dummy Load")
        self.set_ant1("20m Dipole")
        # self.set_ant2("INOP")
        # self.set_ant3("INOP")

    @Slot(int)
    def switch_rx_dsp_mode(self, new_mode):
        self.set_rx_dsp_mode(new_mode)
        self.encode_rs485(address="01", subaddr="00", value=new_mode)

    freq_a = Property(str, get_vfo_a, set_vfo_a, notify=freq_a_changed)
    freq_b = Property(str, get_vfo_b, set_vfo_b, notify=freq_b_changed)
    rx_focus = Property(str, get_rx_focus, set_rx_focus, notify=rx_focus_changed)
    tx_focus = Property(str, get_tx_focus, set_tx_focus, notify=tx_focus_changed)
    nr_status = Property(int, get_nr_status, set_nr_status, notify=nr_status_changed)
    mode_a = Property(str, get_mode_a, set_mode, notify=mode_a_changed)
    mode_b = Property(str, get_mode_b, set_mode, notify=mode_b_changed)
    fil_a = Property(str, get_fil_a, set_fil, notify=fil_a_changed)
    fil_b = Property(str, get_fil_b, set_fil, notify=fil_b_changed)
    mol_status = Property(int, get_mol_status, set_mol_status, notify=mol_status_changed)
    tx_status = Property(int, get_tx_status, set_tx_status, notify=tx_status_changed)
    jog_mode = Property(int, get_jog_mode, set_jog_mode, notify=jog_mode_changed)
    jog_step = Property(int, get_jog_step, set_jog_step, notify=jog_step_changed)
    rx_dsp_mode = Property(int, get_rx_dsp_mode, set_rx_dsp_mode, notify=rx_dsp_mode_changed)
    tx_ant = Property(int, get_tx_ant, set_tx_ant, notify=tx_ant_changed)
    ant0 = Property(str, get_ant0, set_ant0, notify=ant0_changed)
    ant1 = Property(str, get_ant1, set_ant1, notify=ant1_changed)
    ant2 = Property(str, get_ant2, set_ant2, notify=ant2_changed)
    ant3 = Property(str, get_ant3, set_ant3, notify=ant3_changed)
    



app = QGuiApplication(sys.argv)
engine = QQmlApplicationEngine()

# port = config["radios"][0]["port"]
# baud = config["radios"][0]["baud"]

port = "/dev/ttyUSB0"
baud = 115200


radio = RadioBackend(port=port, baud=baud)
engine.rootContext().setContextProperty("backend", radio)

app.aboutToQuit.connect(radio.radio_worker.stop)
app.aboutToQuit.connect(radio.shuttlepro_worker.stop)
app.aboutToQuit.connect(radio.footswitch_worker.stop)
app.aboutToQuit.connect(radio.rs485_worker.stop)
app.aboutToQuit.connect(radio.trill_worker.stop)

engine.load(BASE_DIR / "main.qml")

if not engine.rootObjects():
    sys.exit(-1)


sys.exit(app.exec())