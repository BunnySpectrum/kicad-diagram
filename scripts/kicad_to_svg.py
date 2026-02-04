#!/usr/bin/env python3
"""Direct KiCad schematic to SVG converter.

This script reads .kicad_sch files directly using kiutils and generates
LCARS-compatible SVG output, bypassing the kicad-cli + post-processing workflow.

Features:
- Direct S-expression parsing via kiutils
- Presentation attributes (no inline styles)
- IDs on component groups for targeting
- Real text elements (not stroked paths)
- Auto-calculated viewBox with padding
"""

import math
import re
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

import click
from kiutils.schematic import Schematic
from kiutils.symbol import SymbolLib

# =============================================================================
# Constants
# =============================================================================

# Default colors (KiCad defaults)
COLOR_COMPONENT = "#840000"  # Component outlines
COLOR_WIRE = "#00AA00"  # Wires
COLOR_TEXT = "#006464"  # Text/labels
COLOR_FILL_BG = "#FFFFC2"  # Background fill
COLOR_JUNCTION = "#00AA00"  # Junction dots

# Stroke widths
STROKE_DEFAULT = 0.254  # mm
STROKE_WIRE = 0.254  # mm

# Padding around content (mm)
VIEWBOX_PADDING = 5.0

# Pin length default
PIN_LENGTH_DEFAULT = 2.54  # mm

# Font scaling factor (1.0 = KiCad default size)
FONT_SCALE = 1/3.0


# =============================================================================
# ID Generation
# =============================================================================


def ref_to_id(reference: str, lib_id: str) -> str:
    """Convert a component reference to a kebab-case ID.

    Reuses logic from export_svg.py for consistency.
    """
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


def text_to_id(text: str) -> str:
    """Convert text content to a valid kebab-case ID."""
    text_id = re.sub(r"[^a-zA-Z0-9]", "-", text.lower())
    text_id = re.sub(r"-+", "-", text_id).strip("-")
    return f"label-{text_id}" if text_id else None


def clean_kicad_text(text: str) -> str:
    """Clean KiCad text formatting markers.

    KiCad uses:
    - ~{text} for overline (active low)
    - _{text} for subscript
    - ^{text} for superscript

    We strip these for plain text rendering.
    """
    if not text:
        return ""
    # Remove formatting markers, keeping the text inside braces
    text = re.sub(r"[~_^]\{([^}]*)\}", r"\1", text)
    # Also handle simple ~ prefix (older format)
    text = text.replace("~", "")
    return text


# =============================================================================
# Coordinate Transforms
# =============================================================================


@dataclass
class Transform:
    """2D affine transform for symbol positioning."""

    x: float = 0.0
    y: float = 0.0
    angle: float = 0.0  # degrees
    mirror_x: bool = False  # horizontal flip

    def apply(self, px: float, py: float) -> tuple[float, float]:
        """Apply transform to a point.

        KiCad symbol libraries use Y-up coordinates (math convention),
        but SVG uses Y-down. We flip Y first, then apply other transforms.
        """
        # Flip Y first (symbol Y-up -> SVG Y-down)
        py = -py

        # Mirror (horizontal flip)
        if self.mirror_x:
            px = -px

        # Rotate
        if self.angle != 0:
            rad = math.radians(self.angle)
            cos_a = math.cos(rad)
            sin_a = math.sin(rad)
            px, py = px * cos_a - py * sin_a, px * sin_a + py * cos_a

        # Translate
        return px + self.x, py + self.y


# =============================================================================
# Bounds Tracking
# =============================================================================


