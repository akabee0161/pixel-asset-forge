"""灰色で描いた魚の絵を部品に分ける道具（tools/fish_split.py）。

    .venv/bin/python -m unittest tests.test_fish_split

tests/fixtures/fish_split/ は、灰色のコイの絵と、それを分けた部品（出どころのゲームの道具で作った）。
"""
from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

import fish_split  # noqa: E402

FIXTURES = REPO_ROOT / "tests" / "fixtures" / "fish_split"


def rows_of(path: Path) -> list[str]:
    return [line for line in path.read_text(encoding="utf-8").splitlines() if not line.startswith("#")]


def temp_dir(test: unittest.TestCase) -> Path:
    """テストが終わると消える一時フォルダ。"""
    tmp = tempfile.TemporaryDirectory()
    test.addCleanup(tmp.cleanup)
    return Path(tmp.name)


class ReproduceTest(unittest.TestCase):
    """出どころのゲームの道具と、同じ部品・同じ並びになる。"""

    def check(self, fish: str, argv: list[str]):
        out = temp_dir(self)
        with contextlib.redirect_stdout(io.StringIO()):
            code = fish_split.main([str(FIXTURES / f"{fish}_source.txt"), "--out", str(out), *argv])
        self.assertEqual(code, 0)
        expected = FIXTURES / fish
        order = (expected / "order.list").read_text(encoding="utf-8").split()
        self.assertEqual((out / "order.list").read_text(encoding="utf-8").split(), order)
        self.assertEqual(sorted(p.name for p in out.glob("*.txt")), sorted(f"{p}.txt" for p in order))
        for part in order:
            with self.subTest(fish=fish, part=part):
                self.assertEqual(rows_of(out / f"{part}.txt"), rows_of(expected / f"{part}.txt"))
                self.assertEqual((out / f"{part}.txt").read_text(encoding="utf-8").splitlines()[:6],
                                 (expected / f"{part}.txt").read_text(encoding="utf-8").splitlines()[:6])

    def test_koi(self):
        self.check("koi", ["--parts", "pectoral", "dorsal", "body", "anal", "tail"])

    def test_a_fin_named_body_stays_in_the_body(self):
        # 腹びれは体の部品に入れる決まり（types/fish/SPEC.md）。塊に body と名付けたら、体から抜かない
        out = temp_dir(self)
        src = FIXTURES / "koi_source.txt"
        with contextlib.redirect_stdout(io.StringIO()):
            code = fish_split.main([str(src), "--out", str(out),
                                    "--parts", "pectoral", "dorsal", "body", "anal", "tail"])
        self.assertEqual(code, 0)
        order = (out / "order.list").read_text(encoding="utf-8").split()
        self.assertEqual(order.count("body"), 1)
        body = rows_of(out / "body.txt")
        anal = rows_of(out / "anal.txt")
        fin = [(x, y) for y, row in enumerate(rows_of(src)) for x, ch in enumerate(row) if ch == "f"]
        pelvic = [(x, y) for x, y in fin if 15 <= x <= 17 and y >= 11]  # 腹びれの塊（胸びれと尻びれの間）
        self.assertTrue(pelvic)
        for x, y in pelvic:
            self.assertEqual(body[y][x], "f", (x, y))
            self.assertEqual(anal[y][x], ".", (x, y))


HEAD = ("# type: fish\n# size: 12x6\n# light: upper-left\n# bg: transparent\n"
        "# map: o=contour b=fish_gray_back m=fish_gray_base h=fish_gray_belly f=fish_gray_fin\n"
        "# map: w=fish_eye_white p=fish_eye_pupil\n")
# ひれが 2 つ（左に背びれ、右に尾）。目は 1 画素。
SMALL = [
    "...ofo......",
    "..obbbbbo.of",
    ".owmmmmmoff.",
    ".ohhhhhho.of",
    "..oooooo....",
    "............",
]


