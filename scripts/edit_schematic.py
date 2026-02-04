"""Build a complete radio transmitter schematic matching the block diagram in radio.md."""

from pathlib import Path

from kicad_sch_api import create_schematic


def main():
    script_dir = Path(__file__).resolve().parent
    workspace_root = script_dir.parent

    sch_path = workspace_root / "demo-diagram" / "demo-diagram.kicad_sch"
    sch = create_schematic("Radio Transmitter")

    # ── Layout constants (A4 sheet: 297×210 mm) ──────────────────────────
    # Signal chain flows left→right at y=90
    SIG_Y = 90
    LO_Y = 55       # oscillators above signal chain
    TEMP_Y = 135     # temp sensor below PA

    # X positions along the signal chain
    X_DAC = 40
    X_MIX1 = 90
    X_FILT = 140
    X_MIX2 = 185
    X_PA = 230
    X_ANT = 265

    # Power rail Y positions
    PWR_Y_TOP = 30   # +5V symbols
    PWR_Y_BOT = 170  # GND symbols

    # ── Signal-chain components ──────────────────────────────────────────

    # U1 — DAC (digital data source)
    u1 = sch.components.add(
        lib_id="Analog_DAC:DAC8552",
        reference="U1",
        value="DAC8552",
        position=(X_DAC, SIG_Y),
    )
    print(f"Added {u1}")

    # U2 — Mixer 1 (baseband → IF)
    u2 = sch.components.add(
        lib_id="RF_Mixer:ADE-6",
        reference="U2",
        value="ADE-6",
        position=(X_MIX1, SIG_Y),
    )
    print(f"Added {u2}")

    # U3 — IF bandpass filter / amplifier (LM358 opamp A)
    u3 = sch.components.add(
        lib_id="Amplifier_Operational:LM358",
        reference="U3",
        value="LM358",
        position=(X_FILT, SIG_Y),
        unit=1,
    )
    print(f"Added {u3}")

    # U4 — Mixer 2 (IF → RF)
    u4 = sch.components.add(
        lib_id="RF_Mixer:ADE-6",
        reference="U4",
        value="ADE-6",
        position=(X_MIX2, SIG_Y),
    )
    print(f"Added {u4}")

    # U5 — Power Amplifier (LM358 opamp A)
    u5 = sch.components.add(
        lib_id="Amplifier_Operational:LM358",
        reference="U5",
        value="LM358",
        position=(X_PA, SIG_Y),
        unit=1,
    )
    print(f"Added {u5}")

    # ── Oscillators ──────────────────────────────────────────────────────

    # Y1 — LO1 (IF oscillator), above Mixer 1
    y1 = sch.components.add(
        lib_id="Oscillator:ABLNO",
        reference="Y1",
        value="LO1 10.7MHz",
        position=(X_MIX1, LO_Y),
    )
    print(f"Added {y1}")

    # Y2 — LO2 (RF oscillator), above Mixer 2
    y2 = sch.components.add(
        lib_id="Oscillator:ABLNO",
        reference="Y2",
        value="LO2 915MHz",
        position=(X_MIX2, LO_Y),
    )
    print(f"Added {y2}")

    # ── Antenna ──────────────────────────────────────────────────────────

    ae1 = sch.components.add(
        lib_id="Device:Antenna",
        reference="AE1",
        value="Antenna",
        position=(X_ANT, SIG_Y - 15),
    )
    print(f"Added {ae1}")

    # ── Temperature sensor ───────────────────────────────────────────────

    rt1 = sch.components.add(
        lib_id="Sensor_Temperature:DS18B20",
        reference="RT1",
        value="DS18B20",
        position=(X_PA, TEMP_Y),
    )
    print(f"Added {rt1}")

    # ── Passive components ───────────────────────────────────────────────

    # Feedback resistors for opamps
    # R1 — U3 feedback (pin 1 out → pin 2 inverting input)
    r1 = sch.components.add(
        lib_id="Device:R",
        reference="R1",
        value="10k",
        position=(X_FILT, SIG_Y - 15),
    )
    print(f"Added {r1}")

    # R2 — U5 feedback (pin 1 out → pin 2 inverting input)
    r2 = sch.components.add(
        lib_id="Device:R",
        reference="R2",
        value="10k",
        position=(X_PA, SIG_Y - 15),
    )
    print(f"Added {r2}")

    # R3 — U3 bias (inverting input to ground)
    r3 = sch.components.add(
        lib_id="Device:R",
        reference="R3",
        value="10k",
        position=(X_FILT + 10, SIG_Y + 20),
        rotation=0,
    )
    print(f"Added {r3}")

    # R4 — U5 bias (inverting input to ground)
    r4 = sch.components.add(
        lib_id="Device:R",
        reference="R4",
        value="10k",
        position=(X_PA + 10, SIG_Y + 20),
        rotation=0,
    )
    print(f"Added {r4}")

    # R5 — DS18B20 pull-up resistor on DQ
    r5 = sch.components.add(
        lib_id="Device:R",
        reference="R5",
        value="4.7k",
        position=(X_PA + 15, TEMP_Y - 15),
    )
    print(f"Added {r5}")

    # Decoupling capacitors
    # C1 — U1 (DAC) decoupling
    c1 = sch.components.add(
        lib_id="Device:C",
        reference="C1",
        value="100nF",
        position=(X_DAC + 12, SIG_Y + 20),
    )
    print(f"Added {c1}")

    # C2 — U3 (IF filter opamp) decoupling
    c2 = sch.components.add(
        lib_id="Device:C",
        reference="C2",
        value="100nF",
        position=(X_FILT + 12, SIG_Y + 20),
    )
    print(f"Added {c2}")

    # C3 — U5 (PA opamp) decoupling
    c3 = sch.components.add(
        lib_id="Device:C",
        reference="C3",
        value="100nF",
        position=(X_PA + 12, SIG_Y + 20),
    )
    print(f"Added {c3}")

    # C4 — Coupling cap between Mixer 1 output and IF filter
    c4 = sch.components.add(
        lib_id="Device:C",
        reference="C4",
        value="10nF",
        position=((X_MIX1 + X_FILT) // 2, SIG_Y),
        rotation=90,
    )
    print(f"Added {c4}")

    # ── Power symbols ────────────────────────────────────────────────────

    # +5V symbols near each IC's power pin
    pwr_5v_u1 = sch.components.add(
        lib_id="power:+5V",
        reference="#PWR01",
        value="+5V",
        position=(X_DAC, SIG_Y - 25),
    )
    print(f"Added {pwr_5v_u1}")

    pwr_5v_u3 = sch.components.add(
        lib_id="power:+5V",
        reference="#PWR02",
        value="+5V",
        position=(X_FILT, SIG_Y - 25),
    )
    print(f"Added {pwr_5v_u3}")

    pwr_5v_u5 = sch.components.add(
        lib_id="power:+5V",
        reference="#PWR03",
        value="+5V",
        position=(X_PA, SIG_Y - 25),
    )
    print(f"Added {pwr_5v_u5}")

    pwr_5v_y1 = sch.components.add(
        lib_id="power:+5V",
        reference="#PWR04",
        value="+5V",
        position=(X_MIX1, LO_Y - 20),
    )
    print(f"Added {pwr_5v_y1}")

    pwr_5v_y2 = sch.components.add(
        lib_id="power:+5V",
        reference="#PWR05",
        value="+5V",
        position=(X_MIX2, LO_Y - 20),
    )
    print(f"Added {pwr_5v_y2}")

    pwr_5v_rt1 = sch.components.add(
        lib_id="power:+5V",
        reference="#PWR06",
        value="+5V",
        position=(X_PA, TEMP_Y - 25),
    )
    print(f"Added {pwr_5v_rt1}")

    # GND symbols near each IC's ground pin
    gnd_u1 = sch.components.add(
        lib_id="power:GND",
        reference="#PWR07",
        value="GND",
        position=(X_DAC, SIG_Y + 25),
    )
    print(f"Added {gnd_u1}")

    gnd_u2 = sch.components.add(
        lib_id="power:GND",
        reference="#PWR08",
        value="GND",
        position=(X_MIX1, SIG_Y + 25),
    )
    print(f"Added {gnd_u2}")

    gnd_u3 = sch.components.add(
        lib_id="power:GND",
        reference="#PWR09",
        value="GND",
        position=(X_FILT, SIG_Y + 25),
    )
    print(f"Added {gnd_u3}")

    gnd_u4 = sch.components.add(
        lib_id="power:GND",
        reference="#PWR010",
        value="GND",
        position=(X_MIX2, SIG_Y + 25),
    )
    print(f"Added {gnd_u4}")

    gnd_u5 = sch.components.add(
        lib_id="power:GND",
        reference="#PWR011",
        value="GND",
        position=(X_PA, SIG_Y + 25),
    )
    print(f"Added {gnd_u5}")

    gnd_y1 = sch.components.add(
        lib_id="power:GND",
        reference="#PWR012",
        value="GND",
        position=(X_MIX1, LO_Y + 20),
    )
    print(f"Added {gnd_y1}")

    gnd_y2 = sch.components.add(
        lib_id="power:GND",
        reference="#PWR013",
        value="GND",
        position=(X_MIX2, LO_Y + 20),
    )
    print(f"Added {gnd_y2}")

    gnd_rt1 = sch.components.add(
        lib_id="power:GND",
        reference="#PWR014",
        value="GND",
        position=(X_PA, TEMP_Y + 20),
    )
    print(f"Added {gnd_rt1}")

    # ── Signal wires (main chain) ────────────────────────────────────────

    # 1. U1 pin 4 (V_OUT_A) → U2 pin 2 (IF) — DAC output to Mixer 1
    sch.add_wire_between_pins("U1", "4", "U2", "2")
    print("Wire: U1.V_OUT_A -> U2.IF")

    # 2. Y1 pin 3 (RFout) → U2 pin 6 (LO) — LO1 to Mixer 1
    sch.add_wire_between_pins("Y1", "3", "U2", "6")
    print("Wire: Y1.RFout -> U2.LO")

    # 3. U2 pin 3 (RF) → C4 pin 1 → C4 pin 2 → U3 pin 3 (+)
    #    Mixer 1 output through coupling cap to IF filter
    sch.add_wire_between_pins("U2", "3", "C4", "1")
    sch.add_wire_between_pins("C4", "2", "U3", "3")
    print("Wire: U2.RF -> C4 -> U3.+")

    # 4. U3 pin 1 (out) → U4 pin 2 (IF) — IF filter output to Mixer 2
    sch.add_wire_between_pins("U3", "1", "U4", "2")
    print("Wire: U3.out -> U4.IF")

    # 5. Y2 pin 3 (RFout) → U4 pin 6 (LO) — LO2 to Mixer 2
    sch.add_wire_between_pins("Y2", "3", "U4", "6")
    print("Wire: Y2.RFout -> U4.LO")

    # 6. U4 pin 3 (RF) → U5 pin 3 (+) — Mixer 2 output to PA
    sch.add_wire_between_pins("U4", "3", "U5", "3")
    print("Wire: U4.RF -> U5.+")

    # 7. U5 pin 1 (out) → AE1 pin 1 (A) — PA output to antenna
    sch.add_wire_between_pins("U5", "1", "AE1", "1")
    print("Wire: U5.out -> AE1.A")

    # ── Opamp feedback wiring ────────────────────────────────────────────

    # R1 across U3 output (pin 1) to inverting input (pin 2)
    sch.add_wire_between_pins("U3", "1", "R1", "1")
    sch.add_wire_between_pins("R1", "2", "U3", "2")
    print("Wire: U3 feedback via R1")

    # R2 across U5 output (pin 1) to inverting input (pin 2)
    sch.add_wire_between_pins("U5", "1", "R2", "1")
    sch.add_wire_between_pins("R2", "2", "U5", "2")
    print("Wire: U5 feedback via R2")

    # R3 from U3 inverting input to GND (bias)
    sch.add_wire_between_pins("U3", "2", "R3", "1")
    sch.add_wire_between_pins("R3", "2", "#PWR09", "1")
    print("Wire: U3 bias R3 to GND")

    # R4 from U5 inverting input to GND (bias)
    sch.add_wire_between_pins("U5", "2", "R4", "1")
    sch.add_wire_between_pins("R4", "2", "#PWR011", "1")
    print("Wire: U5 bias R4 to GND")

    # ── Temperature sensor wiring ────────────────────────────────────────

    # R5 pull-up: +5V → R5 pin 1, R5 pin 2 → RT1 pin 2 (DQ)
    sch.add_wire_between_pins("#PWR06", "1", "R5", "1")
    sch.add_wire_between_pins("R5", "2", "RT1", "2")
    print("Wire: RT1 DQ pull-up via R5")

    # RT1 power
    sch.add_wire_between_pins("RT1", "3", "#PWR06", "1")
    sch.add_wire_between_pins("RT1", "1", "#PWR014", "1")
    print("Wire: RT1 power connections")

    # ── Power wiring ─────────────────────────────────────────────────────

    # U1 power: VDD (pin 1) to +5V, GND (pin 8) to GND
    sch.add_wire_between_pins("U1", "1", "#PWR01", "1")
    sch.add_wire_between_pins("U1", "8", "#PWR07", "1")
    print("Wire: U1 power")

    # U2 GND (pin 1)
    sch.add_wire_between_pins("U2", "1", "#PWR08", "1")
    print("Wire: U2 GND")

    # U3 power: V+ (pin 8) to +5V, V- (pin 4) to GND
    sch.add_wire_between_pins("U3", "8", "#PWR02", "1")
    sch.add_wire_between_pins("U3", "4", "#PWR09", "1")
    print("Wire: U3 power")

    # U4 GND (pin 1)
    sch.add_wire_between_pins("U4", "1", "#PWR010", "1")
    print("Wire: U4 GND")

    # U5 power: V+ (pin 8) to +5V, V- (pin 4) to GND
    sch.add_wire_between_pins("U5", "8", "#PWR03", "1")
    sch.add_wire_between_pins("U5", "4", "#PWR011", "1")
    print("Wire: U5 power")

    # Y1 power: VDD (pin 4) to +5V, GND (pin 2) to GND
    sch.add_wire_between_pins("Y1", "4", "#PWR04", "1")
    sch.add_wire_between_pins("Y1", "2", "#PWR012", "1")
    print("Wire: Y1 power")

    # Y2 power: VDD (pin 4) to +5V, GND (pin 2) to GND
    sch.add_wire_between_pins("Y2", "4", "#PWR05", "1")
    sch.add_wire_between_pins("Y2", "2", "#PWR013", "1")
    print("Wire: Y2 power")

    # ── Decoupling cap wiring ────────────────────────────────────────────

    # C1 near U1: pin 1 → +5V, pin 2 → GND
    sch.add_wire_between_pins("C1", "1", "#PWR01", "1")
    sch.add_wire_between_pins("C1", "2", "#PWR07", "1")
    print("Wire: C1 decoupling")

    # C2 near U3: pin 1 → +5V, pin 2 → GND
    sch.add_wire_between_pins("C2", "1", "#PWR02", "1")
    sch.add_wire_between_pins("C2", "2", "#PWR09", "1")
    print("Wire: C2 decoupling")

    # C3 near U5: pin 1 → +5V, pin 2 → GND
    sch.add_wire_between_pins("C3", "1", "#PWR03", "1")
    sch.add_wire_between_pins("C3", "2", "#PWR011", "1")
    print("Wire: C3 decoupling")

    # ── Net labels ───────────────────────────────────────────────────────

    # Label key signal nodes
    u1_pin4_pos = u1.get_pin_position("4")
    if u1_pin4_pos:
        sch.add_label("BASEBAND", position=(u1_pin4_pos.x + 3, u1_pin4_pos.y))
    print("Label: BASEBAND")

    u2_pin3_pos = u2.get_pin_position("3")
    if u2_pin3_pos:
        sch.add_label("IF", position=(u2_pin3_pos.x + 3, u2_pin3_pos.y))
    print("Label: IF")

    u3_pin1_pos = u3.get_pin_position("1")
    if u3_pin1_pos:
        sch.add_label("IF_FILTERED", position=(u3_pin1_pos.x + 3, u3_pin1_pos.y))
    print("Label: IF_FILTERED")

    u4_pin3_pos = u4.get_pin_position("3")
    if u4_pin3_pos:
        sch.add_label("RF", position=(u4_pin3_pos.x + 3, u4_pin3_pos.y))
    print("Label: RF")

    u5_pin1_pos = u5.get_pin_position("1")
    if u5_pin1_pos:
        sch.add_label("RF_OUT", position=(u5_pin1_pos.x + 3, u5_pin1_pos.y))
    print("Label: RF_OUT")

    rt1_pin2_pos = rt1.get_pin_position("2")
    if rt1_pin2_pos:
        sch.add_label("TEMP_DATA", position=(rt1_pin2_pos.x + 3, rt1_pin2_pos.y))
    print("Label: TEMP_DATA")

    # DAC control signals
    u1_pin5_pos = u1.get_pin_position("5")
    if u1_pin5_pos:
        sch.add_label("~{SYNC}", position=(u1_pin5_pos.x - 5, u1_pin5_pos.y))
    print("Label: ~{SYNC}")

    u1_pin6_pos = u1.get_pin_position("6")
    if u1_pin6_pos:
        sch.add_label("SCLK", position=(u1_pin6_pos.x - 5, u1_pin6_pos.y))
    print("Label: SCLK")

    u1_pin7_pos = u1.get_pin_position("7")
    if u1_pin7_pos:
        sch.add_label("D_IN", position=(u1_pin7_pos.x - 5, u1_pin7_pos.y))
    print("Label: D_IN")

    # ── Save ─────────────────────────────────────────────────────────────

    sch.save(file_path=str(sch_path))
    print(f"\nSaved schematic to {sch_path}")


if __name__ == "__main__":
    main()
