#!/usr/bin/env python3
"""Unit tests for the read-only atlas/UV and rig animation audit utilities."""
import base64
import io
import json
import sys
import unittest
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from audit_atlas_uv import audit as audit_atlas  # noqa: E402
from audit_rig_animation import audit as audit_animation  # noqa: E402
from test_support import Scratch  # noqa: E402


class CreatureToolTests(unittest.TestCase):
    def setUp(self):
        self.scratch = Scratch()
        buf = io.BytesIO()
        Image.new("RGBA", (16, 16), (70, 90, 100, 255)).save(buf, format="PNG")
        self.encoded = base64.b64encode(buf.getvalue()).decode("ascii")

    def tearDown(self):
        self.scratch.cleanup()

    def _model(self, faces, extra_texture=None):
        tex = {"id": "0", "width": 16, "height": 16, "uv_width": 16, "uv_height": 16,
               "source": "data:image/png;base64," + self.encoded}
        data = {"meta": {"format_version": "5.0"}, "resolution": {"width": 16, "height": 16},
                "elements": [{"name": "a", "type": "cube", "faces": faces}],
                "groups": [], "textures": [tex]}
        if extra_texture:
            tex.update(extra_texture)
        p = self.scratch.path / "fixture.bbmodel"
        p.write_text(json.dumps(data), encoding="utf-8")
        return p

    def test_atlas_unique_uv_coverage_and_embedded_dimensions(self):
        p = self._model({"north": {"uv": [0, 0, 4, 4], "texture": 0},
                         "south": {"uv": [4, 0, 8, 4], "texture": 0}})
        r = audit_atlas(p)
        self.assertTrue(r["ok"], r["errors"])
        self.assertEqual(r["counts"]["unique_uv_rectangles"], 2)
        self.assertEqual(r["atlas"]["union_uv_pixels"], 32)
        self.assertEqual(r["atlas"]["overlap_pixels"], 0)

    def test_atlas_shared_uv_is_detectable(self):
        p = self._model({"north": {"uv": [0, 0, 4, 4], "texture": 0},
                         "south": {"uv": [0, 0, 4, 4], "texture": 0}})
        r = audit_atlas(p)
        self.assertFalse(r["ok"])
        self.assertIn("more than one face", " ".join(r["errors"]))
        self.assertEqual(r["counts"]["shared_rectangle_groups"], 1)
        self.assertEqual(r["atlas"]["overlap_pixels"], 16)

    def test_atlas_out_of_bounds_and_invalid_uv(self):
        p = self._model({"north": {"uv": [12, 12, 20, 20], "texture": 0},
                         "south": {"uv": [2, 2, 2, 4], "texture": 0}})
        r = audit_atlas(p)
        self.assertFalse(r["ok"])
        self.assertEqual(r["counts"]["out_of_bounds_faces"], 1)
        self.assertEqual(r["counts"]["zero_area_faces"], 1)

    def test_atlas_detects_resolution_mismatch_and_embedded_diff(self):
        p = self._model({"north": {"uv": [0, 0, 4, 4], "texture": 0}})
        r = audit_atlas(p)
        self.assertTrue(r["ok"], r["errors"])
        d = json.loads(p.read_text(encoding="utf-8"))
        d["resolution"] = {"width": 32, "height": 16}
        p.write_text(json.dumps(d), encoding="utf-8")
        self.assertTrue(any("project.resolution" in w for w in audit_atlas(p)["warnings"]))
        buf = io.BytesIO()
        Image.new("RGB", (16, 16), (250, 0, 0)).save(buf, format="PNG")
        other = self.scratch.path / "other.png"
        other.write_bytes(buf.getvalue())
        r = audit_atlas(p, str(other))
        self.assertTrue(any("differs visually" in w for w in r["warnings"]))

    def _anim(self, last=0.0, span=1.0, interpolation="linear"):
        def rot(x, t):
            return {"channel": "rotation", "time": t, "interpolation": interpolation,
                    "data_points": [{"x": str(x), "y": "0", "z": "0"}]}

        def pos(t):
            return {"channel": "position", "time": t, "interpolation": interpolation,
                    "data_points": [{"x": "0", "y": "0.25", "z": "0"}]}

        data = {
            "groups": [{"name": "root", "uuid": "u-root"}, {"name": "limb", "uuid": "u-limb"}],
            "animations": [{
                "name": "animation.test.walk", "length": 1, "loop": "loop", "snapping": 20,
                "animators": {
                    "u-root": {"name": "root", "type": "bone", "keyframes": [pos(0), pos(span)]},
                    "u-limb": {"name": "limb", "type": "bone", "keyframes": [rot(0, 0), rot(12, 0.5), rot(last, span)]},
                },
            }],
        }
        p = self.scratch.path / "rig.bbmodel"
        p.write_text(json.dumps(data), encoding="utf-8")
        return p

    def test_animation_valid_closed_loop_with_uuid_animators(self):
        r = audit_animation(self._anim(), fps=20, samples=21)
        self.assertTrue(r["ok"], r["errors"])
        self.assertEqual(r["counts"]["animators"], 2)
        self.assertEqual(r["counts"]["channels"], 2)
        self.assertEqual(r["counts"]["keyframes"], 5)
        self.assertEqual(r["clip"]["samples"], 21)
        self.assertEqual(r["warnings"], [])

    def test_animation_open_loop_and_nonfinite_reported(self):
        r = audit_animation(self._anim(last=3.0), fps=20, samples=21)
        self.assertFalse(r["ok"])
        self.assertTrue(any("loop endpoints differ" in e for e in r["errors"]))
        p = self._anim(span=0.5)
        self.assertTrue(any("does not span" in e for e in audit_animation(p)["errors"]))

    def test_animation_nonlinear_warning_and_bad_channel(self):
        p = self._anim(interpolation="bezier")
        r = audit_animation(p)
        self.assertTrue(r["ok"], r["errors"])
        self.assertTrue(any("non-linear" in w for w in r["warnings"]))
        data = json.loads(p.read_text(encoding="utf-8"))
        data["animations"][0]["animators"]["u-limb"]["keyframes"][0]["data_points"][0]["x"] = "NaN"
        p.write_text(json.dumps(data), encoding="utf-8")
        self.assertFalse(audit_animation(p)["ok"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
