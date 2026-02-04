# SVG Export Feedback for LCARS UI Integration

This document describes changes needed to make KiCad-exported SVGs compatible with our LCARS UI system. The UI uses a library called **nanosvg** to parse SVGs and applies runtime color changes and text overlays based on live data.

## Summary of Required Changes

1. Add `id` attributes to shapes that should be interactive
2. Use presentation attributes instead of inline `style` blocks
3. Keep text as `<text>` elements (not stroked paths)
4. Use shapes with area for data label anchoring (not line-only paths)
5. Keep file size under 100 KB for good performance

---

## 1. Add `id` Attributes to Shapes

### The Problem

The current export has no `id` attributes on shapes:

```xml
<!-- Current output - no way to target this shape -->
<path style="fill:none; stroke:#840000; stroke-width:0.1524;"
      d="M 77.4700,132.0800 ..." />
```

### What We Need

Every shape that should change color or have a label overlay needs a unique `id`:

```xml
<!-- What we need - shape can be targeted by id -->
<path id="resistor-r1" style="fill:none; stroke:#840000; stroke-width:0.1524;"
      d="M 77.4700,132.0800 ..." />
```

### How to Verify

Open your SVG in a text editor and search for `id="`. You should find IDs on:
- Component outlines (resistors, capacitors, ICs, etc.)
- Connection points or pins you want to highlight
- Any shape that should change color based on data

### Suggested ID Naming Convention

Use descriptive, kebab-case IDs that match component designators:

| Component | Suggested ID |
|-----------|--------------|
| Resistor R1 | `resistor-r1` |
| Capacitor C3 | `capacitor-c3` |
| IC U4 | `ic-u4` |
| IC U4 pin 3 | `ic-u4-pin3` |
| Power rail VDD | `rail-vdd` |
| Ground symbol | `gnd-1` (if multiple, use `gnd-2`, etc.) |

---

## 2. Use Presentation Attributes Instead of Inline Styles

### The Problem

The current export uses CSS `style` attributes:

```xml
<!-- Current - inline style block -->
<path style="fill:none; stroke:#840000; stroke-width:0.1524; stroke-opacity:1;"
      d="M 77.4700,132.0800 ..." />
```

Some SVG parsers (including nanosvg) have limited CSS support and may not parse all properties correctly.

### What We Need

Use SVG presentation attributes directly on the element:

```xml
<!-- What we need - presentation attributes -->
<path fill="none" stroke="#840000" stroke-width="0.1524"
      d="M 77.4700,132.0800 ..." />
```

### Conversion Reference

| Inline Style | Presentation Attribute |
|--------------|----------------------|
| `style="fill:#FF0000"` | `fill="#FF0000"` |
| `style="stroke:#0000FF"` | `stroke="#0000FF"` |
| `style="stroke-width:2"` | `stroke-width="2"` |
| `style="fill-opacity:0.5"` | `fill-opacity="0.5"` |
| `style="stroke-opacity:1"` | `stroke-opacity="1"` |
| `style="stroke-linecap:round"` | `stroke-linecap="round"` |
| `style="stroke-linejoin:round"` | `stroke-linejoin="round"` |
| `style="stroke-dasharray:4,2"` | `stroke-dasharray="4,2"` |

### How to Verify

Open your SVG and check that shape elements look like this:

```xml
<circle id="led-d1" cx="100" cy="50" r="5" fill="#00FF00" stroke="#000000" stroke-width="1"/>
```

NOT like this:

```xml
<circle cx="100" cy="50" r="5" style="fill:#00FF00; stroke:#000000; stroke-width:1;"/>
```

---

## 3. Keep Text as Text Elements

### The Problem

The current export converts text to stroked paths:

```xml
<!-- Current - text drawn as paths (not machine-readable) -->
<g class="stroked-text"><desc>GND</desc>
<path d="M76.5024 136.5300 L76.3814 136.4695" />
<path d="M76.3814 136.4695 L76.2000 136.4695" />
<!-- ... dozens more path segments to draw "GND" ... -->
</g>
```

