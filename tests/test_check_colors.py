"""Checks for the colour separation report.

    .venv/bin/python -m unittest discover -s tests
"""
from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

from check_colors import (  # noqa: E402
    adjacent_pairs,
    cell_name_grid,
    delta_e,
    has_lightness_edge,
    inspect,
    load_touch_ok,
    main,
    outline_swatches,
    rgb_to_lab,
    swatch_view,
)
import palette as palette_mod  # noqa: E402
from gridfile import GridError, parse  # noqa: E402


def live_swatches():
    """現役のパレットを色見本の段で（check_colors.py の main と同じ）。inspect の引数の順。"""
    return swatch_view(palette_mod.load())


def live_outline() -> frozenset[str]:
    return outline_swatches(palette_mod.load())


INK = frozenset({"outline"})  # 自前のパレットのテストで輪郭とみなす色見本


def write(text: str) -> Path:
    handle = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
    handle.write(text)
    handle.close()
    return Path(handle.name)


def grid_of(rows: list[str], mapping: str, size: str | None = None) -> object:
    header = f"# type: test\n# size: {size or f'{len(rows[0])}x{len(rows)}'}\n# map: {mapping}\n"
    return parse(write(header + "\n".join(rows) + "\n"))


class LabTest(unittest.TestCase):
    def test_black_and_white_anchor_the_scale(self):
        self.assertAlmostEqual(rgb_to_lab((0, 0, 0))[0], 0.0, places=4)
        self.assertAlmostEqual(rgb_to_lab((255, 255, 255))[0], 100.0, places=3)

    def test_mid_grey_is_perceptually_below_the_midpoint(self):
        # sRGB 128 sits near L* 53, not 50 - the curve is why we use Lab at all.
        self.assertAlmostEqual(rgb_to_lab((128, 128, 128))[0], 53.6, places=1)

    def test_identical_colours_have_zero_distance(self):
        self.assertEqual(delta_e(rgb_to_lab((10, 20, 30)), rgb_to_lab((10, 20, 30))), 0.0)


class LightnessEdgeTest(unittest.TestCase):
    def test_absolute_step_is_enough(self):
        # L* 20 vs L* 50: a 0.30 step, over the 0.22 threshold.
        self.assertTrue(has_lightness_edge((20.0, 0.0, 0.0), (50.0, 0.0, 0.0)))

    def test_ratio_is_enough_where_the_absolute_step_is_small(self):
        # L* 5 vs L* 12: only a 0.07 step, but a 2.4x ratio, which reads in shadow.
        self.assertTrue(has_lightness_edge((5.0, 0.0, 0.0), (12.0, 0.0, 0.0)))

    def test_neither_axis_clears(self):
        self.assertFalse(has_lightness_edge((50.0, 0.0, 0.0), (55.0, 0.0, 0.0)))


class AdjacencyTest(unittest.TestCase):
    MAPPING = "a=outline b=skin_base c=skin_hi"

    def test_only_differing_neighbours_form_a_pair(self):
        grid = grid_of(["ab", "ab"], self.MAPPING)
        pairs = adjacent_pairs(cell_name_grid(grid))
        self.assertEqual(set(pairs), {("outline", "skin_base")})

    def test_same_colour_touching_itself_is_not_a_pair(self):
        """This is exactly why the check cannot see a course that vanished into
        the wall shadow: the two regions were the same colour."""
        grid = grid_of(["aa", "aa"], self.MAPPING)
        self.assertEqual(adjacent_pairs(cell_name_grid(grid)), {})

    def test_pair_counts_every_touching_edge(self):
        grid = grid_of(["ab", "ab"], self.MAPPING)
        count, first = adjacent_pairs(cell_name_grid(grid))[("outline", "skin_base")]
        self.assertEqual(count, 2)
        self.assertEqual(first, (0, 0))

    def test_background_cells_are_skipped(self):
        grid = grid_of(["a.", ".b"], self.MAPPING)
        self.assertEqual(adjacent_pairs(cell_name_grid(grid)), {})


