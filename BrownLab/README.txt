BROWN LAB   |   Offline Python + HTML
Extract the entire ZIP into a writable folder. Windows: double-click Start.bat.
Or run python brown.py (python3 brown.py on Mac/Linux). Python 3.9+ with the
standard library and a modern browser are required. No pip or web access.
Leave the terminal open. If the page does not open, copy the printed address
into your browser. Do not open index.html directly. Use one tab per session.
To quit, close the tab and press Ctrl+C in the terminal.

1. Enter whole-number lower and upper limits for HSV. Click Lock settings.
   Default H 15-60 degrees, S >18 through 100%, V 0-100%, R>G>B.
   Uncheck RGB ordering for hue ranges outside the orange/yellow sector.
   R>G>B excludes exactly 60 degrees. No hue wrap across 360 is applied.
2. Open a static image. Click around the boundary in order. Scroll to zoom,
   Shift-drag to pan. Zoom in for nearby points. Drag a handle to move it.
   Click Finish polygon after 3 or more vertices. The closing edge is automatic.
   To add more points, click again and finish again. Undo removes the last point.
3. Inspect the teal overlay. Record measurement saves one row. The saved row
   stays unchanged after edits. Recording an edited region adds another row.
   Clear to start another region or open another photo. Only recorded rows
   appear in Export CSV. Export at any time without resetting the session.
4. Automatic UTF-8 CSV backups live under sessions next to brown.py. New
   session unlocks ranges and starts a separate table. Browser reload loses
   unsaved work. Restarting Python creates a new session. Old CSVs remain.

METHOD
The browser decodes the image into oriented 8-bit sRGB canvas RGBA. Only a
loopback server (127.0.0.1, random port) receives the pixels. No photo is
saved by the app. Use consistent lighting, color management and browser.
For repeatability prefer lossless sRGB PNG. Browser decoders, camera settings
and manually drawn outlines can affect results. Very large photos can take
time and memory. The interface limits images to 99 megapixels.
Python evaluates unrounded HSV ratios by integer cross multiplication.
All bounds inclusive except when strict saturation minimum is selected.
Undefined hue (R=G=B) never qualifies. Fully transparent pixels are excluded;
other pixels have equal weight. Original-resolution pixel centers are tested
with even-odd scanlines, left/top inclusive and right/bottom exclusive.
Coordinates are integer image-edge positions from the top left (x right,
y down). This differs from the previous Pillow boundary convention.
Proportion = brown_pixels / total_pixels. Percentage = 100 times proportion.
CSV includes counts, ranges, flags, image dimensions and vertices in order.
For spreadsheet safety a leading apostrophe escapes formula-like filenames.
The numerical tests do not validate the biological meaning of brown.
Run python test_brown.py from this folder to repeat the checks.