class BoundsTracker:
    """Track min/max coordinates for viewBox calculation."""

    def __init__(self):
        self.min_x = float("inf")
        self.min_y = float("inf")
        self.max_x = float("-inf")
        self.max_y = float("-inf")

    def update(self, x: float, y: float):
        """Update bounds with a point."""
        self.min_x = min(self.min_x, x)
        self.min_y = min(self.min_y, y)
        self.max_x = max(self.max_x, x)
        self.max_y = max(self.max_y, y)

    def update_rect(self, x: float, y: float, w: float, h: float):
        """Update bounds with a rectangle."""
        self.update(x, y)
        self.update(x + w, y + h)

    def get_viewbox(self, padding: float = VIEWBOX_PADDING) -> tuple[float, float, float, float]:
        """Get viewBox with padding: (min_x, min_y, width, height)."""
        if self.min_x == float("inf"):
            return (0, 0, 100, 100)  # Default if no elements

        return (
            self.min_x - padding,
            self.min_y - padding,
            self.max_x - self.min_x + 2 * padding,
            self.max_y - self.min_y + 2 * padding,
        )


# =============================================================================
# SVG Renderer
# =============================================================================


class SchematicRenderer:
    """Render a KiCad schematic to SVG."""

    def __init__(self, schematic: Schematic):
        self.schematic = schematic
        self.bounds = BoundsTracker()
        self.lib_symbols = {}  # Cache of library symbol definitions

        # Build library symbol lookup
        for lib_sym in schematic.libSymbols:
            self.lib_symbols[lib_sym.libId] = lib_sym

    def render(self) -> str:
        """Render schematic to SVG string."""
        # Create root SVG element
        root = ET.Element("svg")
        root.set("xmlns", "http://www.w3.org/2000/svg")

        # First pass: render all elements to calculate bounds
        elements = []

        # Render symbols (components)
        for sym in self.schematic.schematicSymbols:
            elem = self._render_symbol(sym)
            if elem is not None:
                elements.append(elem)

        # Render wires (from graphicalItems)
        for item in self.schematic.graphicalItems:
            if hasattr(item, "type") and item.type == "wire":
                elem = self._render_wire(item)
                if elem is not None:
                    elements.append(elem)

        # Render junctions
        for junction in self.schematic.junctions:
            elem = self._render_junction(junction)
            if elem is not None:
                elements.append(elem)

        # Render labels
        for label in self.schematic.labels:
            elem = self._render_label(label)
            if elem is not None:
                elements.append(elem)

        # Render global labels
        for glabel in self.schematic.globalLabels:
            elem = self._render_global_label(glabel)
            if elem is not None:
                elements.append(elem)

        # Render text annotations
        for text in self.schematic.texts:
            elem = self._render_text(text)
            if elem is not None:
                elements.append(elem)

        # Set viewBox based on calculated bounds
        vb = self.bounds.get_viewbox()
        root.set("viewBox", f"{vb[0]:.2f} {vb[1]:.2f} {vb[2]:.2f} {vb[3]:.2f}")
        root.set("width", f"{vb[2]:.2f}mm")
        root.set("height", f"{vb[3]:.2f}mm")

        # Add elements to root
        for elem in elements:
            root.append(elem)

        # Generate XML string with proper indentation
        ET.register_namespace("", "http://www.w3.org/2000/svg")
        ET.indent(root, space="  ")
        return ET.tostring(root, encoding="unicode", xml_declaration=True)

    def _render_symbol(self, sym) -> ET.Element | None:
        """Render a placed schematic symbol."""
        # Get library symbol definition
        lib_sym = self.lib_symbols.get(sym.libId)
        if lib_sym is None:
            return None

        # Get reference and create ID
        reference = None
        for prop in sym.properties:
            if prop.key == "Reference":
                reference = prop.value
                break

        if reference is None:
            return None

        elem_id = ref_to_id(reference, sym.libId)

        # Get position and transform
        pos = sym.position
        transform = Transform(
            x=pos.X,
            y=pos.Y,
            angle=pos.angle if pos.angle else 0,
            mirror_x=sym.mirror is not None and "y" in sym.mirror.lower(),
        )

        # Create group for this symbol
        group = ET.Element("g")
        group.set("id", elem_id)
        group.set("transform", f"translate({pos.X:.2f},{pos.Y:.2f})")

        # Get the unit number for this symbol instance
        unit_num = sym.unit if sym.unit else 1

        # Render graphical elements from library symbol
        for unit in lib_sym.units:
            # Check if this unit applies (unit 0 is common to all)
            unit_id = self._get_unit_id(unit)
            if unit_id != 0 and unit_id != unit_num:
                continue

            # Create local transform (translation already in group)
            local_transform = Transform(
                angle=transform.angle,
                mirror_x=transform.mirror_x,
            )

            # Render graphical items in this unit
            for item in unit.graphicItems:
                item_type = type(item).__name__
                if item_type == "SyPolyLine":
                    self._render_polyline(item, local_transform, group)
                elif item_type == "SyRect":
                    self._render_rectangle(item, local_transform, group)
                elif item_type == "SyCircle":
                    self._render_circle(item, local_transform, group)
                elif item_type == "SyArc":
                    self._render_arc(item, local_transform, group)

            # Render pins
            for pin in unit.pins:
                self._render_pin(pin, local_transform, group, lib_sym)

        # Render property text (Reference, Value)
        for prop in sym.properties:
            if prop.key in ("Reference", "Value") and prop.value and not prop.value.startswith("#"):
                self._render_property_text(prop, transform, group)

        # Update bounds for the group (use position as center estimate)
        self.bounds.update(pos.X - 10, pos.Y - 10)
        self.bounds.update(pos.X + 10, pos.Y + 10)

        return group

    def _get_unit_id(self, unit) -> int:
        """Extract unit number from a symbol unit."""
        if hasattr(unit, "unitId") and unit.unitId is not None:
            return unit.unitId
        return 0

    def _render_polyline(self, pl, transform: Transform, parent: ET.Element):
        """Render a symbol polyline."""
        if not pl.points or len(pl.points) < 2:
            return

        path_data = []
        for i, pt in enumerate(pl.points):
            tx, ty = transform.apply(pt.X, pt.Y)
            cmd = "M" if i == 0 else "L"
            path_data.append(f"{cmd}{tx:.2f},{ty:.2f}")

        path = ET.SubElement(parent, "path")
        path.set("d", " ".join(path_data))
        path.set("fill", self._get_fill(pl))
        path.set("stroke", COLOR_COMPONENT)
        path.set("stroke-width", f"{self._get_stroke_width(pl):.4f}")

    def _render_rectangle(self, rect, transform: Transform, parent: ET.Element):
        """Render a symbol rectangle."""
        # Get corners
        x1, y1 = transform.apply(rect.start.X, rect.start.Y)
        x2, y2 = transform.apply(rect.end.X, rect.end.Y)

        # Normalize to ensure positive width/height
        x_min, x_max = min(x1, x2), max(x1, x2)
        y_min, y_max = min(y1, y2), max(y1, y2)

        elem = ET.SubElement(parent, "rect")
        elem.set("x", f"{x_min:.2f}")
        elem.set("y", f"{y_min:.2f}")
        elem.set("width", f"{x_max - x_min:.2f}")
        elem.set("height", f"{y_max - y_min:.2f}")
        elem.set("fill", self._get_fill(rect))
        elem.set("stroke", COLOR_COMPONENT)
        elem.set("stroke-width", f"{self._get_stroke_width(rect):.4f}")

    def _render_circle(self, circ, transform: Transform, parent: ET.Element):
        """Render a symbol circle."""
        cx, cy = transform.apply(circ.center.X, circ.center.Y)

        elem = ET.SubElement(parent, "circle")
        elem.set("cx", f"{cx:.2f}")
        elem.set("cy", f"{cy:.2f}")
        elem.set("r", f"{circ.radius:.2f}")
        elem.set("fill", self._get_fill(circ))
        elem.set("stroke", COLOR_COMPONENT)
        elem.set("stroke-width", f"{self._get_stroke_width(circ):.4f}")

    def _render_arc(self, arc, transform: Transform, parent: ET.Element):
        """Render a symbol arc."""
        # KiCad arcs: start point, midpoint, end point
        sx, sy = transform.apply(arc.start.X, arc.start.Y)
        mx, my = transform.apply(arc.mid.X, arc.mid.Y)
        ex, ey = transform.apply(arc.end.X, arc.end.Y)

        # Calculate arc parameters from three points
        # For simplicity, approximate with quadratic bezier through midpoint
        path = ET.SubElement(parent, "path")
        path.set("d", f"M{sx:.2f},{sy:.2f} Q{mx:.2f},{my:.2f} {ex:.2f},{ey:.2f}")
        path.set("fill", "none")
        path.set("stroke", COLOR_COMPONENT)
        path.set("stroke-width", f"{self._get_stroke_width(arc):.4f}")

    def _render_pin(self, pin, transform: Transform, parent: ET.Element, lib_sym=None):
        """Render a symbol pin as a line with optional name and number."""
        # Skip hidden pins
        if pin.hide:
            return

        # Pin position is the connection point
        px, py = pin.position.X, pin.position.Y
        length = pin.length if pin.length else PIN_LENGTH_DEFAULT

        # Calculate pin end (inner end, toward symbol body) based on angle
        angle = pin.position.angle if pin.position.angle else 0
        rad = math.radians(angle)
        # Inner end is where pin meets symbol body
        inner_x = px + length * math.cos(rad)
        inner_y = py + length * math.sin(rad)

        # Apply transform to get SVG coordinates
        outer_x, outer_y = transform.apply(px, py)  # Connection point (outer)
        inner_x_svg, inner_y_svg = transform.apply(inner_x, inner_y)  # Symbol body (inner)

        # Render pin line
        line = ET.SubElement(parent, "line")
        line.set("x1", f"{outer_x:.2f}")
        line.set("y1", f"{outer_y:.2f}")
        line.set("x2", f"{inner_x_svg:.2f}")
        line.set("y2", f"{inner_y_svg:.2f}")
        line.set("stroke", COLOR_COMPONENT)
        line.set("stroke-width", f"{STROKE_DEFAULT:.4f}")
        if pin.number:
            line.set("data-pin", pin.number)

        # Determine if we should show pin name and number
        show_name = True
        show_number = True
        name_offset = 0.5  # Default offset from pin end

        if lib_sym:
            show_name = not lib_sym.pinNamesHide
            show_number = not lib_sym.hidePinNumbers
            if lib_sym.pinNamesOffset:
                name_offset = lib_sym.pinNamesOffset

        # Get pin name and number
        pin_name = clean_kicad_text(pin.name) if pin.name else ""
        pin_number = pin.number if pin.number else ""

        # Skip rendering if name is just "~" (no connect)
        if pin_name == "~" or pin_name == "":
            show_name = False

        # Font size for pin text
        font_size = 1.0

        # Render pin name (at inner end, inside symbol)
        if show_name and pin_name:
            name_text = ET.SubElement(parent, "text")
            name_text.set("font-family", "monospace")
            name_text.set("font-size", f"{font_size * FONT_SCALE:.2f}mm")
            name_text.set("fill", COLOR_TEXT)

            # Position name just inside the symbol from pin end
            # Offset based on pin angle (in SVG coords after transform)
            # Note: transform already flipped Y, so we work in SVG space
            if abs(inner_x_svg - outer_x) > abs(inner_y_svg - outer_y):
                # Horizontal pin
                if inner_x_svg > outer_x:  # Pin points right
                    name_text.set("x", f"{inner_x_svg + name_offset:.2f}")
                    name_text.set("text-anchor", "start")
                else:  # Pin points left
                    name_text.set("x", f"{inner_x_svg - name_offset:.2f}")
                    name_text.set("text-anchor", "end")
                name_text.set("y", f"{inner_y_svg + 0.4:.2f}")
            else:
                # Vertical pin
                name_text.set("x", f"{inner_x_svg:.2f}")
                name_text.set("text-anchor", "middle")
                if inner_y_svg > outer_y:  # Pin points down
                    name_text.set("y", f"{inner_y_svg + font_size + name_offset:.2f}")
                else:  # Pin points up
                    name_text.set("y", f"{inner_y_svg - name_offset:.2f}")

            name_text.text = pin_name

        # Render pin number (at outer end, near connection point)
        if show_number and pin_number:
            num_text = ET.SubElement(parent, "text")
            num_text.set("font-family", "monospace")
            num_text.set("font-size", f"{font_size * 0.8 * FONT_SCALE:.2f}mm")
            num_text.set("fill", COLOR_TEXT)

            # Position number near connection point, offset perpendicular to pin
            if abs(inner_x_svg - outer_x) > abs(inner_y_svg - outer_y):
                # Horizontal pin - number above/below
                num_text.set("x", f"{outer_x + (inner_x_svg - outer_x) * 0.3:.2f}")
                num_text.set("y", f"{outer_y - 0.5:.2f}")
                num_text.set("text-anchor", "middle")
            else:
                # Vertical pin - number left/right
                num_text.set("x", f"{outer_x + 0.5:.2f}")
                num_text.set("y", f"{outer_y + (inner_y_svg - outer_y) * 0.3:.2f}")
                num_text.set("text-anchor", "start")

            num_text.text = pin_number

    def _render_property_text(self, prop, transform: Transform, parent: ET.Element):
        """Render a property (Reference/Value) as text."""
        if not prop.value or prop.value.startswith("~"):
            return

        # Get position relative to symbol
        pos = prop.position
        if pos is None:
            return

        # Check if hidden
        if prop.effects and prop.effects.hide:
            return

        text = ET.SubElement(parent, "text")

        # Position relative to symbol (already in translated group)
        rel_x = pos.X - transform.x
        rel_y = pos.Y - transform.y
        text.set("x", f"{rel_x:.2f}")
        text.set("y", f"{rel_y:.2f}")

        # Font settings
        font_size = 1.27  # Default
        if prop.effects and prop.effects.font and prop.effects.font.height:
            font_size = prop.effects.font.height

        text.set("font-family", "monospace")
        text.set("font-size", f"{font_size * FONT_SCALE:.2f}mm")
        text.set("fill", COLOR_TEXT)

        # Text anchor
        if prop.effects and prop.effects.justify:
            justify = prop.effects.justify
            if justify.horizontally == "left":
                text.set("text-anchor", "start")
            elif justify.horizontally == "right":
                text.set("text-anchor", "end")
            else:
                text.set("text-anchor", "middle")
        else:
            text.set("text-anchor", "middle")

        text.text = prop.value

    def _render_wire(self, wire) -> ET.Element | None:
        """Render a wire segment."""
        if not wire.points or len(wire.points) < 2:
            return None

        path_data = []
        for i, pt in enumerate(wire.points):
            cmd = "M" if i == 0 else "L"
            path_data.append(f"{cmd}{pt.X:.2f},{pt.Y:.2f}")
            self.bounds.update(pt.X, pt.Y)

        path = ET.Element("path")
        path.set("d", " ".join(path_data))
        path.set("fill", "none")
        path.set("stroke", COLOR_WIRE)
        path.set("stroke-width", f"{STROKE_WIRE:.4f}")

        return path

    def _render_junction(self, junction) -> ET.Element | None:
        """Render a junction dot."""
        pos = junction.position

        self.bounds.update(pos.X, pos.Y)

        circle = ET.Element("circle")
        circle.set("cx", f"{pos.X:.2f}")
        circle.set("cy", f"{pos.Y:.2f}")
        circle.set("r", "0.5")
        circle.set("fill", COLOR_JUNCTION)

        return circle

    def _render_label(self, label) -> ET.Element | None:
        """Render a local label."""
        if not label.text:
            return None

        pos = label.position
        self.bounds.update(pos.X, pos.Y)

        text = ET.Element("text")
        text.set("x", f"{pos.X:.2f}")
        text.set("y", f"{pos.Y:.2f}")
        text.set("font-family", "monospace")
        text.set("font-size", f"{1.27 * FONT_SCALE:.2f}mm")
        text.set("fill", COLOR_TEXT)

        label_id = text_to_id(label.text)
        if label_id:
            text.set("id", label_id)

        text.text = label.text

        return text

    def _render_global_label(self, glabel) -> ET.Element | None:
        """Render a global label."""
        if not glabel.text:
            return None

        pos = glabel.position
        self.bounds.update(pos.X, pos.Y)

        text = ET.Element("text")
        text.set("x", f"{pos.X:.2f}")
        text.set("y", f"{pos.Y:.2f}")
        text.set("font-family", "monospace")
        text.set("font-size", f"{1.27 * FONT_SCALE:.2f}mm")
        text.set("fill", COLOR_TEXT)

        label_id = text_to_id(glabel.text)
        if label_id:
            text.set("id", f"global-{label_id}")

        text.text = glabel.text

        return text

    def _render_text(self, txt) -> ET.Element | None:
        """Render a text annotation."""
        if not txt.text:
            return None

        pos = txt.position
        self.bounds.update(pos.X, pos.Y)

        text = ET.Element("text")
        text.set("x", f"{pos.X:.2f}")
        text.set("y", f"{pos.Y:.2f}")
        text.set("font-family", "monospace")
        text.set("font-size", f"{1.27 * FONT_SCALE:.2f}mm")
        text.set("fill", COLOR_TEXT)

        text.text = txt.text

        return text

    def _get_fill(self, item) -> str:
        """Get fill color for a graphical item."""
        if hasattr(item, "fill") and item.fill:
            fill_type = item.fill.type if hasattr(item.fill, "type") else None
            if fill_type == "background":
                return COLOR_FILL_BG
            elif fill_type == "outline":
                return COLOR_COMPONENT
        return "none"

    def _get_stroke_width(self, item) -> float:
        """Get stroke width for a graphical item."""
        if hasattr(item, "stroke") and item.stroke:
            if hasattr(item.stroke, "width") and item.stroke.width:
                return item.stroke.width if item.stroke.width > 0 else STROKE_DEFAULT
        return STROKE_DEFAULT


