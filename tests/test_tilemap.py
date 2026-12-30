"""Checks for the tile layout tool.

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

import tilemap  # noqa: E402
from gridfile import GridError, load_palette  # noqa: E402


def write_layout(text: str) -> Path:
    handle = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
    handle.write(text)
    handle.close()
    return Path(handle.name)


class LayoutTest(unittest.TestCase):
    def test_names_become_a_grid(self):
        layout = tilemap.read_layout(write_layout("plain plain\nplain plain\n"))
        self.assertEqual(layout, [["plain", "plain"], ["plain", "plain"]])

    def test_dot_is_an_empty_cell(self):
        layout = tilemap.read_layout(write_layout("plain .\n. plain\n"))
        self.assertEqual(layout, [["plain", None], [None, "plain"]])

    def test_comments_and_blank_lines_are_skipped(self):
        layout = tilemap.read_layout(write_layout("# a map\n\nplain plain\n\n# end\n"))
        self.assertEqual(layout, [["plain", "plain"]])

    def test_ragged_rows_are_rejected(self):
        with self.assertRaises(SystemExit):
            tilemap.read_layout(write_layout("plain plain\nplain\n"))

    def test_an_empty_file_is_rejected(self):
        with self.assertRaises(SystemExit):
            tilemap.read_layout(write_layout("# nothing here\n"))

    def test_the_shipped_example_parses(self):
        layout = tilemap.read_layout(REPO_ROOT / "layouts" / "example.txt")
        self.assertEqual(len(layout), 6)
        self.assertTrue(all(len(row) == 8 for row in layout))


class ComposeTest(unittest.TestCase):
    """タイルは tests/fixtures/ の写し（2026-12-09 に assets/tile/ から写した）を並べる。"""

    FIXTURES = REPO_ROOT / "tests" / "fixtures"

    def setUp(self):
        self.palette = load_palette()

    def test_size_is_tiles_times_grid_times_scale(self):
        sheet = tilemap.compose([["plain"] * 3] * 2, self.palette, scale=4, tile_dir=self.FIXTURES)
        self.assertEqual(sheet.size, (3 * 16 * 4, 2 * 16 * 4))

    def test_empty_cells_stay_transparent(self):
        sheet = tilemap.compose([["plain", None]], self.palette, scale=1, tile_dir=self.FIXTURES)
        self.assertEqual(sheet.size, (32, 16))
        self.assertEqual(sheet.getpixel((24, 8))[3], 0)
        self.assertNotEqual(sheet.getpixel((8, 8))[3], 0)

    def test_a_derived_tile_composes_like_any_other(self):
        sheet = tilemap.compose([["river_nw"]], self.palette, scale=1, tile_dir=self.FIXTURES)
        self.assertEqual(sheet.size, (16, 16))

    def test_an_empty_layout_is_rejected(self):
        with self.assertRaises(GridError):
            tilemap.compose([[None, None]], self.palette, scale=1, tile_dir=self.FIXTURES)

    def cell(self, text: str, tile_dir: Path | None = None):
        return tilemap.compose([[text]], self.palette, scale=1, tile_dir=tile_dir or self.FIXTURES)

    def test_names_joined_with_plus_are_stacked_in_one_cell(self):
        below, above, both = self.cell("plain"), self.cell("chest"), self.cell("plain+chest")
        self.assertEqual(both.size, (16, 16))
        self.assertEqual(both.getpixel((8, 8)), above.getpixel((8, 8)))   # 手前の絵
        self.assertEqual(above.getpixel((0, 0))[3], 0)
        self.assertEqual(both.getpixel((0, 0)), below.getpixel((0, 0)))   # 手前の透明な所は奥の絵が見える

    def test_a_quarter_is_placed_where_it_is_in_the_tile(self):
        below, above = self.cell("plain"), self.cell("castle_nw")
        for quarter, (left, top) in {"nw": (0, 0), "ne": (8, 0), "sw": (0, 8), "se": (8, 8)}.items():
            with self.subTest(quarter):
                both = self.cell(f"plain+castle_nw@{quarter}")
                for y in range(16):
                    for x in range(16):
                        inside = left <= x < left + 8 and top <= y < top + 8
                        self.assertEqual(both.getpixel((x, y)), (above if inside else below).getpixel((x, y)), (x, y))

    def test_quarters_of_different_tiles_share_a_cell(self):
        both = self.cell("plain+castle_nw@nw+river_ne@se")
        self.assertEqual(both.getpixel((3, 3)), self.cell("castle_nw").getpixel((3, 3)))
        self.assertEqual(both.getpixel((12, 12)), self.cell("river_ne").getpixel((12, 12)))
        self.assertEqual(both.getpixel((12, 3)), self.cell("plain").getpixel((12, 3)))

    def test_a_bad_cell_is_rejected_with_the_cell_in_the_message(self):
        for text in ("plain+castle_nw@north", "plain+castle_nw@", "plain+", "+plain", "@nw"):
            with self.subTest(text):
                with self.assertRaises(GridError) as cm:
                    self.cell(text)
                self.assertIn(text, str(cm.exception))

    def test_a_tile_with_an_odd_side_has_no_quarters(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "odd.txt").write_text("# type: tile\n# size: 3x2\n# map: o=contour\nooo\nooo\n", encoding="utf-8")
            with self.assertRaises(GridError):
                self.cell("odd@nw", Path(tmp))


class SeamFixtureTest(unittest.TestCase):
    """The bug that motivated this tool. It is here so the fixture cannot be
    deleted by accident, and to pin the fact that the cheap checks miss it."""

    FIXTURE = REPO_ROOT / "tests" / "fixtures" / "river_v_seam_bug.txt"
    FIXED = REPO_ROOT / "tests" / "fixtures" / "river_v_first_version.txt"

    def test_the_broken_tile_still_passes_the_cheap_checks(self):
        from check_colors import inspect
        from gridfile import check, parse

        palette = load_palette()
        grid = parse(self.FIXTURE)
        self.assertEqual(check(grid, palette), [])
        self.assertEqual(inspect(grid, palette, outline=frozenset({"contour"})), ([], []))

    def test_it_differs_from_the_fixed_tile_only_at_the_edges(self):
        """Both sides are fixtures on purpose.

        This used to compare the broken tile against the live assets/tile/river_v.txt.
        That tile was redrawn when the grassland set gave the river a two-pixel dirt
        bank, and every row started differing - which said nothing about the seam bug.
        """
        from gridfile import parse

        broken = parse(self.FIXTURE).rows
        fixed = parse(self.FIXED).rows
        differing = [y for y, (a, b) in enumerate(zip(broken, fixed)) if a != b]
        self.assertEqual(differing, [0, 15])


class UnplacedTest(unittest.TestCase):
    """新しいセットは全点をレイアウトに置く（CLAUDE.md）。どのレイアウトにも無いタイルを出す。"""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.tiles, self.layouts = root / "tile", root / "layouts"
        (self.tiles / "set").mkdir(parents=True)
        self.layouts.mkdir()
        for name in ("plain", "river_v", "set/rock_nw"):
            (self.tiles / f"{name}.txt").write_text("# placeholder\n", encoding="utf-8")
        (self.layouts / "a.txt").write_text("# comment\nplain .\nplain plain\n", encoding="utf-8")

    def test_lists_tiles_in_no_layout(self):
        self.assertEqual(tilemap.unplaced(self.tiles, self.layouts), ["river_v", "set/rock_nw"])

    def test_a_tile_in_any_layout_counts_as_placed(self):
        (self.layouts / "b.txt").write_text("river_v set/rock_nw\n", encoding="utf-8")
        self.assertEqual(tilemap.unplaced(self.tiles, self.layouts), [])

    def test_a_nested_tile_is_named_by_its_path_like_load_tile(self):
        (self.layouts / "b.txt").write_text("river_v rock_nw\n", encoding="utf-8")  # load_tile は tile/rock_nw.txt を探す
        self.assertEqual(tilemap.unplaced(self.tiles, self.layouts), ["set/rock_nw"])

    def test_stacked_tiles_and_quarters_count_as_placed(self):
        (self.layouts / "b.txt").write_text("plain+river_v@nw+set/rock_nw\n", encoding="utf-8")
        self.assertEqual(tilemap.unplaced(self.tiles, self.layouts), [])

    def test_a_missing_layout_dir_stops_instead_of_listing_every_tile(self):
        with self.assertRaises(SystemExit):
            tilemap.unplaced(self.tiles, self.layouts / "nowhere")

    def test_unplaced_cannot_be_combined_with_layout(self):
        with self.assertRaises(SystemExit):
            tilemap.main(["--unplaced", "--layout", str(self.layouts / "a.txt")])


class MainTest(unittest.TestCase):
    """--type で置き場所を選ぶこと、フォルダ分けしたタイル（set/river_v）を保存できること。"""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        source = (REPO_ROOT / "tests" / "fixtures" / "river_v_first_version.txt").read_text(encoding="utf-8")
        for rel in ("tile/set/river_v.txt", "stand/tree.txt"):
            path = self.root / rel
            path.parent.mkdir(parents=True)
            path.write_text(source, encoding="utf-8")
        patch = mock.patch.object(tilemap, "ASSET_DIR", self.root)
        patch.start()
        self.addCleanup(patch.stop)

    def run_main(self, *args: str) -> int:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return tilemap.main([*args, "-o", str(self.root / "out")])

    def test_repeat_of_a_nested_tile_makes_its_folder(self):
        self.assertEqual(self.run_main("--repeat", "set/river_v"), 0)
        self.assertTrue((self.root / "out/set/river_v_tiled.png").is_file())

    def test_the_default_run_finds_nested_tiles(self):
        self.assertEqual(self.run_main(), 0)
        self.assertTrue((self.root / "out/set/river_v_tiled.png").is_file())

    def test_type_chooses_the_asset_folder(self):
        self.assertEqual(self.run_main("--type", "stand", "--repeat", "tree"), 0)
        self.assertTrue((self.root / "out/tree_tiled.png").is_file())
        self.assertEqual(self.run_main("--repeat", "tree"), 1)

    def test_type_chooses_the_folder_for_unplaced(self):
        layouts = self.root / "layouts"
        layouts.mkdir()
        (layouts / "map.txt").write_text("tree\n", encoding="utf-8")
        with mock.patch.object(tilemap, "LAYOUT_DIR", layouts):
            self.assertEqual(self.run_main("--type", "stand", "--unplaced"), 0)
            self.assertEqual(self.run_main("--unplaced"), 1)

    def test_a_type_without_assets_stops(self):
        with self.assertRaises(SystemExit):
            self.run_main("--type", "nowhere")


if __name__ == "__main__":
    unittest.main()
