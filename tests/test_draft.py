"""Checks for tools/draft.py（図形で描いて、点の絵に落とす下描きの道具）."""
from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

import draft  # noqa: E402
from draft import Draft  # noqa: E402
from gridfile import GridError, load_palette, parse  # noqa: E402
from render import to_image  # noqa: E402

SKIN, HAIR = "skin_fair_base", "hair_smoke_base"


def cells(d: Draft) -> list[str]:
    """1 文字 1 画素で読む: . 透明、o 輪郭、a SKIN、b HAIR。"""
    names = {None: ".", "contour": "o", SKIN: "a", HAIR: "b"}
    return ["".join(names[c] for c in row) for row in d.cells]


class LayerTest(unittest.TestCase):
    def test_a_shape_is_reduced_and_outlined(self):
        d = Draft(6, 5)
        with d.layer() as l:
            l.polygon([(2, 2), (4, 2), (4, 3), (2, 3)], SKIN)
        self.assertEqual(cells(d), ["......", "..oo..", ".oaao.", "..oo..", "......"])

    def test_outline_can_be_left_out_or_coloured(self):
        for outline, around in ((None, "."), (HAIR, "b")):
            with self.subTest(outline):
                d = Draft(3, 3)
                with d.layer(outline=outline) as l:
                    l.polygon([(1, 1), (1.99, 1), (1.99, 1.99), (1, 1.99)], SKIN)
                self.assertEqual(cells(d), [f".{around}.", f"{around}a{around}", f".{around}."])

    def test_a_cell_is_painted_only_when_at_least_half_covered(self):
        d = Draft(2, 1)
        with d.layer(outline=None) as l:
            l.polygon([(0, 0), (0.3, 0), (0.3, 1), (0, 1)], SKIN)
            l.polygon([(1, 0), (1.6, 0), (1.6, 1), (1, 1)], SKIN)
        self.assertEqual(cells(d), [".a"])

    def test_the_colour_with_the_most_of_the_cell_wins(self):
        d = Draft(1, 1)
        with d.layer(outline=None) as l:
            l.polygon([(0, 0), (1, 0), (1, 1), (0, 1)], SKIN)
            l.polygon([(0, 0), (0.7, 0), (0.7, 1), (0, 1)], HAIR)
        self.assertEqual(cells(d), ["b"])

    def test_later_layers_go_in_front_with_their_own_outline(self):
        d = Draft(5, 3)
        with d.layer(outline=None) as l:
            l.polygon([(0, 0), (5, 0), (5, 3), (0, 3)], SKIN)
        with d.layer() as l:
            l.polygon([(2, 1), (2.99, 1), (2.99, 1.99), (2, 1.99)], HAIR)
        self.assertEqual(cells(d), ["aaoaa", "aobo" + "a", "aaoaa"])

    def test_every_shape_can_be_mirrored(self):
        for shape in ("ellipse", "polygon", "line"):
            with self.subTest(shape):
                d = Draft(12, 6)
                with d.layer() as l:
                    if shape == "ellipse":
                        l.ellipse(9, 3, 1.5, 1.5, SKIN, mirror=True)
                    elif shape == "polygon":
                        l.polygon([(8, 1), (11, 2), (8, 5)], SKIN, mirror=True)
                    else:
                        l.line((8, 1), (10, 4), 1.2, SKIN, mirror=True)
                rows = cells(d)
                self.assertIn("a", "".join(rows))
                self.assertEqual(rows, [row[::-1] for row in rows])

    def test_an_error_inside_a_layer_is_not_hidden(self):
        with self.assertRaises(ZeroDivisionError):
            with Draft(2, 2).layer():
                1 / 0


class DotTest(unittest.TestCase):
    def test_dots_are_single_pixels_and_mirror_about_the_centre(self):
        d = Draft(4, 1)
        d.dot(3, 0, SKIN, mirror=True)
        self.assertEqual(cells(d), ["a..a"])

    def test_a_dot_outside_the_picture_is_an_error(self):
        for x, y in ((-1, 0), (4, 0), (0, 1)):  # Python の負の添字で反対側に描かない
            with self.subTest((x, y)):
                with self.assertRaises(GridError):
                    Draft(4, 1).dot(x, y, SKIN)

    def test_shift_drops_what_leaves_the_picture(self):
        d = Draft(3, 2)
        d.dot(0, 0, SKIN)
        d.dot(2, 1, HAIR)
        d.shift(1, 0)
        self.assertEqual(cells(d), [".a.", "..."])


class MainTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.out = self.dir / "out"

    def run_main(self, body: str, *args: str, script: str = "sample.py") -> tuple[int, str]:
        script = self.dir / script
        script.write_text("from draft import Draft\n" + body, encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = draft.main([str(script), "--out", str(self.out), *args])
        return code, out.getvalue()

    def one(self, colour: str, extra: str = "") -> str:
        return (f"TYPE = 'unit'\n{extra}\ndef drafts():\n    d = Draft(6, 5)\n    with d.layer() as l:\n"
                f"        l.ellipse(3, 2.5, 1.6, 1.4, {colour!r})\n    return {{'ball': d}}\n")

    def test_writes_a_grid_that_draws_the_same_picture(self):
        code, out = self.run_main(self.one(SKIN))
        self.assertEqual(code, 0, out)
        grid = parse(self.out / "ball.txt")
        self.assertEqual((grid.type, grid.width, grid.height), ("unit", 6, 5))
        self.assertEqual(grid.charmap["o"], "contour")
        with Image.open(self.out / "ball.png") as image:
            self.assertEqual(image.tobytes(), to_image(grid, load_palette()).tobytes())
        self.assertTrue((self.out / "ball_x8.png").is_file())

    def test_a_literal_colour_gives_only_the_picture_and_removes_an_old_grid(self):
        self.assertEqual(self.run_main(self.one(SKIN))[0], 0)
        code, out = self.run_main(self.one("#ff0000"))
        self.assertEqual(code, 0, out)
        self.assertTrue((self.out / "ball.png").is_file())
        self.assertFalse((self.out / "ball.txt").exists())
        self.assertIn("#ff0000", out)

    def test_a_colour_the_type_may_not_use_stops(self):
        for colour in ("no_such_use", "terrain_grass_base", "chest_wood_hi"):
            with self.subTest(colour):
                code, out = self.run_main(self.one(colour))
                self.assertEqual(code, 1)
                self.assertIn(colour, out)
                self.assertFalse((self.out / "ball.txt").exists())

    def test_an_unknown_type_stops(self):
        code, out = self.run_main(self.one(SKIN).replace("'unit'", "'nowhere'"))
        self.assertEqual(code, 1)
        self.assertIn("nowhere", out)

    def test_letters_are_shared_by_every_picture_and_can_be_chosen(self):
        body = ("TYPE = 'unit'\nCHARS = {'hair_smoke_base': 'H'}\ndef drafts():\n    out = {}\n"
                "    for name, colours in (('a', ['hair_smoke_base', 'skin_fair_base']), ('b', ['skin_fair_base'])):\n"
                "        d = Draft(2, 1)\n        for x, c in enumerate(colours):\n            d.dot(x, 0, c)\n"
                "        out[name] = d\n    return out\n")
        code, out = self.run_main(body)
        self.assertEqual(code, 0, out)
        a, b = parse(self.out / "a.txt"), parse(self.out / "b.txt")
        self.assertEqual(a.rows[0][0], "H")
        self.assertEqual(a.rows[0][1], b.rows[0][0])
        self.assertEqual(set(b.charmap.values()), {SKIN})  # 使わない色は書かない

    def test_a_picture_that_changes_between_runs_stops(self):
        body = ("import random\nTYPE = 'unit'\ndef drafts():\n    d = Draft(64, 1)\n"
                "    for x in range(64):\n        d.dot(x, 0, random.choice(['contour', 'skin_fair_base']))\n"
                "    return {'noise': d}\n")
        code, out = self.run_main(body)
        self.assertEqual(code, 1)
        self.assertIn("noise", out)
        code, out = self.run_main(body.replace("def drafts", "random.seed(1)\ndef drafts"))
        self.assertEqual(code, 0, out)

    def test_a_picture_that_appears_only_in_the_second_run_stops(self):
        body = ("from pathlib import Path\nTYPE = 'unit'\ndef drafts():\n"
                "    seen = Path(__file__).with_suffix('.seen')\n    names = ['base', 'extra'] if seen.exists() else ['base']\n"
                "    seen.touch()\n    return {n: Draft(1, 1) for n in names}\n")
        code, out = self.run_main(body)
        self.assertEqual(code, 1)
        self.assertIn("extra", out)

    def test_an_empty_picture_still_gives_a_readable_grid(self):
        code, out = self.run_main("TYPE = 'unit'\ndef drafts():\n    return {'empty': Draft(2, 1)}\n")
        self.assertEqual(code, 0, out)
        self.assertEqual(parse(self.out / "empty.txt").rows, [".."])

    def test_a_script_name_with_a_colon_still_gives_a_readable_grid(self):
        code, out = self.run_main(self.one(SKIN), script="sketch-v1:front.py")
        self.assertEqual(code, 0, out)
        self.assertEqual(parse(self.out / "ball.txt").type, "unit")

    def test_a_name_that_leaves_the_output_folder_stops_before_writing(self):
        kept = self.dir / "kept.txt"
        kept.write_text("手で直した升目", encoding="utf-8")
        for colour in (SKIN, "#112233"):  # 升目を書く道と、消す道
            for name in ("../kept", str(self.dir / "kept")):
                code, out = self.run_main(self.one(colour).replace("'ball'", repr(name)))
                self.assertEqual(code, 1, out)
                self.assertEqual(kept.read_text(encoding="utf-8"), "手で直した升目")
        self.assertEqual(list(self.out.glob("*")), [])

    def test_a_link_that_leaves_the_output_folder_stops(self):
        kept = self.dir / "kept.txt"
        kept.write_text("手で直した升目", encoding="utf-8")
        self.out.mkdir()
        (self.out / "ball.txt").symlink_to(kept)
        self.assertEqual(self.run_main(self.one(SKIN))[0], 1)
        self.assertEqual(kept.read_text(encoding="utf-8"), "手で直した升目")

    def test_pictures_that_would_share_a_file_stop_before_writing(self):
        body = "TYPE = 'unit'\ndef drafts():\n    return {'a': Draft(1, 1), 'a_x8': Draft(1, 1)}\n"
        code, out = self.run_main(body)
        self.assertEqual(code, 1)
        self.assertIn("a_x8.png", out)
        self.assertEqual(list(self.out.glob("*")), [])
        self.assertEqual(self.run_main(body, "--scale", "4")[0], 0)

    def test_never_writes_under_assets(self):
        code, out = self.run_main(self.one(SKIN), "--out", str(REPO_ROOT / "assets" / "unit" / "draft"))
        self.assertEqual(code, 1)
        self.assertIn("assets", out)
        self.assertFalse((REPO_ROOT / "assets" / "unit" / "draft").exists())

    def test_a_script_without_drafts_stops(self):
        self.assertEqual(self.run_main("TYPE = 'unit'\n")[0], 1)


if __name__ == "__main__":
    unittest.main()
