#include <Audio.h>
#include <Wire.h>
#include <SPI.h>
#include <SD.h>
#include <SerialFlash.h>

// USER-DEFINED CONSTANTS
//-----------------------
const int address = 0;
const int numModes = 2;
const int rxPin = 0;
const int txPin = 1;
//-----------------------


int mode = 0; // 0=raw, 1=pitch
float sidetoneFreq = 700.0;

// GUItool: begin automatically generated code
AudioInputI2S            i2s1;           //xy=55,20
AudioFilterBiquad        biquadLP;        //xy=308,84
AudioFilterBiquad        biquadHP; //xy=309,115
AudioMixer4              mixerL;         //xy=540,35
AudioMixer4              mixerR;         //xy=540,96
AudioOutputI2S           i2s2;           //xy=725,69
AudioConnection          patchCord1(i2s1, 0, biquadLP, 0);
AudioConnection          patchCord2(i2s1, 0, biquadHP, 0);
AudioConnection          patchCord3(i2s1, 0, mixerL, 0);
AudioConnection          patchCord4(i2s1, 0, mixerR, 0);
AudioConnection          patchCord5(biquadLP, 0, mixerL, 1);
AudioConnection          patchCord6(biquadHP, 0, mixerR, 1);
AudioConnection          patchCord7(mixerL, 0, i2s2, 0);
AudioConnection          patchCord8(mixerR, 0, i2s2, 1);
AudioControlSGTL5000     sgtl5000_1;     //xy=121,321
// GUItool: end automatically generated code

void setMode(int newMode) {
  for (int ch=0; ch<4; ch++) {
    mixerL.gain(ch, 0.0);
    mixerR.gain(ch, 0.0);
  }

  switch(newMode) {
    case 0:
      mixerL.gain(0, 1.0);
      mixerR.gain(0, 1.0);
      break;

    case 1:
      mixerL.gain(1, 1.0);
      mixerR.gain(1, 1.0);
      break;

    default:
      mixerL.gain(0, 1.0);
      mixerR.gain(0, 1.0);
      break;
  }
}

void setup() {
  AudioMemory(16);
  sgtl5000_1.enable();
  sgtl5000_1.inputSelect(AUDIO_INPUT_LINEIN);
  sgtl5000_1.lineInLevel(10);
  sgtl5000_1.volume(0.5);
  sgtl5000_1.muteLineout();

  biquadLP.setLowpass(0, sidetoneFreq, 0.5412);
  biquadLP.setLowpass(1, sidetoneFreq, 1.3066);

  biquadHP.setHighpass(0, sidetoneFreq, 0.5412);
  biquadHP.setHighpass(1, sidetoneFreq, 1.3066);

  setMode(mode);

  // start debug serial output
  Serial.begin(9600);
  Serial.println("Waiting for RS485 data...");

  // start rs485 port
  Serial1.begin(9600);
  Serial1.setTimeout(50);
}

void loop() {
  if (Serial1.available()) {
    String inData = Serial1.readStringUntil('\n');
    inData.trim();

    Serial.print("Received:");
    Serial.print(inData);
    Serial.print("| Length: ");
    Serial.println(inData.length());

    if (inData.length() == 5) {
      if (!isDigit(inData[0]) || !isDigit(inData[1]) || !isDigit(inData[4])) {
        Serial.println("Error: non-numeric character in address or mode");
        return;
      }
      int addr = inData.substring(0, 2).toInt();
      Serial.println(addr);
      // int subaddr = inData.substring(2, 4).toInt(); // subaddr is ignored
      char value = inData[4];

      if (addr == address) {
        if (value < numModes) {
          switch(value) {
            case '0':
              setMode(0);
              Serial.println("Set Mode 0");
              break;
            
            case '1':
              setMode(1);
              Serial.println("Set Mode 1");
              break;

            default:
              Serial.println("Error: mode out of range");
              break;
          }
        }
      }

    } else {
      Serial.println("Error: command ignored because length != 5"); 
    }
  }
}