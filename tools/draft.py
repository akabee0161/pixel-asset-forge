#!/usr/bin/env python3
"""図形で下描きを描き、点の絵（升目）に落とす。

    tools/draft.py drafts/dragon.py              # build/draft/<名前>.txt・.png・_x8.png
    tools/draft.py drafts/dragon.py --only back  # 名前に back を含む絵だけ

**下描きは最初の一手で、正は升目。** 気に入った build/draft/<名前>.txt を assets/<型>/ に写し、そこから先は
升目を直す。描き直しで、手で直した升目が消えるのを防ぐため、この道具は assets/ に書かない。
どの型で使うかは types/<型>/SPEC.md（質の出どころは types/creature/SPEC.md）。

下描きのファイルは TYPE と drafts() を持つ Python。

    from draft import Draft

    TYPE = "creature"

    def drafts():
        d = Draft(40, 40)
        with d.layer() as l:                                   # 奥の層から順に
            l.ellipse(20, 24, 5, 5.5, "dragon_scale_shadow")   # 中心 x, y、半径 x, y
            l.polygon([(20, 20), (24, 22), (20, 25)], "dragon_wing_base", mirror=True)
            l.line((18, 24), (22, 24), 0.6, "dragon_belly_shadow")
        with d.layer(outline=None) as l:                       # 輪郭を付けない層（体の中の模様）
            ...
        d.dot(22, 13, "dragon_eye", mirror=True)               # 縮めた後の 1 画素
        return {"dragon_front": d}

- 層を抜けるときに 8 倍の大きさから縮め、1 マスごとに多数決で色を決め、外側へ輪郭 1px を付けて手前に重ねる
- 座標はマスの単位で、小数でよい。mirror=True は絵の真ん中について左右対称にもう 1 つ描く
- 色は、その型で使える用途の色の名前。色を試す間は '#rrggbb' も書ける（その絵は PNG だけを出し、升目は書かない）
- CHARS = {"用途の色": "文字"} で升目の文字を決められる。書かない色には自動で割り当てる（ファイルの全部の絵で共通）
- 乱数を使うなら種を固定する。2 回描いて違えば止める
"""
from __future__ import annotations

import argparse
import contextlib
import importlib.util
import string
import sys
from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))

import palette as palette_mod
from gridfile import BACKGROUND, HEX_RE, REPO_ROOT, GridError, display, hex_to_rgb

OUTPUT_DIR = REPO_ROOT / "build" / "draft"
ASSET_DIR = REPO_ROOT / "assets"
OVERSAMPLE = 8  # 1 マスを何倍で描いてから縮めるか
CONTOUR = "contour"
CONTOUR_CHAR = "o"
LETTERS = [c for c in string.ascii_lowercase + string.ascii_uppercase + string.digits if c != CONTOUR_CHAR]
NEIGHBOURS = ((1, 0), (-1, 0), (0, 1), (0, -1))


class Layer:
    """1 枚の層。OVERSAMPLE 倍の大きさに、輪郭なしで描く。"""

    def __init__(self, width: int, height: int):
        self.width, self.height = width, height
        self.colours: list[str] = []  # 画素の値 n は colours[n - 1]。0 は何も無い所
        self.image = Image.new("L", (width * OVERSAMPLE, height * OVERSAMPLE), 0)

    def _ink(self, colour: str) -> int:
        if colour not in self.colours:
            if len(self.colours) == 255:
                raise GridError("1 つの層に使える色は 255 まで")
            self.colours.append(colour)
        return self.colours.index(colour) + 1

    def _draw(self, paint, mirror: bool) -> None:
        """``paint(ペン)`` で描く。mirror なら、描いた画素をそのまま裏返してもう 1 つ重ねる。

        座標を裏返して描き直すと、図形の端の 1 画素の丸めで、縮めた形が左右でずれることがある。"""
        paint(ImageDraw.Draw(self.image))
        if mirror:
            other = Image.new("L", self.image.size, 0)
            paint(ImageDraw.Draw(other))
            other = other.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            self.image.paste(other, mask=other.point(lambda v: 255 if v else 0))

    def ellipse(self, x: float, y: float, rx: float, ry: float, colour: str, mirror: bool = False) -> None:
        ink, s = self._ink(colour), OVERSAMPLE
        box = [(x - rx) * s, (y - ry) * s, (x + rx) * s, (y + ry) * s]
        self._draw(lambda pen: pen.ellipse(box, fill=ink), mirror)

    def polygon(self, points, colour: str, mirror: bool = False) -> None:
        ink, s = self._ink(colour), OVERSAMPLE
        corners = [(x * s, y * s) for x, y in points]
        self._draw(lambda pen: pen.polygon(corners, fill=ink), mirror)

    def line(self, start, end, width: float, colour: str, mirror: bool = False) -> None:
        """端の丸い線。"""
        ink, s = self._ink(colour), OVERSAMPLE
        r = width * s / 2
        ends = [(x * s, y * s) for x, y in (start, end)]

        def paint(pen):
            pen.line(ends, fill=ink, width=max(1, int(width * s)))
            for x, y in ends:
                pen.ellipse([x - r, y - r, x + r, y + r], fill=ink)

        self._draw(paint, mirror)

    def reduce(self) -> list[list[str | None]]:
        """1 マスごとの多数決。透明が半分を超えるマスは塗らない。同数なら、左の列から見て先に出た色。"""
        n = OVERSAMPLE
        # 縦横を入れ替えておくと、切り出したバイト列が左の列から順に並ぶ
        turned = self.image.transpose(Image.Transpose.TRANSPOSE)
        rows: list[list[str | None]] = []
        for y in range(self.height):
            row: list[str | None] = []
            for x in range(self.width):
                counts = Counter(turned.crop((y * n, x * n, (y + 1) * n, (x + 1) * n)).tobytes())
                empty = counts.pop(0, 0)
                if not counts or empty > n * n / 2:
                    row.append(None)
                else:
                    row.append(self.colours[counts.most_common(1)[0][0] - 1])
            rows.append(row)
        return rows


