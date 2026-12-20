"""Reproducible geometry checks. Run python -m unittest -v."""
from pixel_caliper import Caliper, Photo, guide, measurements, formatted, export_csv
from pathlib import Path
from unittest.mock import Mock, patch
from types import SimpleNamespace
import csv
import math
import random
import tempfile
import unittest


class GuideTests(unittest.TestCase):
    def test_randomized(self):
        rng = random.Random(503)
        for _ in range(2000):
            pair = tuple(sorted(rng.sample(range(101), 2)))
            angle = rng.uniform(-math.pi, math.pi)
            u, v = math.cos(angle), math.sin(angle)
            width = rng.uniform(5, 300)
            p = Photo(Path("test"), pair=pair)
            size = (1200, 1200)
            p.place((600,600), size)
            p.place((600+width*u,600+width*v), size)
            lengths = [rng.uniform(1,200), rng.uniform(1,200)]
            for pct, length in zip(pair, lengths):
                for d in (-length/2, length/2):
                    # Offset the simulated click sideways. Projection must
                    # preserve its distance along the perpendicular.
                    along = width*pct/100 + rng.uniform(-8,8)
                    p.place((600+along*u-d*v, 600+along*v+d*u), size)
                    x, y = p.points[-1]
                    self.assertAlmostEqual((x-600)*u+(y-600)*v, width*pct/100, places=8)
            for result, expected in zip(measurements(p.points),
                                        (width,*lengths,lengths[1]/lengths[0])):
                self.assertTrue(math.isclose(result,expected,rel_tol=1e-10,abs_tol=1e-10))

    def test_session(self):
        app = Caliper.__new__(Caliper)
        app.photos = [Photo(Path(name)) for name in ("a","b","c")]
        app.next_pair = app.pair = (20,80)
        app.photo = None
        app.dirty = False
        app.fit, app.sync_controls, app.overlay, app.choose = Mock(), Mock(), Mock(), Mock()
        with patch("pixel_caliper.read_image", return_value=SimpleNamespace(size=(500,500))):
            app.select(0)
            app.change(0, 12)
            app.change(1, 91)
            for click in [(0,200),(500,200),(60,120),(60,220),(455,100),(455,250)]:
                app.photo.place(click, (500,500))
            self.assertEqual(formatted(app.photo.points)[3], "1.5000")
            app.change(1, 92)
            self.assertEqual(len(app.photo.points),4)
            self.assertIsNone(measurements(app.photo.points)[3])
            app.undo()
            self.assertEqual(app.pair,(12,91))
            self.assertEqual(len(app.photo.points),6)
            app.select(1)
            self.assertEqual(app.pair,(12,91))
            app.change(0,30)
            app.select(0)
            self.assertEqual(app.pair,(12,91))
            app.select(2)
            self.assertEqual(app.pair,(30,91))
            app.select(0)
            app.change(0, 15)
            self.assertEqual(len(app.photo.points),2)
            with tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp)/"test.csv"
                export_csv(out,app.photos)
                with out.open(encoding="utf-8-sig") as stream:
                    self.assertEqual(list(csv.reader(stream))[1],["a","15","91","500.00","","",""])

    def test_limits(self):
        p = Photo(Path("test"))
        for pair in [(10,10), (52,51), (-1,12), (90,101)]:
            with self.assertRaises(ValueError):
                p.change_guides(pair)
        for click in [(0,0),(0,0),(math.nan,30),(-1,0)]:
            p.place(click,(100,100))
        self.assertEqual(len(p.points),1)
        self.assertEqual(measurements([(0,0),(1,1),(2,2),(2,2),(3,3),(4,4)])[3],None)
        self.assertEqual(guide([(0,0),(100,0)],2,(100,100),(0,100))[2:],(0,100))
