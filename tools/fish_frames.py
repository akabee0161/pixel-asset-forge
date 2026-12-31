"""魚の道具が共通で使う決まり: 絵の大きさ・コマの数と長さ・コマの名前。

ゲームで大きさやコマの長さを変えるときは、ここだけを直す（検査・シート・ページが同じ表を読む）。

組んだコマは assets/fish/<魚の ID>/<魚の ID>_<コマ>.txt（コマは c1〜c4・o1〜o4 か、c1〜c12・o1〜o12。tools/fish_compose.py が書く）。
1 匹 1 枚の止まった絵として扱う道具（影の検査・見せるページ）は、止まった 1 コマ c3 をその魚として読む。
1 枚だけの魚（assets/fish/<魚の ID>.txt）は、今までどおりファイルの名前がその魚の ID。
"""
from __future__ import annotations

import re
from pathlib import Path

from gridfile import GridError, find_grids

# 使ってよい大きさ（types/fish/SPEC.md「確定している規約」）。並びの先頭が標準の大きさ
REGULAR_SIZES = ((32, 16), (24, 24))  # 普通の魚。縦に長ければ 24x24
BIG_SIZES = ((48, 24),)               # 大物（魚の表の big）
LEGEND_SIZES = ((80, 40),)            # 特別に大きいもの（魚の表の legend）
FRAME_SIZES = REGULAR_SIZES + BIG_SIZES + LEGEND_SIZES

FRAME_MS = {4: 120, 12: 150}  # コマの数 → 1 コマの長さ（ミリ秒）。ゲームの側も同じ値で再生する

STILL = "c3"  # 止まった 1 コマ（口を閉じる 3 コマめ。4 コマの魚も 12 コマの魚も同じ）
_FRAME = re.compile(r"^(?P<id>.+)_[co](?:[1-9]|1[0-2])$")


def sizes_text(sizes=FRAME_SIZES) -> str:
    """大きさの並びを、人に見せる文にする（32x16・24x24・…）。"""
    return "・".join(f"{width}x{height}" for width, height in sizes)


def _frame_of(path: Path) -> re.Match | None:
    """自分の魚のフォルダに入ったコマなら、その一致。"""
    match = _FRAME.match(path.stem)
    return match if match and match["id"] == path.parent.name else None


def fish_id(path: Path) -> str:
    """ファイルの魚の ID。コマならフォルダの名前、1 枚だけの魚ならファイルの名前。"""
    match = _frame_of(path)
    return match["id"] if match else path.stem


def is_still(path: Path) -> bool:
    """止まった 1 枚として読むファイルか（コマなら c3 だけ、1 枚だけの魚はそのまま）。"""
    return _frame_of(path) is None or path.stem.endswith(f"_{STILL}")


def still_of(path: Path) -> Path:
    """名前で渡されたファイルの、止まった 1 枚。コマなら同じ魚の c3（無ければ GridError）、1 枚だけの魚はそのまま。"""
    match = _frame_of(path)
    if match is None:
        return path
    still = path.with_name(f"{match['id']}_{STILL}{path.suffix}")
    if not still.is_file():
        raise GridError(f"止まった 1 コマ {STILL} が無い魚: {match['id']}（{path}）")
    return still


def still_paths(root: Path) -> list[Path]:
    """root の下の、魚ごとの止まった 1 枚。コマがあるのに c3 が無い魚があれば GridError（黙って外さない）。"""
    paths = find_grids(root)
    framed = {fish_id(path) for path in paths if _frame_of(path)}
    stills = {fish_id(path) for path in paths if _frame_of(path) and is_still(path)}
    missing = sorted(framed - stills)
    if missing:
        raise GridError(f"止まった 1 コマ {STILL} が無い魚: {', '.join(missing)}（{root}）")
    return [path for path in paths if is_still(path)]