class Draft:
    """1 枚の下描き。``cells[y][x]`` は色の名前か None（透明）。"""

    def __init__(self, width: int, height: int):
        self.width, self.height = width, height
        self.cells: list[list[str | None]] = [[None] * width for _ in range(height)]

    @contextlib.contextmanager
    def layer(self, outline: str | None = CONTOUR):
        """手前に重ねる 1 層。``outline`` は外側に付ける輪郭の色（None なら付けない）。"""
        layer = Layer(self.width, self.height)
        yield layer
        cells = layer.reduce()
        if outline is not None:
            cells = self._outlined(cells, outline)
        for y, row in enumerate(cells):
            for x, colour in enumerate(row):
                if colour is not None:
                    self.cells[y][x] = colour

    def _outlined(self, cells, outline: str):
        def filled(x: int, y: int) -> bool:
            return 0 <= x < self.width and 0 <= y < self.height and cells[y][x] is not None

        return [[outline if colour is None and any(filled(x + dx, y + dy) for dx, dy in NEIGHBOURS) else colour
                 for x, colour in enumerate(row)] for y, row in enumerate(cells)]

    def dot(self, x: int, y: int, colour: str, mirror: bool = False) -> None:
        """縮めた後の絵に、1 画素を直に置く。"""
        if not (0 <= x < self.width and 0 <= y < self.height):
            raise GridError(f"dot ({x},{y}) は {self.width}x{self.height} の外")
        self.cells[y][x] = colour
        if mirror:
            self.cells[y][self.width - 1 - x] = colour

    def shift(self, dx: int, dy: int) -> None:
        """今までに描いた絵をずらす。はみ出した分は捨てる。"""
        moved: list[list[str | None]] = [[None] * self.width for _ in range(self.height)]
        for y, row in enumerate(self.cells):
            for x, colour in enumerate(row):
                if colour is not None and 0 <= x + dx < self.width and 0 <= y + dy < self.height:
                    moved[y + dy][x + dx] = colour
        self.cells = moved

    def colours(self) -> set[str]:
        return {c for row in self.cells for c in row if c is not None}


def is_literal(colour: str) -> bool:
    return HEX_RE.fullmatch(colour) is not None


def assign_letters(drafts: dict[str, Draft], pal, chosen: dict[str, str]) -> dict[str, str]:
    """用途の色 → 升目の文字。パレットのファイルに書いた順に割り当てる。"""
    letters = {CONTOUR: CONTOUR_CHAR, **chosen}
    for colour, letter in chosen.items():
        if len(letter) != 1 or letter in (BACKGROUND, "#") or letter.isspace():
            raise GridError(f"CHARS: {colour!r} の文字 {letter!r} は使えない")
    if len(set(letters.values())) != len(letters):
        raise GridError("CHARS: 同じ文字を 2 つの色に使っている（'o' は contour）")
    used = set().union(*(d.colours() for d in drafts.values()))
    free = iter([c for c in LETTERS if c not in letters.values()])
    for name in pal.uses:
        if name in used and name not in letters:
            letter = next(free, None)
            if letter is None:
                raise GridError("升目の文字が足りない（色が多すぎる）")
            letters[name] = letter
    return letters


def grid_text(d: Draft, type_: str, letters: dict[str, str], source: str) -> str:
    entries = [f"{letter}={name}" for name, letter in letters.items() if name in d.colours()]
    lines = [f"# source: {source}（下描き）", f"# type: {type_}", f"# size: {d.width}x{d.height}",
             "# light: upper-left", "# bg: transparent"]
    lines += [f"# map: {' '.join(entries[i:i + 4])}" for i in range(0, len(entries), 4)] or ["# map:"]
    lines += ["".join(BACKGROUND if c is None else letters[c] for c in row) for row in d.cells]
    return "\n".join(lines) + "\n"


