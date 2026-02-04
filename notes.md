# KiCad Symbol Library Notes

Reference for KiCad symbol libraries used with `kicad-sch-api`.

## Library ID Format

Symbols are referenced as `Library:Symbol`, e.g. `Device:R`. The library name maps to a `.kicad_sym` file in KiCad's symbol library collection.

## Symbols Used

### Analog_DAC:DAC8552
- 8-pin DAC (dual 16-bit, SPI)
- Pin 1: V_DD (power)
- Pin 4: V_OUT_A (analog output)
- Pin 5: ~SYNC (active-low chip select)
- Pin 6: SCLK (SPI clock)
- Pin 7: D_IN (SPI data)
- Pin 8: GND

### RF_Mixer:ADE-6
- 6-pin RF mixer (double-balanced)
- Pin 1: GND
- Pin 2: IF (intermediate frequency port)
- Pin 3: RF (radio frequency port)
- Pin 6: LO (local oscillator input)

### Amplifier_Operational:LM358
- Dual opamp, multi-unit symbol (unit 1 = opamp A, unit 2 = opamp B)
- Unit 1 pins:
  - Pin 1: output
  - Pin 2: inverting input (-)
  - Pin 3: non-inverting input (+)
- Power pins (shared across units):
  - Pin 8: V+ (positive supply)
  - Pin 4: V- (negative supply / ground)
- Use `unit=1` when adding to select opamp A

### Oscillator:ABLNO
- 4-pin crystal oscillator (Abracon ABLNO series)
- Pin 2: GND
- Pin 3: RFout (oscillator output)
- Pin 4: VDD (power)

### Sensor_Temperature:DS18B20
- 3-pin digital temperature sensor (1-Wire)
- Pin 1: GND
- Pin 2: DQ (data, needs 4.7k pull-up to VDD)
- Pin 3: V_DD (power)

### Device:R
- 2-pin resistor
- Pin 1: top terminal
- Pin 2: bottom terminal
- Vertical orientation by default; use `rotation=90` for horizontal

### Device:C
- 2-pin capacitor
- Pin 1: top terminal
- Pin 2: bottom terminal
- Vertical orientation by default; use `rotation=90` for horizontal

### Device:Antenna
- Single-pin antenna symbol
- Pin 1: A (antenna connection)

### power:+5V
- Power flag symbol, single pin
- Pin 1: +5V net connection
- Reference prefix: `#PWR`

### power:GND
- Ground power flag symbol, single pin
- Pin 1: GND net connection
- Reference prefix: `#PWR`

## Position Snapping

`kicad-sch-api` snaps positions to a 1.27 mm grid (50 mil) by default. Coordinates passed to `position=` are rounded to the nearest grid point. For example, `(40, 90)` becomes `(39.370, 90.170)`.

## Multi-Unit Components

Some symbols (like LM358) have multiple units. When adding, specify `unit=1` for unit A, `unit=2` for unit B, etc. Power pins (V+/V-) are shared across units but must still be wired. Adding the same reference twice with different `unit` values places both halves.

## Power Symbols

Power symbols (`power:+5V`, `power:GND`) act as net labels. Each instance needs a unique `#PWR` reference (e.g. `#PWR01`, `#PWR02`). Multiple power symbols with the same value connect to the same net. Wire them to IC power pins using `add_wire_between_pins`.