class InspectTest(unittest.TestCase):
    def test_duplicate_palette_entries_touching_is_a_hard_failure(self):
        palette = {"outline": (10, 10, 10), "left": (200, 100, 50), "right": (200, 100, 50)}
        grid = grid_of(["lr", "lr"], "l=left r=right")
        hard, warn = inspect(grid, palette, outline=INK)
        self.assertEqual(len(hard), 1)
        self.assertIn("left / right", hard[0])
        self.assertIn("dE 0.0", hard[0])
        self.assertEqual(warn, [])

    def test_a_shading_ramp_step_is_not_reported(self):
        swatches, swatch_of = live_swatches()
        grid = grid_of(["ab", "ab"], "a=skin_fair_base b=skin_fair_shadow")
        self.assertEqual(inspect(grid, swatches, swatch_of, outline=live_outline()), ([], []))

    def test_two_uses_of_one_swatch_touching_are_not_a_pair(self):
        """用途の色が違っても色見本が同じなら同じ色（輪郭と眼帯など）。色見本の段で測る（2026-10-31）。"""
        swatches = {"outline": (26, 18, 40), "pupil": (26, 18, 40)}
        swatch_of = {"contour": "outline", "eyepatch": "outline", "face_pupil": "pupil"}
        self.assertEqual(inspect(grid_of(["ce", "ce"], "c=contour e=eyepatch"), swatches, swatch_of, outline=INK), ([], []))
        hard, _ = inspect(grid_of(["cp", "cp"], "c=contour p=face_pupil"), swatches, swatch_of, outline=INK)
        self.assertEqual(len(hard), 1)
        self.assertIn("outline / pupil", hard[0])

    def test_outline_gets_the_stricter_floor(self):
        """The identical dE passes between two fills and fails against an
        outline. `other` deliberately carries the same RGB as `outline`, so the
        only thing that differs between the two grids is the role."""
        palette = {"outline": (60, 60, 62), "fill": (60, 74, 62), "other": (60, 60, 62)}
        self.assertAlmostEqual(
            delta_e(rgb_to_lab(palette["outline"]), rgb_to_lab(palette["fill"])), 11.9, places=1
        )
        against_outline, _ = inspect(grid_of(["of", "of"], "o=outline f=fill"), palette, outline=INK)
        between_fills, _ = inspect(grid_of(["fx", "fx"], "f=fill x=other"), palette, outline=INK)
        self.assertEqual(len(against_outline), 1)
        self.assertEqual(between_fills, [])

    def test_a_lightness_edge_overrides_a_small_chroma_difference(self):
        palette = {"outline": (10, 10, 10), "dark": (20, 20, 20), "light": (200, 200, 200)}
        self.assertEqual(inspect(grid_of(["dl", "dl"], "d=dark l=light"), palette, outline=INK), ([], []))


class OutlineTest(unittest.TestCase):
    """輪郭の色見本は名前でなく、種類 outline の用途の色が指す色見本で決まる（ゲームが自分の輪郭の色を足せる）。"""

    def palette(self) -> palette_mod.Palette:
        use = palette_mod.Use
        return palette_mod.Palette(
            swatches={"outline": (26, 18, 40), "night_ink": (60, 60, 62), "fill": (60, 74, 62)},
            swatch_notes={}, kinds={},
            uses={
                "contour": use("contour", "outline", "outline", "n", "common"),
                "toy_line": use("toy_line", "night_ink", "outline", "n", "toy"),
                "patch": use("patch", "fill", "ornament", "n", "unit"),
            },
        )

    def test_every_swatch_an_outline_use_points_at_is_an_outline(self):
        self.assertEqual(outline_swatches(self.palette()), frozenset({"outline", "night_ink"}))

    def test_a_second_outline_swatch_gets_the_stricter_floor(self):
        pal = self.palette()
        grid = grid_of(["tp", "tp"], "t=toy_line p=patch")
        self.assertEqual(len(inspect(grid, *swatch_view(pal), outline=outline_swatches(pal))[0]), 1)
        self.assertEqual(inspect(grid, *swatch_view(pal), outline=INK), ([], []))

    def test_the_live_palette_has_one_outline_swatch(self):
        self.assertEqual(live_outline(), frozenset({"outline"}))


