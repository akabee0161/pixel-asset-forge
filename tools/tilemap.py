#!/usr/bin/env python3
"""Lay tiles out next to each other, because one tile on its own hides things.

    tools/tilemap.py                          # every tile asset, repeated 3x3
    tools/tilemap.py --repeat river_v --grid 4x4
    tools/tilemap.py --layout layouts/example.txt
    tools/tilemap.py --layout layouts/outdoor.txt --stand layouts/stand/outdoor.txt
                                              # 地面の上に、マスからはみ出す物と人を立てる
    tools/tilemap.py --type item --repeat chest   # assets/item の絵で（既定は tile）
    tools/tilemap.py --unplaced               # どのレイアウトにも置かれていないタイル（CLAUDE.md: 全点をレイアウトに置く）

A layout file is whitespace-separated tile names, one map row per line. `.`
leaves a cell empty, and `a+b` stacks b over a in one cell. `a+b@nw` places only
the nw quarter of b (nw, ne, sw, se: 8x8 of a 16px tile) where it is in the tile,
which is how the edge tiles of a terrain are cut. Lines starting with `#` are comments.

    plain  plain  river_v   plain
    plain  plain  bridge_h  plain
    plain  plain  river_ne  river_h
    plain  dirt+fringe_h@nw+fringe_h@ne  plain  plain

A stand table puts pictures that reach out of their cell (trees, houses) and
people on the ground: one per line, `<type>/<name> <column> <row> [<width>]`. The
column and row are the south-west cell of the root, counted from 0 in layout
cells; the width is the root's, in cells (default 1). The middle of the picture
goes to the middle of the root. A `stand` picture has its fifth row from the
bottom on the root's foot, so its last 4 rows (a shadow, a doorstep) reach below
it; any other type stands with its last row there. Everything is drawn from the
back (north) to the front, and in the order of the table within a row.

    stand/tree_0           2  5  2
    unit/roran/down_base   6  7  2

This exists because the first river tile looked correct on its own and drew a
dark band across every seam once it was stacked. `validate.py` and
`check_colors.py` both pass that tile, and so does looking at its `_x8.png`.

There is no automatic seam check here. One was written and measured against
`tests/fixtures/river_v_seam_bug.txt`, and it could not tell that tile apart
from the castle quadrants and river bends, which change sharply at their edges
because they are not meant to repeat. See
`docs/2026-09-19-tiling-tools-spec.md`. Look at the picture instead.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import NamedTuple

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gridfile import REPO_ROOT, GridError, check, display, find_grids, load_palette, parse

from render import to_image

ASSET_DIR = REPO_ROOT / "assets"
TILE_DIR = ASSET_DIR / "tile"
OUTPUT_DIR = REPO_ROOT / "build" / "tilemap"
LAYOUT_DIR = REPO_ROOT / "layouts"
BELOW_FOOT = 4  # stand 型の絵は、下の 4 行が根元のマスの下へ出る（types/stand/SPEC.md）
QUARTERS = {"nw": (0, 0), "ne": (1, 0), "sw": (0, 1), "se": (1, 1)}


def tile_dir_of(type_: str) -> Path:
    """その型のタイルの置き場所（assets/<型>）。"""
    path = ASSET_DIR / type_
    if not path.is_dir():
        raise SystemExit(f"error: no asset directory for type {type_!r}: {display(path)}")
    return path


def tile_names(tile_dir: Path) -> list[str]:
    """tile_dir のタイルの名前。load_tile が探すのと同じ、相対パス（拡張子なし。入れ子なら set/rock_nw）。"""
    return [p.relative_to(tile_dir).with_suffix("").as_posix() for p in find_grids(tile_dir)]


def cell_layers(cell: str) -> list[tuple[str, str | None]]:
    """レイアウトの 1 マスに重ねる (タイルの名前, 4 分の 1 の指定) を奥から手前へ。

    ``a+b`` は b が手前。``b@nw`` は b の左上の 4 分の 1 だけを置く。指定が無ければ全体（None）。"""
    layers: list[tuple[str, str | None]] = []
    for part in cell.split("+"):
        name, at, quarter = part.partition("@")
        if not name or (at and quarter not in QUARTERS):
            raise GridError(f"cell {cell!r}: {part!r} is not 'tile' or 'tile@{{{'|'.join(QUARTERS)}}}'")
        layers.append((name, quarter if at else None))
    return layers


def quarter_of(image: Image.Image, quarter: str | None, name: str) -> tuple[Image.Image, tuple[int, int]]:
    """(置く絵, タイルの中の左上の位置)。"""
    if quarter is None:
        return image, (0, 0)
    if image.width % 2 or image.height % 2:
        raise GridError(f"{name}@{quarter}: {image.width}x{image.height} cannot be cut into quarters")
    column, row = QUARTERS[quarter]
    w, h = image.width // 2, image.height // 2
    left, top = column * w, row * h
    return image.crop((left, top, left + w, top + h)), (left, top)


def load_tile(name: str | Path, palette, tile_dir: Path = TILE_DIR) -> Image.Image:
    path = name if isinstance(name, Path) else tile_dir / f"{name}.txt"
    grid = parse(path)
    errors = check(grid, palette)
    if errors:
        raise GridError(f"{display(path)}: {errors[0]}")
    return to_image(grid, palette)


class Stand(NamedTuple):
    """地面の上に立てる絵。name は '<型>/<名前>'、column・row は根元の左下のマス、width は根元のマスの数。"""

    name: str
    column: int
    row: int
    width: int = 1


def read_stands(path: Path) -> list[Stand]:
    """立てる物の表を、書いた順に読む。"""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise GridError(f"{path}: cannot read: {exc}") from None
    except UnicodeDecodeError as exc:
        raise GridError(f"{path}: not UTF-8: {exc}") from None
    stands = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        name, *numbers = line.split()
        if "/" not in name or len(numbers) not in (2, 3) or not all(n.isdecimal() for n in numbers):
            raise GridError(f"{path}:{lineno}: {line.strip()!r} is not '<type>/<name> <column> <row> [<width>]'")
        stand = Stand(name, *map(int, numbers))
        if stand.width < 1:
            raise GridError(f"{path}:{lineno}: the root must be at least 1 cell wide")
        stands.append(stand)
    return stands


def draw_stands(canvas: Image.Image, stands: list[Stand], palette, cell_w: int, cell_h: int) -> None:
    """canvas に、足もとの奥から順に重ねる。地図の外に出た所は切れる。"""
    for stand in sorted(stands, key=lambda s: s.row):  # 並べ替えは安定。同じ行は表の順
        if (stand.column + stand.width) * cell_w > canvas.width or (stand.row + 1) * cell_h > canvas.height:
            raise GridError(f"{stand.name}: the root at column {stand.column}, row {stand.row} is outside the map")
        image = load_tile(stand.name, palette, ASSET_DIR).convert("RGBA")
        is_stand = stand.name.startswith("stand/")
        if is_stand and image.width % 2:
            raise GridError(f"{stand.name}: the width of a stand must be even, got {image.width}")
        left = (2 * stand.column + stand.width) * cell_w // 2 - image.width // 2
        top = (stand.row + 1) * cell_h + (BELOW_FOOT if is_stand else 0) - image.height
        layer = Image.new("RGBA", canvas.size)
        layer.paste(image, (left, top))
        canvas.alpha_composite(layer)


def compose(
    layout: list[list[str | None]], palette, scale: int, tile_dir: Path = TILE_DIR, stands: list[Stand] = ()
) -> Image.Image:
    cells = {cell: cell_layers(cell) for row in layout for cell in row if cell}
    images = {name: load_tile(name, palette, tile_dir).convert("RGBA") for layers in cells.values() for name, _ in layers}
    if not images:
        raise GridError("layout has no tiles in it")
    cell_w = max(image.width for image in images.values())
    cell_h = max(image.height for image in images.values())
    canvas = Image.new("RGBA", (len(layout[0]) * cell_w, len(layout) * cell_h))
    for y, row in enumerate(layout):
        for x, cell in enumerate(row):
            for name, quarter in cells[cell] if cell else ():
                piece, (left, top) = quarter_of(images[name], quarter, name)
                canvas.alpha_composite(piece, (x * cell_w + left, y * cell_h + top))
    draw_stands(canvas, stands, palette, cell_w, cell_h)
    if scale != 1:
        canvas = canvas.resize((canvas.width * scale, canvas.height * scale), Image.NEAREST)
    return canvas


def read_layout(path: Path) -> list[list[str | None]]:
    rows: list[list[str | None]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        rows.append([None if cell == "." else cell for cell in line.split()])
    if not rows:
        raise SystemExit(f"error: {path} has no layout rows")
    width = len(rows[0])
    for index, row in enumerate(rows):
        if len(row) != width:
            raise SystemExit(f"error: {path}: row {index} has {len(row)} cells, expected {width}")
    return rows


def unplaced(tile_dir: Path, layout_dir: Path) -> list[str]:
    """どのレイアウト（layout_dir/*.txt）にも置かれていないタイルの名前（名前順）。

    立てる物の表（layout_dir/stand/*.txt）に置いた物も数える（stand 型は、この表だけを見る）。重ねたタイル（``a+b``）も、4 分の 1 だけ置いたタイル（``b@nw``）も、置かれているとみなす。
    layout_dir が無いときは止める（全部を「置かれていない」と言わない）。"""
    if not layout_dir.is_dir():
        raise SystemExit(f"error: no layout directory: {layout_dir}")
    # stand はマップのマスには敷かない。マップにある同じ名前（tree）は、地面のタイルの方
    layouts = [] if tile_dir.name == "stand" else sorted(layout_dir.glob("*.txt"))
    placed = {name for path in layouts for row in read_layout(path) for cell in row if cell for name, _ in cell_layers(cell)}
    prefix = f"{tile_dir.name}/"
    placed |= {stand.name.removeprefix(prefix) for path in sorted((layout_dir / "stand").glob("*.txt"))
               for stand in read_stands(path) if stand.name.startswith(prefix)}
    return sorted(name for name in tile_names(tile_dir) if name not in placed)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--type", default="tile", help="タイルの型。assets/<型> を読む (default: tile)")
    parser.add_argument("--repeat", help="tile name to lay out on its own")
    parser.add_argument("--layout", type=Path, help="layout file")
    parser.add_argument("--stand", type=Path, help="table of pictures to stand on the --layout map")
    parser.add_argument("--grid", default="3x3", help="columns x rows for --repeat (default: 3x3)")
    parser.add_argument("--scale", type=int, default=4, help="enlargement factor (default: 4)")
    parser.add_argument("-o", "--outdir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--unplaced", action="store_true", help="どのレイアウトにも置かれていないタイルを出す（あれば終了コード 1）")
    args = parser.parse_args(argv)

    if args.repeat and args.layout:
        raise SystemExit("error: use --repeat or --layout, not both")
    if args.stand and not args.layout:
        raise SystemExit("error: --stand needs --layout")
    tile_dir = tile_dir_of(args.type)
    if args.unplaced:
        if args.repeat or args.layout:
            raise SystemExit("error: use --unplaced on its own")
        try:
            names = unplaced(tile_dir, LAYOUT_DIR)
        except GridError as exc:
            print(f"FAIL {exc}", file=sys.stderr)
            return 2
        for name in names:
            print(f"unplaced {name}")
        print(f"\n{len(names)} tile(s) in no layout under {display(LAYOUT_DIR)}" if names else "every tile is in a layout")
        return 1 if names else 0
    if args.scale < 1:
        raise SystemExit("error: --scale must be 1 or greater")

    try:
        palette = load_palette()
    except GridError as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        return 2

    if args.layout:
        jobs = [(args.layout.stem, read_layout(args.layout))]
    else:
        try:
            columns, rows = (int(part) for part in args.grid.lower().split("x"))
        except ValueError:
            raise SystemExit(f"error: --grid {args.grid!r} is not 'CxR'") from None
        if columns < 1 or rows < 1:
            raise SystemExit("error: --grid must be positive")
        names = [args.repeat] if args.repeat else tile_names(tile_dir)
        jobs = [(name, [[name] * columns for _ in range(rows)]) for name in names]

    args.outdir.mkdir(parents=True, exist_ok=True)
    for name, layout in jobs:
        try:
            stands = read_stands(args.stand) if args.stand else []
            sheet = compose(layout, palette, args.scale, tile_dir, stands)
        except GridError as exc:
            print(f"FAIL {exc}", file=sys.stderr)
            return 1
        destination = args.outdir / f"{name}_tiled.png"
        destination.parent.mkdir(parents=True, exist_ok=True)  # 入れ子のタイル（set/rock_nw）
        sheet.save(destination)
        print(f"ok   {name} -> {display(destination)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