class SplitTest(unittest.TestCase):
    def source(self, rows=SMALL) -> Path:
        path = temp_dir(self) / "small.txt"
        path.write_text(HEAD + "\n".join(rows) + "\n", encoding="utf-8")
        return path

    def test_parts_stack_back_to_the_original(self):
        result = fish_split.split(fish_split.load(self.source()), ["dorsal", "tail"])
        self.assertEqual(result.order, ["body", "dorsal", "tail", "eye"])
        stacked = {}
        for part in result.order:
            stacked.update(result.layers[part])
        self.assertEqual(stacked, fish_split.load(self.source()).cells)

    def test_the_body_is_filled_where_the_eye_was_taken(self):
        result = fish_split.split(fish_split.load(self.source()), ["dorsal", "tail"])
        self.assertEqual(result.layers["eye"], {(2, 2): "w"})
        self.assertEqual(result.layers["body"][(2, 2)], "m")

    def test_a_rectangle_is_added_to_a_part(self):
        # はさみのように体の色を含む部品は、四角の中の透明でない画素を手で足す（それだけに接する輪郭も付いてくる）
        out = temp_dir(self)
        with contextlib.redirect_stdout(io.StringIO()):
            code = fish_split.main([str(self.source()), "--out", str(out), "--parts", "dorsal", "tail",
                                    "--rect", "claw:1,3,3,4"])
        self.assertEqual(code, 0)
        self.assertEqual(rows_of(out / "claw.txt"), ["." * 12] * 2 + [".o..........", ".ohh........", "..oo........", "." * 12])
        self.assertIn("claw", (out / "order.list").read_text(encoding="utf-8").split())

    def test_describe_lists_the_fins_left_to_right(self):
        fins = fish_split.fin_components(fish_split.load(self.source()))
        self.assertEqual(len(fins), 2)
        self.assertLess(min(x for x, _ in fins[0]), min(x for x, _ in fins[1]))

    def test_the_wrong_number_of_part_names_stops_with_2(self):
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            code = fish_split.main([str(self.source()), "--out", str(temp_dir(self)), "--parts", "dorsal"])
        self.assertEqual(code, 2)
        self.assertIn("2", err.getvalue())

    def test_without_parts_it_only_describes(self):
        out = temp_dir(self) / "out"
        report = io.StringIO()
        with contextlib.redirect_stdout(report):
            self.assertEqual(fish_split.main([str(self.source()), "--out", str(out)]), 0)
        self.assertIn("f0", report.getvalue())
        self.assertIn("f1", report.getvalue())
        self.assertFalse(out.exists())

    def test_cells_given_to_the_body_stay_in_the_body(self):
        # --cell body:… と --rect body:… の画素は体に残す（体の補いで消さない）
        for flag in (["--cell", "body:1,2"], ["--rect", "body:1,1,2,2"]):
            with self.subTest(flag=flag):
                out = temp_dir(self)
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    code = fish_split.main([str(self.source()), "--out", str(out), "--parts", "dorsal", "tail", *flag])
                self.assertEqual(code, 0)
                self.assertEqual(rows_of(out / "body.txt")[2][1], "o")

    def test_nothing_is_written_when_the_parts_do_not_stack_back(self):
        out = temp_dir(self) / "out"
        original = fish_split.split
        fish_split.split = lambda *a, **k: fish_split.Result(["body"], {"body": {}})  # 戻らない分け方
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                code = fish_split.main([str(self.source()), "--out", str(out), "--parts", "dorsal", "tail"])
        finally:
            fish_split.split = original
        self.assertEqual(code, 1)
        self.assertFalse(out.exists())

    def test_the_order_file_is_not_read_as_a_grid(self):
        # 部品の置き場（assets/part/fish/<ID>/）に書いても validate.py がグリッドとして読まない名前
        out = temp_dir(self)
        with contextlib.redirect_stdout(io.StringIO()):
            fish_split.main([str(self.source()), "--out", str(out), "--parts", "dorsal", "tail"])
        self.assertEqual(sorted(p.name for p in out.glob("*.txt")), ["body.txt", "dorsal.txt", "eye.txt", "tail.txt"])
        self.assertEqual((out / "order.list").read_text(encoding="utf-8").split(), ["body", "dorsal", "tail", "eye"])

    def test_a_derived_grid_gives_parts_that_can_be_read(self):
        # 反転で作った派生ファイルの from・transform を部品に写すと、部品が読めなくなる
        source = self.source()
        derived = source.with_name("derived.txt")
        derived.write_text("# from: small.txt\n# transform: mirror_x\n", encoding="utf-8")
        out = temp_dir(self)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(fish_split.main([str(derived), "--out", str(out), "--parts", "tail", "dorsal"]), 0)
        whole = fish_split.parse(derived)
        for path in out.glob("*.txt"):
            part = fish_split.parse(path)
            self.assertEqual((part.type, part.width, part.height, part.charmap), ("fish", 12, 6, whole.charmap))

    def test_rows_that_do_not_match_the_size_stop_with_2(self):
        for rows in ([row[:-1] for row in SMALL], [row + "o" for row in SMALL], SMALL[:-1]):
            with self.subTest(rows=rows):
                out = temp_dir(self) / "out"
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
                    code = fish_split.main([str(self.source(rows)), "--out", str(out), "--parts", "dorsal", "tail"])
                self.assertEqual(code, 2)
                self.assertIn("12x6", err.getvalue())
                self.assertFalse(out.exists())

    def test_eye_box_keeps_eye_coloured_pixels_outside_it_in_the_body(self):
        rows = list(SMALL)
        rows[3] = ".ohhhhpho.of"  # 目の色だが目でない画素（ブルーギルの耳の黒い点のような）
        result = fish_split.split(fish_split.load(self.source(rows)), ["dorsal", "tail"], eye_box=(0, 3, 0, 5))
        self.assertEqual(result.layers["eye"], {(2, 2): "w"})
        self.assertEqual(result.layers["body"][(6, 3)], "p")


if __name__ == "__main__":
    unittest.main()