def picture(d: Draft, pal) -> Image.Image:
    image = Image.new("RGBA", (d.width, d.height))
    for y, row in enumerate(d.cells):
        for x, colour in enumerate(row):
            if colour is not None:
                rgb = hex_to_rgb(colour) if is_literal(colour) else pal.rgb(colour)
                image.putpixel((x, y), (*rgb, 255))
    return image


def load_script(path: Path):
    """下描きのファイルを新しく読み込み、(TYPE, CHARS, drafts() の結果) を返す。"""
    if not path.is_file():
        raise GridError(f"{path}: ファイルがありません")
    spec = importlib.util.spec_from_file_location("draft_script", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name in ("TYPE", "drafts"):
        if not hasattr(module, name):
            raise GridError(f"{path}: {name} がありません")
    drafts = module.drafts()
    if not drafts:
        raise GridError(f"{path}: drafts() が何も返しません")
    return module.TYPE, dict(getattr(module, "CHARS", {})), drafts


def check_colours(name: str, d: Draft, type_: str, pal) -> list[str]:
    """使えない用途の色で止める。'#rrggbb' の一覧を返す。"""
    allowed = pal.allowed(type_)
    unknown = sorted(c for c in d.colours() if not is_literal(c) and c not in allowed)
    if unknown:
        raise GridError(f"{name}: 型 {type_} で使える用途の色でない: {', '.join(unknown)}")
    return sorted(c for c in d.colours() if is_literal(c))


def output_paths(names, out: Path, scale: int) -> dict[str, tuple[Path, Path, Path]]:
    """名前 → (等倍 PNG, 拡大 PNG, 升目)。書き出し先の外に出る名前と、同じファイルになる名前で止める。"""
    paths = {n: (out / f"{n}.png", out / f"{n}_x{scale}.png", out / f"{n}.txt") for n in names}
    owner: dict[Path, str] = {}
    for name, files in paths.items():
        for path in files:
            real = path.resolve()  # リンクの先まで見る
            if real.parent != out:
                raise GridError(f"{name}: 書き出し先の外（{real}）になる。名前に / や .. を使わない")
            if real in owner:
                raise GridError(f"{owner[real]} と {name} が同じファイル（{real.name}）になる")
            owner[real] = name
    return paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("script", type=Path, help="下描きのファイル（TYPE と drafts() を持つ Python）")
    parser.add_argument("--only", default="", help="名前にこの文字列を含む絵だけを出す")
    parser.add_argument("--scale", type=int, default=8, help="見るための拡大の倍率（既定 8）")
    parser.add_argument("-o", "--out", type=Path, default=OUTPUT_DIR, help="書き出し先（既定 build/draft。assets/ の下は不可）")
    args = parser.parse_args(argv)
    if args.scale < 1:
        raise SystemExit("error: --scale must be 1 or greater")

    try:
        out = args.out.resolve()
        if out.is_relative_to(ASSET_DIR):
            raise GridError("assets/ には書かない。気に入った升目を、build/draft/ から手で写す")
        type_, chars, drafts = load_script(args.script)
        again = load_script(args.script)[2]
        changed = sorted(drafts.keys() ^ again.keys())
        changed += [n for n in drafts if n in again and drafts[n].cells != again[n].cells]
        if changed:
            raise GridError(f"描くたびに変わる: {', '.join(changed)}（乱数の種を固定する）")
        pal = palette_mod.load()
        if type_ not in palette_mod.type_names():
            raise GridError(f"型 {type_!r} は未定義です（types/{type_}/ がありません）")
        literals = {name: check_colours(name, d, type_, pal) for name, d in drafts.items()}
        letters = assign_letters(drafts, pal, chars)
        paths = output_paths(drafts, out, args.scale)
        out.mkdir(parents=True, exist_ok=True)
        for name, d in drafts.items():
            if args.only not in name:
                continue
            small, big, grid = paths[name]
            image = picture(d, pal)
            image.save(small)
            image.resize((d.width * args.scale, d.height * args.scale), Image.NEAREST).save(big)
            if literals[name]:
                grid.unlink(missing_ok=True)  # 色が決まる前の古い升目を残さない
                print(f"ok   {name} -> {display(big)}（升目なし。用途の色でない色: {', '.join(literals[name])}）")
            else:
                grid.write_text(grid_text(d, type_, letters, args.script.name), encoding="utf-8")
                print(f"ok   {name} -> {display(big)}  {display(grid)}  {d.width}x{d.height}  {len(d.colours())} colours")
    except GridError as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    # 下描きのファイルは `from draft import Draft` で読むので、__main__ でなくモジュールの方を動かす
    from draft import main as module_main

    raise SystemExit(module_main())
