# context
## Overview
Context (short for CONText EXTension) is an amateur radio station management system intended for contesting.

The system consists of:
- A Raspberry Pi-based central console
- An Arduino-based relay module to drive antenna switches and phasing devices
- A Teensy-based DSP module

Communication between the console and other devices is accomplished by an RS485 bus, allowing for 32 standard-transceiver devices on a single bus. This improves in efficiency greatly over the common scheme of using a multi-conductor 13.8v control line for each device. 

## Current Features
- Extensive display of radio CAT data, especially useful for older radios without a color LCD display
- Antenna switching, accomplished by a panel on the console
- Control of radio and console using a variety of peripherals

## Planned/In-Progress Features
- TX and RX DSP w/ Teensy: RX binaural audio effect, TX audio phase rotation
- Antenna rotor control
- Ability to link multiple panels
- UDP logger integration

## Supported Peripherals
- Contour Design ShuttlePro v2 (VFO control, CAT macros, other functions planned)
- Bela Trill Bar (VFO control, other functions planned)
- Footswitch (CAT macros)

## Disclaimer
Context is a bespoke open-source project, and prioritizes performance and capability at the expense of ease of setup. I designed it to work well with my station and operating style, but adapting it to a different station would require rewriting much of the code—mainly CAT commands, Qt GUI config, and antenna selections. Have fun!
