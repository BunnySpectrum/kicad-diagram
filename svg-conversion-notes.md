# SVG Conversion Analysis

This document describes the approach taken to convert KiCad schematics to LCARS-compatible SVGs.

## Requirements

From `svg-feedback.md`, the SVG output needs:
1. `id` attributes on interactive shapes
2. Presentation attributes instead of inline `style` blocks
3. Text as `<text>` elements, not stroked paths
4. Small file size (under 50KB for simple schematics)

## Tools Evaluated

### KiCad CLI (`kicad-cli sch export svg`)

The built-in KiCad command-line exporter.

**Capabilities:**
- Exports schematic to SVG
- Options for excluding drawing sheet, transparent background, themes

**Limitations:**
- Uses inline `style` attributes on all elements
- Converts all text to stroked paths (fundamental limitation of KiCad's stroke font system)
- No `id` attributes on elements
- No option to preserve text as native `<text>` elements

The stroke font limitation is architectural - KiCad uses Hershey-derived stroke fonts for all schematic text, which are inherently vector paths rather than true typography. There is no CLI option to change this behavior.

### scour

Python SVG optimizer (https://github.com/scour-project/scour).

**Capabilities:**
- Converts inline styles to presentation attributes by default
- Optimizes path data
- Removes unnecessary elements
- Can strip or preserve IDs

**Limitations:**
- Cannot add IDs to elements
- Cannot convert stroked paths back to text
- Does not understand KiCad schematic structure

**Installation:** `pip install scour`

### KiBot

KiCad automation tool (https://kibot.readthedocs.io/).

**Evaluation:** Checked the `svg_sch_print` output type. Does not provide options for text handling, ID generation, or style conversion. Uses KiCad's built-in plotter.

### Stretch

KiCad plugin for PCB-to-SVG round-tripping (https://github.com/JarrettR/Stretch).

**Evaluation:** Designed for PCB layouts, not schematics. Preserves metadata for reimport but does not address text-as-text or ID requirements.

### SKiDL / SchemDraw

Python libraries for programmatic schematic generation.

**Evaluation:** These generate schematics from code rather than post-processing existing exports. Not applicable to our use case.

## Approach Taken

Since no single tool meets all requirements, we built a post-processing pipeline in `scripts/export_svg.py`:

```
KiCad schematic (.kicad_sch)
        │
        ▼
   kicad-cli sch export svg
        │
        ▼
   Raw SVG (inline styles, stroked text, no IDs)
        │
        ▼
   scour (style → presentation attributes)
        │
        ▼
   Optimized SVG
        │
        ▼
   Custom post-processor:
   - Parse schematic for component positions
   - Match SVG elements to components
   - Add id attributes
   - Make hidden <text> visible
   - Remove stroked-text path groups
        │
        ▼
   LCARS-compatible SVG
```

### Why This Approach

1. **Leverage existing tools where possible** - scour handles style conversion well, no need to reimplement

2. **Parse the schematic file** - The `.kicad_sch` file contains component references (U1, R1, etc.) and positions. We use this to match SVG elements to components and generate meaningful IDs.

3. **Use KiCad's hidden text elements** - KiCad's SVG exporter includes both:
   - Hidden `<text>` elements with `opacity="0"` containing the actual text
   - Visible `<g class="stroked-text">` groups with path representations

   We make the hidden text visible and remove the stroked paths. This preserves the text content without needing OCR or font reconstruction.

4. **Spatial matching for IDs** - Components in the schematic have known positions. We match SVG elements to the nearest component and assign IDs like `dac-u1`, `oscillator-y1`, `gnd-12`.

## Results

| Metric | Before | After | Target |
|--------|--------|-------|--------|
| File size | 131 KB | 35 KB | < 50 KB |
| IDs | 0 | 92 | > 0 |
| Inline styles | many | 0 | 0 |
| Stroked-text groups | 80 | 0 | 0 |
| Text elements | 80 (hidden) | 80 (visible) | matches labels |

## Usage

```bash
# Export with default settings
python scripts/export_svg.py

# Or use programmatically
from scripts.export_svg import export_schematic_to_svg
export_schematic_to_svg(
    schematic_path="path/to/schematic.kicad_sch",
    output_path="path/to/output.svg",
    use_native_text=True,
)
```

## Dependencies

- KiCad 9.x (for `kicad-cli`)
- Python 3.10+
- scour (`pip install scour`)

## Limitations

1. **Font appearance** - The native text uses a generic monospace font, which may look different from KiCad's stroke font rendering

2. **ID matching heuristics** - Component-to-element matching uses spatial proximity (15mm threshold). Complex overlapping layouts may have incorrect matches.

3. **Label IDs not unique** - Multiple labels with the same text (e.g., "GND") get the same ID (`label-gnd`). The UI should handle this or we could add sequence numbers.

## Future Improvements

- Add sequence numbers to duplicate label IDs
- Support custom ID naming via configuration
- Add wire/net IDs based on net names from schematic
- Support hierarchical schematics (multiple sheets)
