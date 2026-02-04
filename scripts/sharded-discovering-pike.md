# KiCad Schematic to SVG Direct Converter

## Goal

Create a Python script that reads `.kicad_sch` files directly using an S-expression parser library and generates LCARS-compatible SVG output, bypassing the current kicad-cli + post-processing workflow.

## Library Selection: kiutils

After researching available libraries, **kiutils** is the best choice:

| Library | Python | Maturity | Notes |
|---------|--------|----------|-------|
| kiutils | 3.7+ | 1.4.8 stable | Dataclass-based, full schematic+symbol support |
| kicad-sch-api | 3.10+ | Newer | Focused on manipulation, already in requirements |
| kicad-skip | 3.x | Active | Good API but less comprehensive |

kiutils provides:
- `Schematic.from_file()` - Parse .kicad_sch files
- `schematicSymbols` - Placed component instances with position, lib_id, properties
- `libSymbols` - Library symbol definitions with graphical elements (polylines, rectangles, circles, arcs, pins)
- `graphicalItems` - Wires, buses, etc.

## Architecture

```
┌─────────────────┐     ┌──────────────┐     ┌─────────────┐
│  .kicad_sch     │────▶│   kiutils    │────▶│   Renderer  │────▶ SVG
│  (S-expressions)│     │  Schematic   │     │             │
└─────────────────┘     └──────────────┘     └─────────────┘
                              │
                              ▼
                    ┌──────────────────┐
                    │ schematicSymbols │ (placed instances)
                    │ libSymbols       │ (graphical definitions)
                    │ graphicalItems   │ (wires, labels)
                    └──────────────────┘
```

## SVG Spec Compliance (from svg-feedback.md)

1. **IDs on shapes**: `id="resistor-r1"`, `id="ic-u4"` (kebab-case from reference)
2. **Presentation attributes**: `fill="#840000"` not `style="fill:#840000"`
3. **Text as `<text>`**: Real text elements, not stroked paths
4. **Shapes with area**: Use rects/circles for label anchoring (not line paths)
5. **File size**: Under 100KB target

## Implementation Plan

### File: `scripts/kicad_to_svg.py`

#### 1. Parser Module
```python
from kiutils.schematic import Schematic

def load_schematic(path: Path) -> Schematic:
    return Schematic.from_file(str(path))
```

#### 2. Coordinate Transform
- KiCad: Y-down, units in mm (matching SVG)
- Handle symbol rotation (0, 90, 180, 270 degrees)
- Handle mirror (horizontal flip)
- Apply symbol position offset to graphical elements

#### 2b. ViewBox Calculation
```python
def calculate_bounds(schematic: Schematic) -> tuple[float, float, float, float]:
    """Calculate min_x, min_y, width, height from all elements."""
    # Iterate all symbols, wires, labels to find extremes
    # Add padding (e.g., 5mm on each side)
    return (min_x - pad, min_y - pad, width + 2*pad, height + 2*pad)
```

#### 3. SVG Renderer Class
```python
class SchematicRenderer:
    def __init__(self, schematic: Schematic)
    def render(self) -> str  # Returns SVG string

    # Internal methods:
    def _render_symbol(self, sym: SchematicSymbol) -> list[Element]
    def _render_wire(self, wire: Connection) -> Element
    def _render_junction(self, junction) -> Element
    def _render_text(self, text) -> Element
    def _render_label(self, label) -> Element

    # Graphical element rendering (from libSymbols):
    def _render_polyline(self, pl: SyPolyLine, transform) -> Element
    def _render_rectangle(self, rect: SyRect, transform) -> Element
    def _render_circle(self, circ: SyCircle, transform) -> Element
    def _render_arc(self, arc: SyArc, transform) -> Element
    def _render_pin(self, pin: SymbolPin, transform) -> Element
```