This creates hundreds of tiny path segments per label and the text cannot be styled or read programmatically.

### What We Need

Keep text as actual `<text>` elements:

```xml
<!-- What we need - actual text element -->
<text id="label-gnd-1" x="77.47" y="137.79"
      font-family="monospace" font-size="10" fill="#006464"
      text-anchor="middle">GND</text>
```

### Benefits of Real Text Elements

- Much smaller file size (one element vs. dozens of paths)
- Text can be styled with CSS or presentation attributes
- Screen readers and search can find the text
- Our UI can hide SVG text and overlay its own dynamic labels

### How to Verify

Search your SVG for `<text`. You should see actual text content:

```xml
<text x="100" y="50">R1</text>
```

If you only see `<path>` elements and `class="stroked-text"`, text is being converted to paths.

---

## 4. Use Shapes with Area for Data Label Anchoring

**This is important for components that will have data labels attached.**

The LCARS UI anchors data labels to shapes by finding the shape's bounding box. **Line-only paths have zero width or height, so labels cannot be anchored to them.**

### The Problem

```xml
<!-- Bad for label anchoring - this is just a vertical line with no width -->
<path id="antenna-ae1" d="m179.07 83.82v6.35" stroke="#840000" />
```

The UI calculates bounds as `{minX, minY, width, height}`. For this vertical line:
- width = 0 (line has no horizontal extent)
- **Label anchoring fails because width <= 0**

### What We Need

For components that need data labels, use shapes with actual area:

```xml
<!-- Good - rectangle has width and height -->
<rect id="antenna-ae1" x="177" y="82" width="4" height="10" fill="none" stroke="#840000" />

<!-- Good - circle has diameter -->
<circle id="antenna-ae1" cx="179" cy="87" r="3" fill="none" stroke="#840000" />

<!-- Good - closed path with area -->
<path id="antenna-ae1" d="M177,82 h4 v10 h-4 z" fill="none" stroke="#840000" />
```

### Which Shapes Work

| Shape Type | Works for Labels | Notes |
|------------|------------------|-------|
| `<rect>` | Yes | Has explicit width/height |
| `<circle>` | Yes | Bounds = diameter × diameter |
| `<ellipse>` | Yes | Bounds from rx/ry |
| Closed `<path>` | Yes | If path ends with `z` or `Z` |
| Line `<path>` | **No** | Zero width or height |
| `<line>` | **No** | Zero width or height |
| `<polyline>` | **No** | Unless forms closed area |

### Workaround for Line Elements

For components like antennas, connectors, or test points that are typically drawn as lines, add a small invisible rectangle with the `id` for label anchoring:

```xml
<!-- Visible antenna line (no id needed) -->
<path d="m179.07 83.82v6.35" stroke="#840000" stroke-width=".254" />

<!-- Invisible anchor rectangle for label binding -->
<rect id="antenna-ae1" x="176" y="81" width="6" height="12"
      fill="none" stroke="none" />
```

---

## 5. Complete Example: Before and After

### Before (Current Export Style)

```xml
<?xml version="1.0" standalone="no"?>
<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN"
  "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">
<svg xmlns="http://www.w3.org/2000/svg" version="1.1"
     width="297.0022mm" height="210.0072mm" viewBox="0 0 297 210">
  <desc>Image generated by Eeschema-SVG</desc>

  <!-- No IDs, inline styles, text as paths -->
  <g style="fill:#000000; fill-opacity:1.0; stroke:#000000; stroke-opacity:1.0;">
    <path style="fill:none; stroke:#840000; stroke-width:0.1524;"
          d="M 77.47,132.08 L 77.47,133.35 ..." />
  </g>
  <g class="stroked-text"><desc>GND</desc>
    <path d="M76.50 136.53 L76.38 136.47" />
    <!-- ... many more paths ... -->
  </g>
</svg>
```