class TouchOkTest(unittest.TestCase):
    """見分けなくてよい色の組の表（checks/colour_touch_ok.json）。"""

    SWATCHES = {"belly": (179, 183, 163), "lip": (177, 181, 159), "mesh": (90, 94, 76), "fin": (92, 96, 78)}
    SWATCH_OF = {"a_belly": "belly", "a_lip": "lip", "a_mesh": "mesh", "a_fin": "fin"}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def write_table(self, text: str) -> Path:
        path = self.dir / "touch_ok.json"
        path.write_text(text, encoding="utf-8")
        return path

    def write_grid(self) -> Path:
        path = self.dir / "grid.txt"
        path.write_text("# type: unit\n# size: 2x2\n# map: b=a_belly l=a_lip\nbl\nbl\n", encoding="utf-8")
        return path

    def run_main(self, table: Path) -> tuple[int, str]:
        pal = palette_mod.Palette(
            swatches=dict(self.SWATCHES), swatch_notes={}, kinds={},
            uses={n: palette_mod.Use(n, s, "cloth", "n", "unit") for n, s in self.SWATCH_OF.items()})
        out = io.StringIO()
        with mock.patch.object(palette_mod, "load", return_value=pal), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = main([str(self.write_grid()), "--touch-ok", str(table)])
        return code, out.getvalue()

    def test_a_listed_pair_is_not_reported(self):
        grid = grid_of(["bl", "bl"], "b=a_belly l=a_lip")
        self.assertEqual(len(inspect(grid, self.SWATCHES, self.SWATCH_OF, outline=INK)[0]), 1)
        ok = {frozenset(("a_belly", "a_lip"))}
        self.assertEqual(inspect(grid, self.SWATCHES, self.SWATCH_OF, ok, outline=INK), ([], []))

    def test_other_pairs_in_the_same_grid_are_still_reported(self):
        grid = grid_of(["blmf", "blmf"], "b=a_belly l=a_lip m=a_mesh f=a_fin")
        hard, _ = inspect(grid, self.SWATCHES, self.SWATCH_OF, {frozenset(("a_belly", "a_lip"))}, outline=INK)
        self.assertEqual(len(hard), 1)
        self.assertIn("fin / mesh", hard[0])

    def test_a_listed_pair_does_not_cover_other_uses_of_the_same_swatches(self):
        """例外は書いた用途の組だけ。同じ色見本を指す別の用途の組は、今までどおり報告する。"""
        swatch_of = {**self.SWATCH_OF, "b_belly": "belly", "b_lip": "lip"}
        ok = {frozenset(("a_belly", "a_lip"))}
        other = grid_of(["bl", "bl"], "b=b_belly l=b_lip")
        self.assertEqual(len(inspect(other, self.SWATCHES, swatch_of, ok, outline=INK)[0]), 1)
        both = grid_of(["blBL", "bl.."], "b=a_belly l=a_lip B=b_belly L=b_lip")
        hard, _ = inspect(both, self.SWATCHES, swatch_of, ok, outline=INK)
        self.assertEqual(len(hard), 1)
        self.assertIn("2px, first at (1,0)", hard[0])  # 表にある組の接し方は数に入れない

    def test_a_table_that_cannot_be_read_is_not_an_absent_table(self):
        with mock.patch.object(Path, "read_text", side_effect=PermissionError("denied")):
            with self.assertRaises(GridError):
                load_touch_ok(self.dir / "locked.json", self.SWATCH_OF)

    def test_load_reads_pairs_of_use_names(self):
        path = self.write_table('{"a_belly+a_lip": "口は腹から続く"}')
        self.assertEqual(load_touch_ok(path, self.SWATCH_OF), {frozenset(("a_belly", "a_lip"))})

    def test_a_missing_table_allows_nothing(self):
        self.assertEqual(load_touch_ok(self.dir / "no_such_table.json", {"a"}), set())

    def test_load_refuses_a_broken_table(self):
        for text in (
            '{"a_belly+no_such_use": "理由"}',     # 無い用途の色
            '{"a_belly": "理由"}',                 # 2 色の組でない
            '{"a_belly+a_belly": "理由"}',
            '{"a_belly+a_lip+a_belly": "理由"}',
            '{"a_belly+a_lip": ""}',               # 理由が空
            '["a_belly+a_lip"]',                   # 名前をキーにしたオブジェクトでない
            '{"a_belly+a_lip": ',                  # JSON として読めない
        ):
            with self.subTest(text):
                with self.assertRaises(GridError):
                    load_touch_ok(self.write_table(text), self.SWATCH_OF)

    def test_main_passes_a_listed_pair_and_fails_without_it(self):
        self.assertEqual(self.run_main(self.write_table('{"a_belly+a_lip": "口は腹から続く"}'))[0], 0)
        self.assertEqual(self.run_main(self.write_table("{}"))[0], 1)

    def test_main_stops_on_a_broken_table(self):
        code, out = self.run_main(self.write_table('{"a_belly+no_such_use": "理由"}'))
        self.assertEqual(code, 2)
        self.assertIn("no_such_use", out)


class RepositoryTest(unittest.TestCase):
    """Threshold regression. If these start firing, the thresholds or the
    palette moved, and the spec in docs/ needs revisiting.

    入力は tests/fixtures/ の写し（2026-12-09 に assets/ から写した。絵を描き直しても、このテストは落ちない）。
    パレットは現役の palette/ を（色見本の段で）読むので、パレットが動いたら気付ける。"""

    def assert_report(self, relative: str, hard: int, warn: int):
        grid = parse(REPO_ROOT / relative)
        found_hard, found_warn = inspect(grid, *live_swatches(), outline=live_outline())
        self.assertEqual(len(found_hard), hard, f"{relative} hard: {found_hard}")
        self.assertEqual(len(found_warn), warn, f"{relative} warn: {found_warn}")

    def test_converged_assets_are_clean(self):
        for relative in (
            "tests/fixtures/chest.txt",
            "tests/fixtures/plain.txt",
            "tests/fixtures/castle_nw.txt",
            "tests/fixtures/castle_ne.txt",
            "tests/fixtures/castle_sw.txt",
            "tests/fixtures/castle_se.txt",
        ):
            with self.subTest(relative):
                self.assert_report(relative, hard=0, warn=0)

    def test_knight_pupil_is_the_outline_swatch(self):
        """The pupil touches the eye outline on purpose. Since 2026-11-05 the
        use `face_pupil` points at the `outline` swatch (as unit eyes do), so the
        pair is one colour, not two to tell apart."""
        grid = parse(REPO_ROOT / "types/face/reference/knight.txt")
        hard, _ = inspect(grid, *live_swatches(), outline=live_outline())
        self.assertEqual(hard, [])


if __name__ == "__main__":
    unittest.main()
