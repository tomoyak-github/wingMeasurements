"""Pixel Caliper • desktop measurements in original image pixels.

Read from top to bottom. The math is independent of the interface, so you
can reuse it in other scripts or experiment with it in test_caliper.py.
"""
import csv
import math
from dataclasses import dataclass, field
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import sys
import tempfile

# Pillow is optional. No installer, package manager, or network service runs.
try:
    from PIL import Image, ImageOps, ImageTk
    READ_ERRORS = (OSError, ValueError, tk.TclError, Image.DecompressionBombError)
except ImportError:
    Image = None
    READ_ERRORS = (OSError, ValueError, tk.TclError)

# 1. Geometry ------------------------------------------------------------
# Each point is (x, y). The top left is (0, 0), and y increases downward.
# Points 0,1 define width. Points 2,3 measure the first guide. Points 4,5 measure the second.
DEFAULT = (20, 80)
EPS = 1e-8  # Ignore floating point noise near zero, in image pixels.
COLORS = ("#67e5c3", "#ffb361", "#be9aff")
PANEL, DARK, TEXT = "#1c222b", "#101419", "#eff5fa"


def guide(points, index, size, pair=DEFAULT):
    """Return the guide's origin, unit direction and allowable distance range."""
    (x, y), (end_x, end_y) = points[:2]
    dx, dy = end_x - x, end_y - y
    width = math.hypot(dx, dy)
    if not (0 <= pair[0] < pair[1] <= 100):
        raise ValueError("Guide positions must be ordered percentages.")
    if not math.isfinite(width) or width <= EPS:
        raise ValueError("Choose two different width endpoints.")

    # Move a fraction of the way along the full width vector.
    fraction = pair[0 if index < 4 else 1] / 100
    origin = (x + fraction * dx, y + fraction * dy)

    # A 90-degree turn swaps the components and changes one sign.
    # Dividing by width makes one step along this vector exactly one pixel.
    normal = (-dy / width, dx / width)

    # A point on the line is origin + t * normal. Intersect its allowed
    # x and y intervals to keep the entire guide inside the image.
    low, high = -math.inf, math.inf
    for start, step, limit in zip(origin, normal, size):
        if step:
            edges = (-start / step, (limit - start) / step)
            low, high = max(low, min(edges)), min(high, max(edges))
    return origin, normal, low, high


def along(origin, normal, t):
    return (origin[0] + t * normal[0], origin[1] + t * normal[1])


def snap(points, index, click, size, pair=DEFAULT):
    """Project a click onto its guide. Width endpoints can move freely."""
    if index < 2:
        return click
    origin, normal, low, high = guide(points, index, size, pair)
    # The dot product retains only the part of the click parallel to the
    # guide. A sideways mouse error therefore does not tilt the measurement.
    t = sum((c - o) * n for c, o, n in zip(click, origin, normal))
    return along(origin, normal, max(low, min(high, t)))


def measurements(points):
    """Keep full precision until display or export. None means unavailable."""
    width, first, second = [
        math.dist(points[i], points[i + 1]) if len(points) > i + 1 else None
        for i in (0, 2, 4)
    ]
    pd = None
    if all(v is not None and math.isfinite(v) and v > EPS for v in (width, first, second)):
        # Both lengths are normalized by the SAME width. It cancels out.
        # Example: (150 / 500) / (100 / 500) = 150 / 100 = 1.5.
        pd = second / first
    return width, first, second, pd


def formatted(points):
    return ["" if value is None else format(value, ".4f" if i == 3 else ".2f")
            for i, value in enumerate(measurements(points))]


