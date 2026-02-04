# Radio Transmitter Block Diagram

```
                LO1                     LO2
            (IF Osc.)               (RF Osc.)
                |                       |
                v                       v
 +--------+  +-------+  +-----+  +-------+  +-----+  +-------+
 |Digital  |  |Mixer 1|  | IF  |  |Mixer 2|  | PA  |  |       |
 | Data  +--->Base-to+---> BPF +---> IF-to+--->Amp. +---> Ant. |
 |Source  |  |  IF   |  |     |  |  RF   |  |     |  |       |
 +--------+  +-------+  +-----+  +-------+  +--+--+  +-------+
                                                |
                                             +--+--+
                                             |Temp |
                                             |Sens.|
                                             +-----+


Signal chain:
  Digital Data --> Baseband-to-IF Mixer --> IF Filter --> IF-to-RF Mixer --> Power Amp --> Antenna

Components:
  - U1  Digital Data Source (DAC / baseband processor)
  - U2  Mixer 1 (baseband to IF upconversion)
  - U3  IF bandpass filter
  - U4  Mixer 2 (IF to RF upconversion)
  - U5  Power Amplifier
  - Y1  Local Oscillator 1 (IF frequency)
  - Y2  Local Oscillator 2 (RF frequency)
  - RT1 Temperature Sensor (monitors PA)
  - ANT1 Antenna
```