### After (Compatible Export Style)

```xml
<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300" width="400" height="300">
  <!-- KiCad schematic export - LCARS compatible -->

  <!-- Component: Ground symbol -->
  <path id="gnd-1" fill="none" stroke="#840000" stroke-width="1.5"
        d="M 77.47,132.08 L 77.47,133.35 ..." />

  <!-- Label for ground (optional - UI may overlay its own) -->
  <text id="label-gnd-1" x="77.47" y="140"
        font-family="monospace" font-size="10" fill="#006464"
        text-anchor="middle">GND</text>

  <!-- Component: Resistor R1 -->
  <path id="resistor-r1" fill="none" stroke="#008000" stroke-width="1.5"
        d="M 100,50 L 100,55 L 95,57 L 105,61 ..." />

  <!-- Component: IC U4 outline -->
  <rect id="ic-u4" x="150" y="80" width="40" height="60"
        fill="none" stroke="#800080" stroke-width="1.5"/>

  <!-- IC U4 pins (individual IDs for per-pin status) -->
  <circle id="ic-u4-pin1" cx="150" cy="90" r="2" fill="#800080"/>
  <circle id="ic-u4-pin2" cx="150" cy="100" r="2" fill="#800080"/>
  <circle id="ic-u4-pin3" cx="190" cy="90" r="2" fill="#800080"/>
</svg>
```

---

## 6. Testing Your Export

### Quick Checklist

Run these checks on your exported SVG:

1. **ID count**: `grep -c 'id="' your-file.svg`
   - Should be > 0 (ideally one per interactive component)

2. **Style attribute count**: `grep -c 'style="' your-file.svg`
   - Should be 0 or very low

3. **Text element count**: `grep -c '<text' your-file.svg`
   - Should match the number of labels in your schematic

4. **Stroked-text count**: `grep -c 'stroked-text' your-file.svg`
   - Should be 0

5. **File size**: Should be reasonable (under 50KB for a simple schematic)
   - The current demo-diagram.svg is ~280KB, mostly due to stroked text paths

### Visual Test

Open the SVG in a web browser and use Developer Tools (F12) to:
1. Inspect elements - each component should be selectable individually
2. Try changing a shape's `fill` or `stroke` attribute - it should work
3. Select text - it should be actual text, not a group of paths

---

## 7. File Size Recommendations

For optimal performance in the LCARS UI:

| Size | Rating | Notes |
|------|--------|-------|
| < 50 KB | Ideal | Fast loading, smooth animations |
| 50-100 KB | Acceptable | Minor performance impact |
| > 100 KB | Too large | May cause lag, reduce complexity |

### Tips for Reducing File Size

- **Simplify paths**: Reduce the number of points in complex curves
- **Remove hidden elements**: Delete layers or objects not visible in the export
- **Optimize precision**: Limit coordinate decimal places (2-3 is usually sufficient)
- **Remove metadata**: Strip editor-specific data (Inkscape, Illustrator tags)
- **Combine paths**: Merge adjacent paths with identical styles
- **Use real text**: Text as `<text>` elements is much smaller than stroked paths

### Checking File Size

```bash
# Check file size
ls -lh your-file.svg

# Or use the analyzer script
python3 scripts/analyze_svg.py your-file.svg
```

---

## 8. Color Recommendations for LCARS Integration

If you want the schematic to match our UI theme, use these colors:

| Purpose | Hex Code | Usage |
|---------|----------|-------|
| Primary lines | `#9999FF` | Default wire/component color |
| Accent/highlight | `#FF9933` | Active components, power indicators |
| Secondary | `#CC99CC` | Less important elements |
| Warning | `#FFCC99` | Components approaching limits |
| Critical | `#CC6666` | Faults, errors, overloads |
| Background detail | `#6688AA` | Grid lines, reference marks |

---

## Questions?

If you have questions about these requirements or need help testing your export, please reach out. We're happy to review sample exports and provide specific feedback.