# 2. Data for each photograph -------------------------------------------
@dataclass
class Photo:
    path: Path
    points: list = field(default_factory=list)
    history: list = field(default_factory=list)

    pair: tuple = DEFAULT

    def change_guides(self, pair):
        # The old edge locations are observations, not predictions. Keep only
        # measurements that still refer to the same line. Undo restores both.
        a, b = pair
        if not 0 <= a < b <= 100:
            raise ValueError("Choose two distinct, ordered guide positions.")
        if pair != self.pair:
            if len(self.points) > (4 if a == self.pair[0] else 2):
                self.history.append((self.points, self.pair))
            self.points = self.points[:4 if a == self.pair[0] else 2]
            self.pair = pair

    def place(self, click, size, index=None):
        """Add a point, or move an existing one. Save a snapshot for Undo."""
        old = self.points
        index = len(old) if index is None else index
        if index >= 6:
            return
        new = old.copy()
        if not all(math.isfinite(v) and 0 <= v <= bound for v, bound in zip(click, size)):
            return
        point = snap(old, index, click, size, self.pair)
        if index == len(old):
            new.append(point)
        else:
            new[index] = point
        if len(new) >= 2 and math.dist(*new[:2]) <= EPS:
            return
        if index >= 2 and index % 2 and math.dist(new[index-1], point) <= EPS:
            return
        if index < 2 and new != old:
            new = new[:2]  # A changed width invalidates both cross sections.
        if new != old:
            self.history.append((old, self.pair))
            self.points = new


