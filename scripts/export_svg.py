#!/usr/bin/env python3
"""Export a KiCad schematic to SVG with LCARS UI compatibility.

This script exports KiCad schematics to SVG format and post-processes them
to be compatible with nanosvg-based renderers.

Steps:
1. Export from KiCad (kicad-cli)
2. Optimize with scour (converts inline styles to presentation attributes)
3. Add IDs to components based on schematic data
4. Convert stroked text to native text elements
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

import click


def find_kicad_cli() -> Path | None:
    """Find the kicad-cli executable."""
    mac_paths = [
        Path("/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"),
    ]

    for path in mac_paths:
        if path.exists():
            return path

    try:
        result = subprocess.run(
            ["which", "kicad-cli"],
            capture_output=True,
            text=True,
            check=True,
        )
        return Path(result.stdout.strip())
    except subprocess.CalledProcessError:
        pass

    return None


def parse_schematic_components(schematic_path: Path) -> list[dict]:
    """Parse component information from a KiCad schematic file.

    Returns a list of dicts with keys: reference, lib_id, x, y, value
    """
    content = schematic_path.read_text()
    components = []

    # Find all symbol blocks
    symbol_starts = [m.start() for m in re.finditer(r"^\t\(symbol\n", content, re.MULTILINE)]

    for start in symbol_starts:
        # Find the end of this symbol block (matching parentheses)
        depth = 0
        end = start
        for i, char in enumerate(content[start:], start):
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break

        block = content[start:end]

        # Extract lib_id
        lib_match = re.search(r'\(lib_id\s+"([^"]+)"\)', block)
        if not lib_match:
            continue
        lib_id = lib_match.group(1)

        # Extract position
        pos_match = re.search(r"\(at\s+([\d.-]+)\s+([\d.-]+)", block)
        if not pos_match:
            continue
        x, y = float(pos_match.group(1)), float(pos_match.group(2))

        # Extract reference from property
        ref_match = re.search(r'\(property\s+"Reference"\s+"([^"]+)"', block)
        if not ref_match:
            continue
        reference = ref_match.group(1)

        # Extract value from property
        val_match = re.search(r'\(property\s+"Value"\s+"([^"]+)"', block)
        value = val_match.group(1) if val_match else ""

        components.append(
            {
                "reference": reference,
                "lib_id": lib_id,
                "x": x,
                "y": y,
                "value": value,
            }
        )

    return components


def ref_to_id(reference: str, lib_id: str) -> str:
    """Convert a component reference to a kebab-case ID."""
    lib_name = lib_id.split(":")[-1] if ":" in lib_id else lib_id

    type_map = {
        "R": "resistor",
        "C": "capacitor",
        "L": "inductor",
        "Antenna": "antenna",
        "LM358": "opamp",
        "DAC8552": "dac",
        "ADE-6": "mixer",
        "ABLNO": "oscillator",
        "DS18B20": "temp-sensor",
        "+5V": "pwr-5v",
        "GND": "gnd",
    }

    prefix = type_map.get(lib_name, lib_name.lower())

    if reference.startswith("#PWR"):
        num_match = re.search(r"(\d+)", reference)
        num = num_match.group(1).lstrip("0") or "0" if num_match else ""
        return f"{prefix}-{num}"

    ref_lower = reference.lower()
    return f"{prefix}-{ref_lower}"


# =============================================================================
# Step 1: Export from KiCad
# =============================================================================


def step_export_kicad(
    schematic_path: Path,
    output_path: Path,
    exclude_drawing_sheet: bool = True,
    no_background: bool = True,
) -> Path:
    """Step 1: Export schematic to SVG using kicad-cli."""
    kicad_cli = find_kicad_cli()
    if not kicad_cli:
        raise FileNotFoundError(
            "kicad-cli not found. Please install KiCad or add kicad-cli to PATH."
        )

    output_dir = output_path.parent
    output_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        str(kicad_cli),
        "sch",
        "export",
        "svg",
        "--output", str(output_dir),
    ]

    if exclude_drawing_sheet:
        cmd.append("--exclude-drawing-sheet")

    if no_background:
        cmd.append("--no-background-color")

    cmd.append(str(schematic_path))

    subprocess.run(cmd, capture_output=True, check=True)

    # KiCad outputs to <stem>.svg in output_dir
    kicad_output = output_dir / f"{schematic_path.stem}.svg"

    # Rename to requested output path if different
    if kicad_output != output_path:
        shutil.move(kicad_output, output_path)

    return output_path


# =============================================================================
# Step 2: Optimize with scour
# =============================================================================


def step_scour(input_path: Path, output_path: Path) -> Path:
    """Step 2: Run scour to optimize SVG and convert styles to attributes."""
    cmd = [
        "scour",
        "-i", str(input_path),
        "-o", str(output_path),
        "--remove-descriptive-elements",
        "--enable-comment-stripping",
    ]

    subprocess.run(cmd, check=True, capture_output=True)
    return output_path


# =============================================================================
# Step 3: Add IDs
# =============================================================================


def step_add_ids(
    svg_path: Path,
    schematic_path: Path,
    output_path: Path | None = None,
) -> Path:
    """Step 3: Add id attributes to SVG elements based on component positions."""
    if output_path is None:
        output_path = svg_path

    components = parse_schematic_components(schematic_path)

    ET.register_namespace("", "http://www.w3.org/2000/svg")
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")

    tree = ET.parse(svg_path)
    root = tree.getroot()

    component_positions = {(c["x"], c["y"]): c for c in components}
    matched_refs = set()

    def find_nearest_component(x: float, y: float, threshold: float = 15.0) -> dict | None:
        best_dist = threshold
        best_comp = None
        for (cx, cy), comp in component_positions.items():
            dist = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
            if dist < best_dist:
                best_dist = dist
                best_comp = comp
        return best_comp

    def get_element_center(elem: ET.Element) -> tuple[float, float] | None:
        d = elem.get("d")
        if d:
            match = re.search(r"[Mm]\s*([\d.]+)[,\s]+([\d.]+)", d)
            if match:
                try:
                    return float(match.group(1)), float(match.group(2))
                except ValueError:
                    pass

        x = elem.get("x")
        y = elem.get("y")
        if x and y:
            w = float(elem.get("width", 0))
            h = float(elem.get("height", 0))
            return float(x) + w / 2, float(y) + h / 2

        cx = elem.get("cx")
        cy = elem.get("cy")
        if cx and cy:
            return float(cx), float(cy)

        return None

    for elem in root.iter():
        tag = elem.tag.replace("{http://www.w3.org/2000/svg}", "")

        if tag in ("path", "rect", "circle", "ellipse", "polygon", "polyline"):
            center = get_element_center(elem)
            if center:
                comp = find_nearest_component(*center)
                if comp and comp["reference"] not in matched_refs:
                    elem_id = ref_to_id(comp["reference"], comp["lib_id"])
                    elem.set("id", elem_id)
                    matched_refs.add(comp["reference"])

    tree.write(output_path, encoding="unicode", xml_declaration=True)
    return output_path


# =============================================================================
# Step 4: Convert text
# =============================================================================


def step_convert_text(
    svg_path: Path,
    output_path: Path | None = None,
) -> Path:
    """Step 4: Make hidden text visible and remove stroked-text paths."""
    if output_path is None:
        output_path = svg_path

    ET.register_namespace("", "http://www.w3.org/2000/svg")
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")

    tree = ET.parse(svg_path)
    root = tree.getroot()

    elements_to_remove = []

    for elem in root.iter():
        tag = elem.tag.replace("{http://www.w3.org/2000/svg}", "")

        # Mark stroked-text groups for removal
        if tag == "g" and elem.get("class") == "stroked-text":
            elements_to_remove.append(elem)
            continue

        # Make hidden text visible
        if tag == "text":
            opacity = elem.get("opacity")
            stroke_opacity = elem.get("stroke-opacity")
            if opacity == "0" or stroke_opacity == "0":
                elem.set("opacity", "1")
                if "stroke-opacity" in elem.attrib:
                    del elem.attrib["stroke-opacity"]
                elem.set("font-family", "monospace")

                text_content = elem.text or ""
                if text_content:
                    text_id = re.sub(r"[^a-zA-Z0-9]", "-", text_content.lower())
                    text_id = re.sub(r"-+", "-", text_id).strip("-")
                    if text_id:
                        elem.set("id", f"label-{text_id}")

    # Remove stroked-text groups
    for elem in elements_to_remove:
        for potential_parent in root.iter():
            if elem in list(potential_parent):
                potential_parent.remove(elem)
                break

    tree.write(output_path, encoding="unicode", xml_declaration=True)
    return output_path


# =============================================================================
# Full pipeline
# =============================================================================


def export_schematic_to_svg(
    schematic_path: Path,
    output_path: Path | None = None,
    exclude_drawing_sheet: bool = True,
    no_background: bool = True,
    steps: list[int] | None = None,
) -> Path:
    """Export a KiCad schematic to LCARS-compatible SVG.

    Args:
        schematic_path: Path to the .kicad_sch file
        output_path: Output SVG path (defaults to same name as schematic)
        exclude_drawing_sheet: If True, excludes the border/title block
        no_background: If True, creates SVG with transparent background
        steps: List of steps to run (1-4). None means run all steps.

    Returns:
        Path to the generated SVG file
    """
    schematic_path = Path(schematic_path).resolve()
    if not schematic_path.exists():
        raise FileNotFoundError(f"Schematic not found: {schematic_path}")

    if output_path is None:
        output_path = schematic_path.with_suffix(".svg")
    else:
        output_path = Path(output_path).resolve()

    output_dir = output_path.parent
    output_dir.mkdir(parents=True, exist_ok=True)

    if steps is None:
        steps = [1, 2, 3, 4]

    current_svg = output_path

    # Step 1: Export from KiCad
    if 1 in steps:
        temp_raw = output_dir / f"{schematic_path.stem}_raw.svg"
        step_export_kicad(schematic_path, temp_raw, exclude_drawing_sheet, no_background)
        current_svg = temp_raw
    else:
        # If skipping step 1, input SVG must already exist
        if not output_path.exists():
            raise FileNotFoundError(
                f"Skipping step 1 but input SVG not found: {output_path}"
            )
        current_svg = output_path

    # Step 2: Scour
    if 2 in steps:
        temp_scoured = output_dir / f"{schematic_path.stem}_scoured.svg"
        try:
            step_scour(current_svg, temp_scoured)
            # Clean up previous temp file
            if current_svg != output_path and current_svg.exists():
                current_svg.unlink()
            current_svg = temp_scoured
        except (subprocess.CalledProcessError, FileNotFoundError) as e:
            click.echo(f"Warning: scour failed, skipping: {e}", err=True)

    # Step 3: Add IDs
    if 3 in steps:
        temp_ids = output_dir / f"{schematic_path.stem}_ids.svg"
        step_add_ids(current_svg, schematic_path, temp_ids)
        if current_svg != output_path and current_svg.exists():
            current_svg.unlink()
        current_svg = temp_ids

    # Step 4: Convert text
    if 4 in steps:
        step_convert_text(current_svg, output_path)
        if current_svg != output_path and current_svg.exists():
            current_svg.unlink()
        current_svg = output_path
    else:
        # Move final temp to output
        if current_svg != output_path:
            shutil.move(current_svg, output_path)
            current_svg = output_path

    return output_path


def print_stats(svg_path: Path) -> None:
    """Print verification statistics for an SVG file."""
    content = svg_path.read_text()
    id_count = content.count('id="')
    style_count = content.count('style="')
    text_count = content.count("<text")
    stroked_count = content.count("stroked-text")
    file_size = svg_path.stat().st_size

    click.echo(f"\nExported to: {svg_path}")
    click.echo(f"File size: {file_size:,} bytes")
    click.echo(f"\nVerification:")
    click.echo(f"  IDs added: {id_count}")
    click.echo(f"  Inline styles remaining: {style_count}")
    click.echo(f"  Text elements: {text_count}")
    click.echo(f"  Stroked-text groups: {stroked_count}")


# =============================================================================
# CLI
# =============================================================================


@click.command()
@click.argument(
    "schematic",
    type=click.Path(exists=True, path_type=Path),
    required=False,
)
@click.option(
    "-o", "--output",
    type=click.Path(path_type=Path),
    help="Output SVG path or directory (default: same as schematic with .svg extension)",
)
@click.option(
    "--step", "-s",
    type=click.Choice(["1", "2", "3", "4", "all"]),
    multiple=True,
    default=["all"],
    help="Steps to run: 1=kicad export, 2=scour, 3=add IDs, 4=convert text. "
         "Can be specified multiple times. Default: all",
)
@click.option(
    "--keep-drawing-sheet",
    is_flag=True,
    help="Include the drawing sheet border (default: excluded)",
)
@click.option(
    "--with-background",
    is_flag=True,
    help="Include background color (default: transparent)",
)
@click.option(
    "--stats/--no-stats",
    default=True,
    help="Print verification statistics (default: enabled)",
)
def main(
    schematic: Path | None,
    output: Path | None,
    step: tuple[str, ...],
    keep_drawing_sheet: bool,
    with_background: bool,
    stats: bool,
):
    """Export KiCad schematic to LCARS-compatible SVG.

    If SCHEMATIC is not provided, exports demo-diagram/demo-diagram.kicad_sch.

    \b
    Steps:
      1. Export from KiCad (kicad-cli sch export svg)
      2. Optimize with scour (inline styles -> presentation attributes)
      3. Add IDs to components based on schematic data
      4. Convert stroked text to native text elements

    \b
    Examples:
      # Run all steps on demo schematic
      python export_svg.py

      # Export a specific schematic
      python export_svg.py path/to/schematic.kicad_sch

      # Run only scour optimization on existing SVG
      python export_svg.py schematic.kicad_sch -s 2

      # Run steps 3 and 4 only (add IDs and convert text)
      python export_svg.py schematic.kicad_sch -s 3 -s 4

      # Export with custom output path
      python export_svg.py schematic.kicad_sch -o output.svg
    """
    # Default to demo schematic if not provided
    if schematic is None:
        script_dir = Path(__file__).resolve().parent
        workspace_root = script_dir.parent
        schematic = workspace_root / "demo-diagram" / "demo-diagram.kicad_sch"

    # Parse steps
    if "all" in step:
        steps = [1, 2, 3, 4]
    else:
        steps = sorted(set(int(s) for s in step))

    # Default output path
    if output is None:
        output = schematic.with_suffix(".svg")
    elif output.is_dir() or (not output.exists() and not output.suffix):
        # Output is a directory - use schematic name inside it
        output.mkdir(parents=True, exist_ok=True)
        output = output / schematic.with_suffix(".svg").name

    step_names = {
        1: "KiCad export",
        2: "scour optimization",
        3: "add IDs",
        4: "convert text",
    }
    running = ", ".join(step_names[s] for s in steps)
    click.echo(f"Exporting {schematic.name} (steps: {running})...")

    try:
        svg_path = export_schematic_to_svg(
            schematic,
            output_path=output,
            exclude_drawing_sheet=not keep_drawing_sheet,
            no_background=not with_background,
            steps=steps,
        )

        if stats:
            print_stats(svg_path)

    except FileNotFoundError as e:
        raise click.ClickException(str(e))
    except subprocess.CalledProcessError as e:
        raise click.ClickException(f"Export failed: {e.stderr}")


if __name__ == "__main__":
    main()
