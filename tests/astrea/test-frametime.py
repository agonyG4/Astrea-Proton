import importlib.util
import math
from pathlib import Path
import tempfile
import unittest

spec=importlib.util.spec_from_file_location("frametime",Path(__file__).resolve().parents[2]/"scripts/astrea-frametime.py")
ft=importlib.util.module_from_spec(spec)
spec.loader.exec_module(ft)

def capture(values):
    elapsed=0
    result=[]
    for ms in values:
        elapsed+=round(ms*1e6)
        result.append((elapsed,ms))
    return result

class Frametime(unittest.TestCase):
    def test_constant(self):
        r=ft.analyze(capture([10.0]*1000))
        self.assertEqual(r["avg_fps"],100)
        self.assertEqual(r["p99_9_ms"],10)
        self.assertEqual(r["low_1pct_fps"],100)
        self.assertEqual(r["frames_over_50ms"],0)
    def test_tail(self):
        r=ft.analyze(capture([10.0]*990+[100.0]*10))
        self.assertAlmostEqual(r["avg_fps"],1000/10.9)
        self.assertEqual(r["low_1pct_fps"],10)
        self.assertEqual(r["low_0_1pct_fps"],10)
        self.assertEqual(r["frames_over_50ms"],10)
        self.assertEqual(r["frames_over_100ms"],0)
        self.assertAlmostEqual(r["p99_ms"],10.9)
        self.assertEqual(r["p99_9_ms"],100)
    def test_interval(self):
        with self.assertRaises(ValueError):
            ft.analyze([(i*100000000,10.) for i in range(1000)])
    def test_reader(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.csv"
            header="v1\n0.8.4\nos,cpu,gpu\nlinux,cpu,gpu\nfps,frametime,elapsed\n"
            p.write_text(header+"100,10,10000000\n100,10,20000000\n")
            self.assertEqual(ft.read_log(p),[(10000000,10),(20000000,10)])
            for bad in ("100,nan,30000000\n","100,10,20000000\n","100,10\n","100,0,30000000\n"):
                p.write_text(header+"100,10,10000000\n100,10,20000000\n"+bad)
                with self.assertRaises(ValueError):ft.read_log(p)
    def test_comparison(self):
        a=ft.analyze(capture([10.]*1000))
        b=ft.analyze(capture([8.]*1000))
        c=ft.compare([a]*3,[b]*3)
        self.assertAlmostEqual(c["avg_fps"]["delta_pct"],25)
        self.assertAlmostEqual(c["p99_ms"]["delta_pct"],-20)
        self.assertFalse(c["p99_ms"]["ranges_overlap"])
    def test_trim(self):
        r=ft.analyze(capture([10.]*2000),2,3)
        self.assertEqual(r["frames"],1500)
    def test_short(self):
        with self.assertRaises(ValueError):ft.analyze(capture([10.]*100))
if __name__=="__main__":
    unittest.main()