def export_csv(path, photos):
    with open(path, "w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(["image", "first_pct", "second_pct", "width_px", "length_first_px", "length_second_px", "PD_index"])
        for photo in photos:
            if len(photo.points) >= 2:
                name = photo.path.name
                if name.lstrip().startswith(("=", "+", "-", "@")):
                    name = "'" + name  # Keep spreadsheet formulas out of filenames.
                writer.writerow([name, *photo.pair, *formatted(photo.points)])


def windows_png(path, destination):
    """Use the Windows image decoder for JPEG, BMP and TIFF without pip."""
    import ctypes as ct
    import uuid
    dll = ct.WinDLL("gdiplus.dll")
    handle, bitmap = ct.c_size_t(), ct.c_void_p()

    class Startup(ct.Structure):
        _fields_ = [("version", ct.c_uint), ("callback", ct.c_void_p),
                    ("no_thread", ct.c_int), ("no_codecs", ct.c_int)]

    def check(status):
        if status:
            raise OSError(f"Windows image decoder error {status}. Try a PNG copy.")

    check(dll.GdiplusStartup(ct.byref(handle), ct.byref(Startup(1)), None))
    try:
        check(dll.GdipLoadImageFromFile(ct.c_wchar_p(str(path)), ct.byref(bitmap)))
        # Apply EXIF orientation if present, so 0% starts on the visible side.
        class Property(ct.Structure):
            _fields_ = [("id", ct.c_uint), ("length", ct.c_uint),
                        ("type", ct.c_ushort), ("value", ct.c_void_p)]
        length = ct.c_uint()
        if not dll.GdipGetPropertyItemSize(bitmap, 274, ct.byref(length)) and 0 < length.value < 4096:
            buf = ct.create_string_buffer(length.value)
            if not dll.GdipGetPropertyItem(bitmap, 274, length, buf):
                prop = Property.from_buffer(buf)
                if prop.type == 3 and prop.length == 2 and prop.value:
                    orientation = ct.c_ushort.from_address(prop.value).value
                    rotation = {2:4, 3:2, 4:6, 5:5, 6:1, 7:7, 8:3}.get(orientation, 0)
                    if rotation:
                        check(dll.GdipImageRotateFlip(bitmap, rotation))
        encoder = ct.create_string_buffer(uuid.UUID("557cf406-1a04-11d3-9a73-0000f81ef32e").bytes_le)
        check(dll.GdipSaveImageToFile(bitmap, ct.c_wchar_p(str(destination)), encoder, None))
    finally:
        if bitmap.value:
            dll.GdipDisposeImage(bitmap)
        dll.GdiplusShutdown(handle)


class TkRaster:
    """Use Tk alone for PNG/GIF/PPM. Render only the visible crop at high zoom."""
    def __init__(self, path):
        try:
            self.source = tk.PhotoImage(file=str(path))
        except tk.TclError:
            if sys.platform != "win32":
                raise ValueError("Open a PNG or GIF, or use Offline.html for JPEG.")
            with tempfile.TemporaryDirectory() as folder:
                png = Path(folder) / "view.png"
                windows_png(path, png)
                self.source = tk.PhotoImage(file=str(png))
        self.width, self.height = self.source.width(), self.source.height()
        self.size = self.width, self.height

    def render(self, w, h, scale, left, top):
        # Tk supports integer zoom and reciprocal subsampling. Round the
        # translation once and use the same values for rendering and clicks.
        zoom, step = max(1, round(scale)), max(1, round(1/scale))
        x = max(0, math.floor(-left/scale))
        y = max(0, math.floor(-top/scale))
        right = min(self.width, math.ceil((w-left)/scale))
        bottom = min(self.height, math.ceil((h-top)/scale))
        if right <= x or bottom <= y:
            return None, 0, 0
        # Sample near each displayed pixel's center. Align the crop to the
        # original grid so panning cannot change which source rows are used.
        x, y = x // step * step, y // step * step
        sx = min(right-1, x + step//2)
        sy = min(bottom-1, y + step//2)
        view = tk.PhotoImage()
        view.tk.call(str(view), "copy", str(self.source), "-from", sx, sy, right, bottom,
                     "-subsample", step, step, "-zoom", zoom, zoom)
        return view, left + x*scale, top + y*scale


def read_image(path):
    if Image is None:
        return TkRaster(path)
    with Image.open(path) as source:
        # Honor camera orientation before assigning coordinates to the photo.
        return ImageOps.exif_transpose(source).convert("RGBA")


# 3. Desktop interface ---------------------------------------------------
class Caliper:
    def __init__(self, root):
        self.root = root
        root.title("Pixel Caliper")
        root.geometry("1100x730")
        root.minsize(780, 600)
        self.photos = []
        self.next_pair = DEFAULT
        self.pair = DEFAULT
        self.photo = self.image = self.drag = None
        self.scale, self.left, self.top = 1, 0, 0

        sidebar = tk.Frame(root, bg=PANEL, width=285)
        sidebar.pack(side="right", fill="y")
        sidebar.pack_propagate(False)
        self.canvas = tk.Canvas(root, bg=DARK, highlightthickness=0, cursor="crosshair")
        self.canvas.pack(fill="both", expand=True)

        def label(text, color=TEXT, size=11):
            widget = tk.Label(sidebar, text=text, fg=color, bg=PANEL, anchor="w",
                              justify="left", wraplength=245, font=("Arial", size))
            widget.pack(fill="x", padx=18, pady=3)
            return widget

        def button(parent, text, action, primary=False):
            widget = tk.Button(parent, text=text, command=action, relief="flat",
                               bg=COLORS[0] if primary else "#343e4c",
                               fg=DARK if primary else TEXT, pady=4, cursor="hand2")
            widget.pack(side="left", expand=True, fill="x", padx=3)

        def row():
            frame = tk.Frame(sidebar, bg=PANEL)
            frame.pack(fill="x", padx=15, pady=4)
            return frame

        label("Pixel Caliper", size=19)
        button(row(), "Open images…", self.open_files, True)
        self.choose = ttk.Combobox(sidebar, state="readonly")
        self.choose.pack(fill="x", padx=18, pady=6)
        self.choose.bind("<<ComboboxSelected>>", lambda e: self.select(self.choose.current()))
        self.status = label("", "#b0becf", 10)
        self.knobs = []
        for i, pct in enumerate(DEFAULT):
            line = row()
            var = tk.IntVar(value=pct)
            caption = tk.Label(line, text=f"{pct}%", width=5, fg=COLORS[i+1], bg=PANEL)
            caption.pack(side="right")
            slider = tk.Scale(line, orient="horizontal", from_=0, to=100, resolution=1,
                              variable=var, showvalue=False, bg=PANEL, troughcolor=DARK,
                              highlightthickness=0, activebackground=COLORS[i+1],
                              command=lambda value, k=i: self.change(k, int(float(value))))
            slider.pack(fill="x", expand=True)
            self.knobs.append((var, caption))
        button(row(), "Restore 20% and 80%", lambda: self.apply_pair(DEFAULT))
        self.results = [label("", color, 12) for color in (*COLORS, TEXT)]
        self.tip = label("", "#c1cbd9")
        controls = row()
        button(controls, "−", lambda: self.zoom(0.8))
        button(controls, "Fit", self.fit)
        button(controls, "+", lambda: self.zoom(1.25))
        edits = row()
        button(edits, "Undo", self.undo)
        button(edits, "Reset", self.reset)
        button(row(), "Export CSV…", self.export)
        self.note = label("", "#a3b1c2", 10)

        # Tk calls these methods when a mouse or keyboard event occurs.
        c = self.canvas
        c.bind("<Configure>", lambda e: self.fit())
        c.bind("<ButtonPress-1>", self.press)
        c.bind("<B1-Motion>", self.move)
        c.bind("<ButtonRelease-1>", self.release)
        c.bind("<Motion>", self.preview)
        c.bind("<Leave>", lambda e: c.delete("preview"))
        c.bind("<MouseWheel>", lambda e: self.zoom(1.2 if e.delta > 0 else 1/1.2, e))
        c.bind("<Button-4>", lambda e: self.zoom(1.2, e))
        c.bind("<Button-5>", lambda e: self.zoom(1/1.2, e))
        root.bind("<Control-z>", lambda e: self.undo())
        root.bind("<Control-o>", lambda e: self.open_files())
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.dirty = False
        self.sync_controls()

    def sync_controls(self):
        for (var, caption), pct in zip(self.knobs, self.pair):
            var.set(pct)
            caption.config(text=f"{pct}%")
        a, b = self.next_pair
        self.note.config(text=f"New images use {a}% and {b}%.\nWheel to zoom • Drag to pan")

    def change(self, i, value):
        a, b = self.pair
        self.apply_pair((min(value, b-1), b) if i == 0 else (a, max(a+1, value)))

    def apply_pair(self, pair):
        if self.photo and self.photo.pair != pair:
            self.dirty |= len(self.photo.points) >= 2
            self.photo.change_guides(pair)
        self.next_pair = self.pair = pair
        self.sync_controls()
        self.overlay()

    def open_files(self):
        paths = filedialog.askopenfilenames(title="Choose photographs", filetypes=[
            ("Images", "*.jpg *.jpeg *.png *.bmp *.webp *.gif *.tif *.tiff"),
            ("All files", "*")])
        start = len(self.photos)
        self.photos.extend(Photo(Path(path)) for path in paths)
        self.choose["values"] = [f"{i+1}   {p.path.name}" for i, p in enumerate(self.photos)]
        for index in range(start, len(self.photos)):
            if self.select(index):
                break

    def select(self, index):
        # Load only the active photo into memory. Each photo keeps its clicks.
        photo = self.photos[index]
        try:
            image = read_image(photo.path)
        except READ_ERRORS as exc:
            messagebox.showerror("Cannot open image", str(exc))
            if self.photo:
                self.choose.current(next(i for i, item in enumerate(self.photos)
                                         if item is self.photo))
            else:
                self.choose.set("")
            return False
        self.photo, self.image, self.drag = photo, image, None
        if not photo.points:
            photo.pair = self.next_pair
        self.pair = photo.pair
        self.sync_controls()
        self.choose.current(index)
        self.fit()
        return True

    # 4. Display coordinates versus original image coordinates ------------
    def screen(self, point):
        x, y = point
        return self.left + x * self.scale, self.top + y * self.scale

    def original(self, x, y):
        # Invert the display transform BEFORE calculating any distance.
        return (x - self.left) / self.scale, (y - self.top) / self.scale

    def inside(self, point):
        return all(0 <= value <= limit for value, limit in zip(point, self.image.size))

    def fit(self):
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        if self.image:
            iw, ih = self.image.size
            self.scale = min(max(1, w - 36) / iw, max(1, h - 36) / ih)
            if isinstance(self.image, TkRaster):
                self.scale = 1 / math.ceil(1/self.scale) if self.scale < 1 else int(self.scale)
            self.left, self.top = (w - iw*self.scale)/2, (h - ih*self.scale)/2
        self.draw()

    def zoom(self, factor, event=None):
        if not self.image:
            return
        x, y = ((event.x, event.y) if event else
                (self.canvas.winfo_width()/2, self.canvas.winfo_height()/2))
        u, v = self.original(x, y)
        if isinstance(self.image, TkRaster):
            # Step through ..., 1/3, 1/2, 1, 2, 3, ... without resampling drift.
            level = round(self.scale-1 if self.scale >= 1 else 1-1/self.scale)
            level = max(-999, min(199, level + (1 if factor > 1 else -1)))
            self.scale = level+1 if level >= 0 else 1/(1-level)
        else:
            self.scale = max(0.001, min(200, self.scale * factor))
        # Keep the pixel under the mouse stationary during zoom.
        self.left, self.top = x - u*self.scale, y - v*self.scale
        self.draw()

    def draw(self):
        c = self.canvas
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if self.image:
            # Render only the visible rectangle to avoid allocating a huge
            # bitmap when the user zooms far into a high-resolution photo.
            if isinstance(self.image, TkRaster):
                self.left, self.top = round(self.left), round(self.top)
                self.bitmap, x, y = self.image.render(w, h, self.scale, self.left, self.top)
                if self.bitmap:
                    c.create_image(x, y, anchor="nw", image=self.bitmap)
            else:
                inverse = 1 / self.scale
                view = self.image.transform((w, h), Image.Transform.AFFINE,
                    (inverse, 0, -self.left*inverse, 0, inverse, -self.top*inverse),
                    resample=Image.Resampling.NEAREST if self.scale >= 3 else Image.Resampling.BILINEAR)
                self.bitmap = ImageTk.PhotoImage(view)  # Keep a Python reference.
                c.create_image(0, 0, anchor="nw", image=self.bitmap)
            self.status.config(text=f"{self.image.width} × {self.image.height} px   •   {self.scale:.1%}")
        else:
            c.create_text(w/2, h/2, text="Open an image to begin", fill=TEXT, font=("Arial", 18))
        self.overlay()

    def overlay(self):
        c = self.canvas
        c.delete("marks")
        c.delete("preview")
        points = self.photo.points if self.photo else []
        a, b = self.pair
        if len(points) >= 2:
            for i, caption in [(2, f"{a}%"), (4, f"{b}%")]:
                origin, normal, low, high = guide(points, i, self.image.size, self.pair)
                start, end = [self.screen(along(origin, normal, t)) for t in (low, high)]
                color = COLORS[i//2]
                c.create_line(*start, *end, fill=color, dash=(6, 5), width=2, tags="marks")
                x, y = self.screen(origin)
                c.create_rectangle(x+5, y-24, x+49, y-4, fill=DARK, outline="", tags="marks")
                c.create_text(x+27, y-14, text=caption, fill=color, tags="marks")
        for i, point in enumerate(points):
            x, y = self.screen(point)
            color = COLORS[i//2]
            if i % 2:
                start = self.screen(points[i-1])
                for stroke, width in [(DARK, 4), (color, 2)]:
                    c.create_line(*start, x, y, fill=stroke, width=width, tags="marks")
            c.create_oval(x-5, y-5, x+5, y+5, fill=color, outline=DARK, tags="marks")
        names = ("Width", f"Length at {a}%", f"Length at {b}%", "PD index")
        for i, value in enumerate(formatted(points)):
            units = " px" if i < 3 and value else ""
            self.results[i].config(text=f"{names[i]}    {value or '—'}{units}")
        steps = ["Click the first width endpoint (0%).", "Click the other width endpoint (100%).",
                 f"{a}% • Click the first edge.", f"{a}% • Click the opposite edge.",
                 f"{b}% • Click the first edge.", f"{b}% • Click the opposite edge.",
                 "Complete. Adjust points or choose the next image."]
        if len(points) == 6 and measurements(points)[3] is None:
            steps[6] = "Separate the endpoints of each length to calculate PD."
        self.tip.config(text=steps[len(points)] if self.image else "Choose one or more images.")

    # 5. Mouse interactions ---------------------------------------------
    def preview(self, event):
        self.canvas.delete("preview")
        if not self.image or self.drag or len(self.photo.points) == 6:
            return
        click = self.original(event.x, event.y)
        if self.inside(click):
            points = self.photo.points
            x, y = self.screen(snap(points, len(points), click, self.image.size, self.pair))
            self.canvas.create_oval(x-4, y-4, x+4, y+4, outline=COLORS[len(points)//2],
                                    width=2, tags="preview")

    def press(self, event):
        if not self.image:
            return
        cursor = (event.x, event.y)
        distances = [math.dist(cursor, self.screen(p)) for p in self.photo.points]
        index = distances.index(min(distances)) if distances and min(distances) <= 9 else None
        self.drag = (cursor, index, self.left, self.top, self.photo.points, len(self.photo.history))

    def move(self, event):
        if not self.drag:
            return
        (x, y), index, left, top, old, count = self.drag
        dx, dy = event.x - x, event.y - y
        if index is None:
            self.left, self.top = left + dx, top + dy
            self.draw()
        else:
            # Start each preview from the original snapshot, so one drag
            # produces one Undo step and repeated motion cannot cause drift.
            self.photo.points = old
            del self.photo.history[count:]
            target = (old[index][0] + dx/self.scale, old[index][1] + dy/self.scale)
            bounded = tuple(max(0, min(t, limit)) for t, limit in zip(target, self.image.size))
            self.photo.place(bounded, self.image.size, index)
            self.dirty = True
            self.overlay()

    def release(self, event):
        if not self.drag:
            return
        cursor, index, left, top, old, count = self.drag
        if math.dist(cursor, (event.x, event.y)) < 3:
            self.left, self.top = left, top
            self.photo.points = old
            del self.photo.history[count:]
            click = self.original(event.x, event.y)
            if self.inside(click) and len(old) < 6:
                self.photo.place(click, self.image.size)
                self.dirty = True
            self.draw()
        else:
            self.move(event)
        self.drag = None

    def undo(self):
        if self.photo and self.photo.history:
            self.photo.points, restored = self.photo.history.pop()
            if len(self.photo.points) > 2 and restored != self.photo.pair:
                self.photo.pair = self.pair = self.next_pair = restored
                self.sync_controls()
            self.dirty = True
            self.overlay()

    def reset(self):
        if self.photo and self.photo.points:
            self.photo.history.append((self.photo.points, self.photo.pair))
            self.photo.points = []
            self.dirty = True
            self.overlay()

    def export(self):
        if not any(len(p.points) >= 2 for p in self.photos):
            messagebox.showinfo("Export", "Set a width before exporting.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", initialfile="measurements.csv",
                                            filetypes=[("CSV", "*.csv")])
        if path:
            try:
                export_csv(path, self.photos)
                self.dirty = False
            except OSError as exc:
                messagebox.showerror("Export failed", str(exc))

    def close(self):
        if not self.dirty or messagebox.askyesno("Close Pixel Caliper",
                "Some changes have not been exported. Close anyway?"):
            self.root.destroy()


# Importing this module in a test does not open a window.
if __name__ == "__main__":
    window = tk.Tk()
    Caliper(window)
    window.mainloop()
