PIXEL CALIPER  |  Offline edition

Extract the entire ZIP. No pip, account, server or network is required.

Windows: Double-click Start_Windows.bat. It uses an existing Python 3
with Tk on PATH. If unavailable, it tries to open Offline.html instead.
For an existing Python launcher you can also run py -3 pixel_caliper.py.
macOS or Linux: Run python3 pixel_caliper.py with Python 3.10+ and Tk.
Any modern desktop browser: Open Offline.html directly, even without
Python. Both versions run locally. No photos are transferred.

The Python version uses standard Tk for PNG and GIF. On Windows it can
also convert JPEG, TIFF and BMP to temporary PNG using Windows GDI+.
It uses Pillow if already present for extra formats and smoother zoom.
If a file does not open, use a PNG copy or the offline browser version.
Use a single still image, not an animated or multipage file.

QUICK CHECK
Open Check.png at the default 20% and 80%. Click the two mint cross
centers left to right, then the two orange and the two purple crosses.
Expected approximate results
    Width 500 px   First 100 px   Second 150 px   PD 1.5000
Zoom in to place the clicks. Manual clicks introduce some variation.
The synthetic example tests operation, not biological validity.

MEASURE
1. Adjust either slider in 1% steps. Positions run from 0 to 100 with
   the first always below the second. The last choice applies to new
   images during this session. Restarting restores 20% and 80%.
2. Open images. Click width endpoints in a consistent anatomical order.
   The first is 0% and the second 100%. Mark both edges along the orange
   guide and then both along the purple guide. Each click snaps to its
   perpendicular line. The app does not detect the shape boundary.
3. Use the wheel to zoom, drag to pan, or drag a handle to correct it.
   Editing width or guide one clears both lengths. Editing guide two
   clears only length two. Re-click the edges. Undo recovers previous
   observations. Reset clears clicks. Restore 20/80 resets guide settings.
4. Visit other images via the dropdown. Measured images retain their
   own guides. Export CSV before closing. This saves results, not a
   reopenable session. Use distinct filenames for different specimens.

MATH AND CSV
Each row with a width carries its own first_pct and second_pct measured
from the first width click. The last two lengths are in the same order.
PD = (second / width) / (first / width) = second / first.
PD is dimensionless. It uses unrounded original-pixel measurements.
CSV lengths have two decimals and PD has four. Missing or degenerate
measurements give a blank index. Compare images at consistent positions.
Image rotation does not change the geometry. Perspective distortion,
choice of landmarks and image quality still affect measurements.

CODE
Open pixel_caliper.py in a text editor. Start with guide(), snap() and
measurements(). Photo.change_guides() handles invalidation. Caliper
converts mouse positions into original image coordinates. Run the
tests from this directory with python -m unittest -v. They use numeric
examples and simulated events. The desktop window and Windows decoder
need a local visual check.
