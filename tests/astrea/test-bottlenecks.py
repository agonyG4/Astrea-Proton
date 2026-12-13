import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec=importlib.util.spec_from_file_location("bottlenecks",Path(__file__).resolve().parents[2]/"scripts/astrea-bottlenecks.py")
b=importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)

def sample(t,gpu=50,core=95,used=99,stall=0,swap=0):
    return dict(type="sample",elapsed_s=t,dt_s=1,gpu=dict(gpu_busy_pct=gpu,vram_used_bytes=used,vram_total_bytes=100),
                cpu_busy_pct=dict(cpu=30,cpu0=core),memory=dict(MemAvailable_bytes=5,MemTotal_bytes=100),
                pressure=dict(memory_some_us=stall),vmstat=dict(pswpin=swap))

class Test(unittest.TestCase):
    def test_cpu_gpu(self):
        w=b.host_windows({"page_bytes":4096},[sample(1),sample(2,gpu=99)])
        self.assertIn("possible_cpu_limit",w[0]["flags"])
        self.assertNotIn("possible_cpu_limit",w[1]["flags"])
        self.assertIn("gpu_saturation",w[1]["flags"])
        self.assertIn("high_global_vram",w[0]["flags"])
    def test_missing_reset(self):
        w=b.host_windows({},[sample(1,stall=100),dict(type="sample",elapsed_s=2,dt_s=1,pressure={"memory_some_us":0})])
        self.assertIsNone(w[1]["memory_stall_fraction"])
        self.assertIsNone(w[1]["global_vram_fraction"])
        self.assertEqual(w[1]["flags"],[])
    def test_pressure(self):
        w=b.host_windows({"page_bytes":4096},[sample(1),sample(2,stall=100000,swap=1024)])
        self.assertIn("memory_stalls",w[1]["flags"])
        self.assertEqual(w[1]["swap_in_mib_s"],4)
    def test_alignment(self):
        frames=[(0,10),(500000000,10),(1000000000,100),(1500000000,10),(2000000000,10)]
        w=b.host_windows({},[sample(1),sample(2),sample(3)],frames,0)
        self.assertEqual(w[0]["frame_window"]["slow_frames"],1)
        self.assertEqual(w[1]["frame_window"]["slow_frames"],0)
        self.assertIsNone(w[2]["frame_window"])
        self.assertEqual(b.evidence(w)["slow_frame_windows"],1)
    def test_internal(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"x.log"
            rows=[dict(device=1,steady_us=100,presents=100),dict(device=1,steady_us=200,presents=2),
                  dict(device=1,steady_us=300,presents=5)]
            p.write_text("".join("info: ASTREA_DXVK_V1 "+json.dumps(r)+"\n" for r in rows)
                +"info: ASTREA_DXVK_MEMORY_V1 "+json.dumps(dict(device=1,steady_us=100,heap=0,flags=1,budget_valid=True,budget_bytes=100,driver_usage_bytes=110))+"\n"
                +"info: ASTREA_DXVK_V1 invalid\n")
            r=b.read_internal(p)
            self.assertEqual(r["malformed_records"],1)
            self.assertEqual(r["streams"][0]["peak_usage_budget_ratio"],1.1)
            self.assertEqual(r["streams"][1]["counter_deltas"]["presents"]["sum"],3)
            self.assertEqual(r["streams"][1]["counter_deltas"]["presents"]["unknown_or_reset_intervals"],1)
    def test_bad_clock(self):
        with self.assertRaises(ValueError):
            b.host_windows({},[sample(1)],[(0,10),(1000000000,10)],None)
    def test_host_integrity(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"host.jsonl"
            records=[{"type":"metadata","schema":1},sample(1),
                     {"type":"summary","samples":1,"elapsed_s":1.1,"skipped_intervals":0,"interrupted":False}]
            def write(rows):
                p.write_text("".join(json.dumps(row)+"\n" for row in rows))
            write(records)
            meta, rows=b.read_host(p)
            self.assertEqual(len(rows),1)
            self.assertFalse(meta["capture_summary"]["interrupted"])
            write(records[:-1])
            with self.assertRaises(ValueError):b.read_host(p)
            write(records[:-1]+[dict(records[-1],samples=2)])
            with self.assertRaises(ValueError):b.read_host(p)
            write(records[:1]+[dict(sample(1),gpu=[])]+records[-1:])
            with self.assertRaises(ValueError):b.read_host(p)
    def test_unknown_signals(self):
        w=b.host_windows({},[{"elapsed_s":1,"dt_s":1,"gpu":{"gpu_busy_pct":150}}])
        self.assertEqual(w[0]["flags"],[])
        signals=b.evidence(w)["signals"]
        self.assertEqual(signals["gpu_saturation"]["unknown_windows"],1)
        self.assertIsNone(signals["gpu_saturation"]["observed_seconds"])
    def test_unknown_counters(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"dx.log"
            p.write_text('ASTREA_DXVK_V1 {"device":1,"steady_us":1}\n')
            r=b.read_internal(p)
            self.assertIsNone(r["streams"][0]["counter_deltas"]["presents"]["sum"])
if __name__=="__main__":unittest.main()
