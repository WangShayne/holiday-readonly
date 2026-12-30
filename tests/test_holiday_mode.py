import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from holiday_mode import (apache_snippet, generate, in_window, load_config,
                          maintenance_page, nginx_snippet, parse_time,
                          robots_txt, validate_config)

CFG = {"site_name": "Shop <b>", "mode": "readonly",
       "start": "2027-01-01T00:00:00+08:00", "end": "2027-01-04T00:00:00+08:00",
       "allowed_paths": ["/healthz"], "contact": "", "message": "Break."}

class TestConfig(unittest.TestCase):
    def test_valid(self): self.assertEqual(validate_config(CFG), [])
    def test_bad_mode(self):
        self.assertTrue(validate_config({**CFG, "mode": "off"}))
    def test_end_before_start(self):
        self.assertTrue(validate_config({**CFG, "end": CFG["start"]}))
    def test_bad_path(self):
        self.assertTrue(validate_config({**CFG, "allowed_paths": ["healthz"]}))
    def test_load_defaults(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.json"; p.write_text(json.dumps(
                {k: CFG[k] for k in ("site_name", "mode", "start", "end")}))
            self.assertEqual(load_config(p)["allowed_paths"], ["/healthz"])

class TestWindow(unittest.TestCase):
    def test_inside_outside(self):
        self.assertTrue(in_window(CFG, parse_time("2027-01-02T12:00:00+08:00")))
        self.assertFalse(in_window(CFG, parse_time("2027-01-04T00:00:00+08:00")))
        self.assertFalse(in_window(CFG, parse_time("2026-12-31T23:59:00+08:00")))

class TestGenerate(unittest.TestCase):
    def test_readonly_nginx_blocks_writes_only(self):
        s = nginx_snippet(CFG)
        self.assertIn("GET|HEAD|OPTIONS", s); self.assertIn("Retry-After", s)
    def test_closed_nginx(self):
        s = nginx_snippet({**CFG, "mode": "closed"})
        self.assertIn("location / {", s)
    def test_apache(self): self.assertIn("R=503", apache_snippet(CFG))
    def test_page_escapes_html(self):
        page = maintenance_page(CFG)
        self.assertIn("Shop &lt;b&gt;", page); self.assertNotIn("<b>", page)
    def test_robots_no_blanket_disallow(self):
        self.assertNotIn("Disallow: /", robots_txt(CFG))
    def test_generate_files(self):
        with tempfile.TemporaryDirectory() as d:
            names = generate(CFG, d)
            self.assertEqual(len(names), 5)
            self.assertTrue((Path(d) / "ROLLBACK.md").exists())

if __name__ == "__main__":
    unittest.main()