# =============================================================================
# Main Export Function
# =============================================================================


def export_schematic_to_svg(schematic_path: Path, output_path: Path | None = None) -> Path:
    """Export a KiCad schematic to SVG.

    Args:
        schematic_path: Path to the .kicad_sch file
        output_path: Output SVG path (defaults to same name as schematic)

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

    # Load schematic
    schematic = Schematic.from_file(str(schematic_path))

    # Render to SVG
    renderer = SchematicRenderer(schematic)
    svg_content = renderer.render()

    # Write output
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(svg_content)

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
    "-o",
    "--output",
    type=click.Path(path_type=Path),
    help="Output SVG path (default: same as schematic with .svg extension)",
)
@click.option(
    "--stats/--no-stats",
    default=True,
    help="Print verification statistics (default: enabled)",
)
def main(schematic: Path | None, output: Path | None, stats: bool):
    """Convert KiCad schematic to LCARS-compatible SVG.

    This script directly parses .kicad_sch files using kiutils and generates
    clean SVG output with:

    \b
    - IDs on component groups for targeting
    - Presentation attributes (no inline styles)
    - Real text elements (not stroked paths)
    - Auto-calculated viewBox

    \b
    Examples:
      # Convert demo schematic
      python kicad_to_svg.py

      # Convert a specific schematic
      python kicad_to_svg.py path/to/schematic.kicad_sch

      # Specify output path
      python kicad_to_svg.py schematic.kicad_sch -o output.svg
    """
    # Default to demo schematic if not provided
    if schematic is None:
        script_dir = Path(__file__).resolve().parent
        workspace_root = script_dir.parent
        schematic = workspace_root / "demo-diagram" / "demo-diagram.kicad_sch"

    if not schematic.exists():
        raise click.ClickException(f"Schematic not found: {schematic}")

    # Default output path
    if output is None:
        output = schematic.with_suffix(".svg")

    click.echo(f"Converting {schematic.name}...")

    try:
        svg_path = export_schematic_to_svg(schematic, output)

        if stats:
            print_stats(svg_path)

    except FileNotFoundError as e:
        raise click.ClickException(str(e))
    except Exception as e:
        raise click.ClickException(f"Conversion failed: {e}")


if __name__ == "__main__":
    main()
