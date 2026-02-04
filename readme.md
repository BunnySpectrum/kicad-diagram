# KiCad Diagram

Tools for exporting KiCad schematics to SVG with enhanced compatibility for embedded UI systems.

## Features

- Exports KiCad schematics to clean SVG format
- Converts inline styles to presentation attributes (for nanosvg compatibility)
- Adds `id` attributes to components for runtime targeting
- Preserves text as native `<text>` elements instead of stroked paths
- Optimizes file size

## Requirements

- Python 3.10+
- KiCad 9.x (for `kicad-cli`)
- scour (`pip install scour`)

## Installation

```bash
pip install -r requirements.txt
```

## Quick Start

Export a schematic to SVG:

```bash
python scripts/export_svg.py
```

This exports `demo-diagram/demo-diagram.kicad_sch` to `demo-diagram/demo-diagram.svg`.

## Usage

### Command Line

```bash
# Run all steps on demo schematic
python scripts/export_svg.py

# Export a specific schematic
python scripts/export_svg.py path/to/schematic.kicad_sch

# Export with custom output path
python scripts/export_svg.py schematic.kicad_sch -o output.svg

# Run only specific steps
python scripts/export_svg.py schematic.kicad_sch -s 1        # KiCad export only
python scripts/export_svg.py schematic.kicad_sch -s 2        # scour only
python scripts/export_svg.py schematic.kicad_sch -s 3 -s 4   # add IDs + convert text
```

### Steps

The export pipeline has 4 steps that can be run individually or together:

| Step | Name | Description |
|------|------|-------------|
| 1 | KiCad export | Export schematic using `kicad-cli sch export svg` |
| 2 | scour | Optimize SVG, convert inline styles to presentation attributes |
| 3 | add IDs | Add `id` attributes to components based on schematic data |
| 4 | convert text | Make hidden text visible, remove stroked-text paths |

### CLI Options

```
-o, --output PATH         Output SVG path
-s, --step [1|2|3|4|all]  Steps to run (can be repeated)
--keep-drawing-sheet      Include the drawing sheet border
--with-background         Include background color
--stats / --no-stats      Print verification statistics
```

### Python API

```python
from pathlib import Path
from scripts.export_svg import export_schematic_to_svg

svg_path = export_schematic_to_svg(
    schematic_path=Path("path/to/schematic.kicad_sch"),
    output_path=Path("path/to/output.svg"),
    exclude_drawing_sheet=True,  # Remove border/title block
    no_background=True,          # Transparent background
    use_native_text=True,        # Use <text> elements instead of paths
)

print(f"Exported to {svg_path}")
```

### Export Options

| Option | Default | Description |
|--------|---------|-------------|
| `exclude_drawing_sheet` | `True` | Removes the schematic border and title block |
| `no_background` | `True` | Creates SVG with transparent background |
| `use_native_text` | `True` | Uses native `<text>` elements instead of stroked paths |

## Output Format

The exported SVG includes:

- **Presentation attributes** instead of inline styles for nanosvg compatibility
- **Component IDs** like `dac-u1`, `resistor-r1`, `oscillator-y1`
- **Label IDs** like `label-gnd`, `label-vdd`
- **Native text** with monospace font

Example output:

```xml
<rect id="oscillator-y1" x="69.85" y="115.57" width="15.24" height="10.16" fill="#FFFFC2" />
<text id="label-y1" x="69.84" y="127.63" font-family="monospace" font-size="1.69">Y1</text>
```

## Project Structure

```
├── demo-diagram/           # Example KiCad project
│   ├── demo-diagram.kicad_sch
│   └── demo-diagram.svg    # Generated output
├── scripts/
│   ├── edit_schematic.py   # Programmatic schematic generation
│   └── export_svg.py       # SVG export with post-processing
├── notes.md                # KiCad symbol library reference
├── svg-feedback.md         # SVG requirements for LCARS UI
└── svg-conversion-notes.md # Technical analysis of conversion approach
```

## Documentation

- [notes.md](notes.md) - KiCad symbol library reference
- [svg-feedback.md](svg-feedback.md) - SVG requirements for LCARS UI integration
- [svg-conversion-notes.md](svg-conversion-notes.md) - Technical analysis of the conversion approach

## License

MIT