#### 4. ID Generation (reuse existing logic)
```python
def ref_to_id(reference: str, lib_id: str) -> str:
    # Use existing logic from export_svg.py
    # e.g., "R1" + "Device:R" -> "resistor-r1"
```

#### 5. SVG Output Structure
```xml
<svg xmlns="http://www.w3.org/2000/svg" viewBox="x y w h" width="Wmm" height="Hmm">
  <!-- Each symbol wrapped in a group with ID -->
  <g id="dac-u1" transform="translate(57.15,87.63)">
    <rect x="-7.62" y="-7.62" width="15.24" height="15.24" ... />
    <path d="..." />
  </g>

  <!-- Wires rendered directly -->
  <path d="M123.19,120.65 L120.65,120.65" stroke="#00AA00" ... />

  <!-- Text as real text elements -->
  <text id="label-gnd-1" x="77.47" y="137.16" ...>GND</text>
</svg>
```
- Use `xml.etree.ElementTree` for building SVG DOM
- ViewBox auto-calculated from content bounds + padding
- All presentation attributes (no `style=""`)
- Proper SVG namespace

### Color Mapping

| KiCad Purpose | Default Color | SVG Attribute |
|---------------|---------------|---------------|
| Component outline | #840000 | stroke |
| Wire | #00AA00 | stroke |
| Text/Label | #006464 | fill |
| Background fill | #FFFFC2 | fill |
| No fill | none | fill="none" |

### CLI Interface

```bash
# Basic usage
python scripts/kicad_to_svg.py demo-diagram/demo-diagram.kicad_sch

# With output path
python scripts/kicad_to_svg.py demo-diagram/demo-diagram.kicad_sch -o output.svg

# Options (matching export_svg.py style)
--stats / --no-stats   # Print verification statistics
```

## Files to Create/Modify

| File | Action | Description |
|------|--------|-------------|
| `scripts/kicad_to_svg.py` | Create | New direct converter script (~300-400 lines) |
| `requirements.txt` | Modify | Add `kiutils>=1.4.0` |
| `scripts/export_svg.py` | Keep | Existing script remains as fallback |

## Testing & Verification

1. **Run on demo schematic**:
   ```bash
   python scripts/kicad_to_svg.py demo-diagram/demo-diagram.kicad_sch -o output.svg
   ```

2. **Verification checks** (from svg-feedback.md):
   ```bash
   grep -c 'id="' output.svg          # Should be > 0
   grep -c 'style="' output.svg       # Should be 0
   grep -c '<text' output.svg         # Should match label count
   grep -c 'stroked-text' output.svg  # Should be 0
   ls -lh output.svg                  # Should be < 100KB
   ```

3. **Visual comparison**: Open in browser alongside current export

## Scope Boundaries

### In Scope
- Schematic symbols (components)
- Wires and buses
- Junctions
- Text labels (local, global, hierarchical)
- Power symbols (+5V, GND)
- Basic shapes (rect, circle, polyline, arc)

### Out of Scope (for initial version)
- Hierarchical sheets
- Images embedded in schematic
- Custom fonts (use monospace fallback)
- Multi-page schematics

## Design Decisions

| Decision | Choice |
|----------|--------|
| ViewBox | Auto-calculate from content with padding |
| Old script | Keep both - new `kicad_to_svg.py` alongside existing `export_svg.py` |
| Pin rendering | Render as line endpoints (pins contribute to symbol bounds) |
| ID assignment | Group all graphical elements per symbol under a `<g id="...">` wrapper |

## Note on Component Bounds

Analysis of the antenna symbol (AE1) shows library symbols typically have multiple graphical elements that together provide adequate bounding area. The antenna has:
- Vertical polyline: (0, 2.54) → (0, -3.81)
- V-shaped chevron: (1.27, 2.54) → (0, -2.54) → (-1.27, 2.54)

Combined bounding box: ~2.54mm × 6.35mm - sufficient for label anchoring. The old export script's issue was mislabeling paths, not zero-width symbols.
