"""Run 'python -m unittest -v' here. No display or sample files needed."""
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from pixel_caliper import (Caliper, Photo, Path, Image, read_image, csv,
                           export_csv, measurements, formatted, guide, along)


class Checks(unittest.TestCase):
    def test_angles(self):
        # Each width is 500 px, including the 300 by 400 diagonal.
        for end in [(800, 300), (300, 800), (600, 700)]:
            photo = Photo(Path("sample.png"))
            size = (1000, 1000)
            photo.place((300, 300), size)
            photo.place(end, size)
            for i, offset in enumerate([-50, 50, -60, 90], 2):
                start, normal, _, _ = guide(photo.points, i, size)
                self.assertEqual(start, tuple(300 + (v-300)*(.2 if i<4 else .8) for v in end))
                x, y = along(start, normal, offset)
                # Add different sideways errors. Snapping should remove them.
                photo.place((x + i*normal[1], y - i*normal[0]), size)
            self.assertEqual(formatted(photo.points), ["500.00", "100.00", "150.00", "1.5000"])

    def test_clicks_zoom_drag_undo(self):
        app = Caliper.__new__(Caliper)
        app.photo = Photo(Path("test.png"))
        app.image = SimpleNamespace(size=(1000, 800))
        app.pair = app.next_pair = (20, 80)
        app.left, app.top, app.scale = 20, 10, 0.5
        app.draw, app.overlay = Mock(), Mock()
        for x, y in [(100,300),(600,300),(202,250),(197,350),(498,200),(503,350)]:
            a, b = app.screen((x,y))
            event = SimpleNamespace(x=a, y=b)
            app.press(event)
            app.release(event)
        self.assertEqual(measurements(app.photo.points), (500, 100, 150, 1.5))
        app.zoom(2, event)
        self.assertEqual(app.original(*app.screen((20, 30))), (20, 30))
        x, y = app.screen((500,350))
        app.press(SimpleNamespace(x=x, y=y))
        app.release(SimpleNamespace(x=x, y=y-50))
        self.assertEqual(measurements(app.photo.points)[3], 1)
        app.undo()
        self.assertEqual(measurements(app.photo.points)[3], 1.5)
        app.reset()
        self.assertEqual(app.photo.points, [])
        app.undo()
        self.assertEqual(len(app.photo.points), 6)

    def test_files(self):
        with tempfile.TemporaryDirectory() as folder:
            for ext in (["png","jpg","tiff","bmp","gif","webp"] if Image else []):
                path = Path(folder) / ("sample." + ext)
                Image.new("RGB",(125, 75)).save(path)
                self.assertEqual(read_image(path).size, (125, 75))
            a = Photo(Path("a,1.jpg"), [(0,50),(100,50),(20,2),(20,2),(80,1),(80,60)])
            b = Photo(Path("b.jpg"), [(0,0),(50,0)])
            out = Path(folder) / "data.csv"
            export_csv(out, [a,b])
            with out.open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.reader(stream))
            self.assertEqual(rows[1], ["a,1.jpg","20","80","100.00","0.00","59.00",""])
            self.assertEqual(rows[2], ["b.jpg","20","80","50.00","","",""])

if __name__ == "__main__":
    unittest.main()
