❯ were there other ways we could export the schematic to SVG?                                                                                                                     
                                                                                                                                                                                  
⏺ Based on my research earlier, here are the other approaches I found for exporting KiCad schematics to SVG:                                                                      
                                                                                                                                                                                  
  Existing Tools                                                                                                                                                                  
                                                                                                                                                                                  
  1. KiBot                                                                                                                                                                        
                                                                                                                                                                                  
  https://kibot.readthedocs.io/en/v1.7.0/configuration/outputs/svg_sch_print.html                                                                                                 
                                                                                                                                                                                  
  KiCad automation tool with svg_sch_print output. However, it uses KiCad's built-in plotter internally, so it has the same limitations (stroked text, inline styles, no IDs).    
                                                                                                                                                                                  
  2. SKiDL                                                                                                                                                                        
                                                                                                                                                                                  
  https://github.com/devbisme/skidl                                                                                                                                               
                                                                                                                                                                                  
  Python library for designing circuits in code. Can output SVG schematics, but it's for generating new schematics from Python, not converting existing .kicad_sch files.         
                                                                                                                                                                                  
  3. SchemDraw                                                                                                                                                                    
                                                                                                                                                                                  
  https://schemdraw.readthedocs.io/                                                                                                                                               
                                                                                                                                                                                  
  Python library for drawing circuit diagrams as SVG. Like SKiDL, it's for creating new diagrams programmatically, not parsing KiCad files.                                       
                                                                                                                                                                                  
  4. Stretch                                                                                                                                                                      
                                                                                                                                                                                  
  https://github.com/JarrettR/Stretch                                                                                                                                             
                                                                                                                                                                                  
  KiCad plugin for PCB-to-SVG round-tripping. Works with PCB layouts, not schematics.                                                                                             
                                                                                                                                                                                  
  Alternative Approaches We Could Have Taken                                                                                                                                      
                                                                                                                                                                                  
  1. Parse .kicad_sch directly and render our own SVG                                                                                                                             
                                                                                                                                                                                  
  Instead of using kicad-cli at all, we could:                                                                                                                                    
  - Parse the S-expression format of .kicad_sch                                                                                                                                   
  - Load symbol definitions from KiCad libraries                                                                                                                                  
  - Render everything ourselves to SVG                                                                                                                                            
                                                                                                                                                                                  
  Pros: Full control over output format, native text, custom IDs                                                                                                                  
  Cons: Significant effort to replicate KiCad's rendering (transformations, symbol lookups, wire routing display)                                                                 
                                                                                                                                                                                  
  2. Use KiCad's Python scripting API                                                                                                                                             
                                                                                                                                                                                  
  KiCad has a Python API (pcbnew module), but it's primarily for PCB work. The schematic editor (eeschema) has limited Python exposure.                                           
                                                                                                                                                                                  
  3. Export to PDF then convert to SVG                                                                                                                                            
                                                                                                                                                                                  
  kicad-cli sch export pdf schematic.kicad_sch -o output.pdf                                                                                                                      
  pdf2svg output.pdf output.svg  # or inkscape, poppler                                                                                                                           
                                                                                                                                                                                  
  Pros: Different rendering path                                                                                                                                                  
  Cons: Still has the same text-as-paths issue since KiCad renders text the same way                                                                                              
                                                                                                                                                                                  
  4. Use Inkscape to post-process                                                                                                                                                 
                                                                                                                                                                                  
  Inkscape has powerful SVG manipulation and could potentially be scripted to add IDs or modify elements, but it wouldn't solve the text issue either.                            
                                                                                                                                                                                  
  Why We Took Our Approach                                                                                                                                                        
                                                                                                                                                                                  
  The pipeline we built (kicad-cli → scour → custom post-processing) was chosen because:                                                                                          
                                                                                                                                                                                  
  1. Leverages KiCad's correct rendering - Symbol placement, wire routing, and geometry are all handled correctly by KiCad                                                        
  2. Minimal reimplementation - We don't need to parse symbol libraries or replicate KiCad's layout logic                                                                         
  3. Fixes what can be fixed - scour handles style conversion; we handle IDs and text                                                                                             
  4. Uses hidden text elements - KiCad already embeds the text content (just hidden), so we can reveal it without OCR or font reconstruction                                      
                                                                                                                                                                                  
  The main limitation we can't easily work around is that KiCad's stroke font architecture means true font rendering would require either modifying KiCad itself or fully         
  reimplementing schematic rendering.

