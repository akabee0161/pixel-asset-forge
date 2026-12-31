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


class StandTest(unittest.TestCase):
    """マスからはみ出す物と人を、組んだ地面の上に、足もとの奥から順に描く。"""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.palette = load_palette()
        self.grid("tile/floor", "tile", ["g" * 4] * 4, "g=ground_floor_shadow")
        # 高さ 8。下の 4 行は影（根元のマスの下へ出る）
        self.grid("stand/post", "stand", ["oo"] * 4 + ["ss"] * 4, "o=contour s=ground_floor_hi")
        self.grid("unit/man", "unit", ["kkkk"] * 6, "k=skin_fair_base")

    def grid(self, name: str, type_: str, rows: list[str], charmap: str):
        path = self.root / f"{name}.txt"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# type: {type_}\n# size: {len(rows[0])}x{len(rows)}\n# map: {charmap}\n" + "\n".join(rows) + "\n",
                        encoding="utf-8")

    def table(self, text: str) -> Path:
        path = self.root / "table.txt"
        path.write_text(text, encoding="utf-8")
        return path

    def draw(self, text: str, columns: int = 4, rows: int = 4):
        with mock.patch.object(tilemap, "ASSET_DIR", self.root):
            return tilemap.compose([["floor"] * columns for _ in range(rows)], self.palette, scale=1,
                                   tile_dir=self.root / "tile", stands=tilemap.read_stands(self.table(text)))

    def rgb(self, name: str):
        return self.palette[name]

    def test_a_table_has_a_name_a_root_cell_and_a_width(self):
        stands = tilemap.read_stands(self.table("# 注記\n\nstand/post 1 2\nstand/house 0 3 4\n"))
        self.assertEqual([(s.name, s.column, s.row, s.width) for s in stands], [("stand/post", 1, 2, 1), ("stand/house", 0, 3, 4)])

    def test_a_bad_line_is_rejected_with_its_number(self):
        for line in ("post 1 2", "stand/post 1", "stand/post a 2", "stand/post 1 2 0", "stand/post 1 2 1 9", "stand/post -1 2"):
            with self.subTest(line):
                with self.assertRaises(GridError) as cm:
                    tilemap.read_stands(self.table(f"# 注記\n{line}\n"))
                self.assertIn(":2:", str(cm.exception))

    def test_the_fifth_row_from_the_bottom_is_the_foot_of_the_root_cell(self):
        sheet = self.draw("stand/post 1 2")
        # 根元はマス (1, 2) = x 4..7, y 8..11。絵は幅 2 なので x 5..6、5 行目（下から）が y 11
        self.assertEqual(sheet.size, (16, 16))
        self.assertEqual(sheet.getpixel((5, 11))[:3], self.rgb("contour"))
        self.assertEqual(sheet.getpixel((6, 8))[:3], self.rgb("contour"))
        self.assertEqual(sheet.getpixel((5, 12))[:3], self.rgb("ground_floor_hi"))
        self.assertEqual(sheet.getpixel((4, 11))[:3], self.rgb("ground_floor_shadow"))
        self.assertEqual(sheet.getpixel((5, 7))[:3], self.rgb("ground_floor_shadow"))

    def test_a_wide_root_puts_the_picture_at_its_middle(self):
        sheet = self.draw("stand/post 0 2 3")   # 根元は x 0..11。真ん中は 6
        self.assertEqual([x for x in range(16) if sheet.getpixel((x, 11))[:3] == self.rgb("contour")], [5, 6])

    def test_other_types_stand_with_their_bottom_on_the_foot(self):
        sheet = self.draw("unit/man 1 2")
        ys = [y for y in range(16) if sheet.getpixel((5, y))[:3] == self.rgb("skin_fair_base")]
        self.assertEqual(ys, list(range(6, 12)))

    def test_drawn_from_the_back_whatever_the_order_in_the_table(self):
        sheet = self.draw("unit/man 1 3\nstand/post 1 2\n")   # 人は 1 マス手前なので、柱の影と幹を隠す
        self.assertEqual(sheet.getpixel((5, 11))[:3], self.rgb("skin_fair_base"))
        sheet = self.draw("stand/post 1 3\nunit/man 1 2\n")   # 人は 1 マス奥なので、柱に隠れる
        self.assertEqual(sheet.getpixel((5, 12))[:3], self.rgb("contour"))
        self.assertEqual(sheet.getpixel((5, 11))[:3], self.rgb("skin_fair_base"))

    def test_the_same_row_keeps_the_order_of_the_table(self):
        self.assertEqual(self.draw("unit/man 1 2\nstand/post 1 2").getpixel((5, 9))[:3], self.rgb("contour"))
        self.assertEqual(self.draw("stand/post 1 2\nunit/man 1 2").getpixel((5, 9))[:3], self.rgb("skin_fair_base"))

    def test_what_leaves_the_map_is_cut(self):
        sheet = self.draw("unit/man 0 0\nstand/post 3 3")
        self.assertEqual(sheet.size, (16, 16))
        self.assertEqual(sheet.getpixel((0, 0))[:3], self.rgb("skin_fair_base"))

    def test_a_root_outside_the_map_stops(self):
        for line in ("stand/post 4 0", "stand/post 0 4", "stand/post 3 0 2"):
            with self.subTest(line), self.assertRaises(GridError):
                self.draw(line)

    def test_a_stand_with_an_odd_width_stops(self):
        self.grid("stand/odd", "stand", ["ooo"] * 6, "o=contour")
        with self.assertRaises(GridError):
            self.draw("stand/odd 1 2")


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

    def test_names_in_a_stand_table_count_as_placed_for_their_type_only(self):
        (self.layouts / "stand").mkdir()
        (self.layouts / "stand" / "a.txt").write_text("tile/river_v 0 0\nstand/plain 0 0\nunit/set/rock_nw 1 1\n", encoding="utf-8")
        self.assertEqual(tilemap.unplaced(self.tiles, self.layouts), ["set/rock_nw"])

    def test_a_stand_is_placed_only_by_a_stand_table(self):
        """地面のマップにある同じ名前のタイル（tree）を、stand の置き忘れと取り違えない。"""
        stands = self.tiles.parent / "stand"
        stands.mkdir()
        (stands / "plain.txt").write_text("# placeholder\n", encoding="utf-8")
        self.assertEqual(tilemap.unplaced(stands, self.layouts), ["plain"])   # a.txt の plain は地面のタイル
        (self.layouts / "stand").mkdir()
        (self.layouts / "stand" / "a.txt").write_text("stand/plain 0 0\n", encoding="utf-8")
        self.assertEqual(tilemap.unplaced(stands, self.layouts), [])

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
        for rel in ("tile/set/river_v.txt", "stand/tree.txt", "item/coin.txt"):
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
        (layouts / "map.txt").write_text("coin\n", encoding="utf-8")
        with mock.patch.object(tilemap, "LAYOUT_DIR", layouts):
            self.assertEqual(self.run_main("--type", "item", "--unplaced"), 0)
            self.assertEqual(self.run_main("--type", "stand", "--unplaced"), 1)
            self.assertEqual(self.run_main("--unplaced"), 1)

    def test_stand_needs_a_layout_and_draws_over_it(self):
        layout, table = self.root / "map.txt", self.root / "stands.txt"
        layout.write_text("set/river_v set/river_v\nset/river_v set/river_v\n", encoding="utf-8")
        table.write_text("tile/set/river_v 0 1 2\n", encoding="utf-8")
        self.assertEqual(self.run_main("--layout", str(layout), "--stand", str(table)), 0)
        self.assertTrue((self.root / "out/map_tiled.png").is_file())
        for args in (("--stand", str(table)), ("--repeat", "set/river_v", "--stand", str(table)), ("--unplaced", "--stand", str(table))):
            with self.subTest(args), self.assertRaises(SystemExit):
                self.run_main(*args)

    def test_a_missing_picture_or_table_fails(self):
        layout = self.root / "map.txt"
        layout.write_text("set/river_v\n", encoding="utf-8")
        table = self.root / "stands.txt"
        self.assertEqual(self.run_main("--layout", str(layout), "--stand", str(table)), 1)
        table.write_bytes(b"#\xff\n")   # UTF-8 でない
        self.assertEqual(self.run_main("--layout", str(layout), "--stand", str(table)), 1)
        table.write_text("stand/nowhere 0 0\n", encoding="utf-8")
        self.assertEqual(self.run_main("--layout", str(layout), "--stand", str(table)), 1)

    def test_a_type_without_assets_stops(self):
        with self.assertRaises(SystemExit):
            self.run_main("--type", "nowhere")


if __name__ == "__main__":
    unittest.main()
