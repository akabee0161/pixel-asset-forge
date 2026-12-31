# pixel-asset-forge

ゲームのドット絵を、文字で書いたグリッドから作る道具です。1文字が1ピクセルで、同じ文字からはいつも同じ PNG ができます。絵を描くのは主に Claude Code で、人は依頼と見直しを受け持ちます。

*A toolkit that builds pixel art for games from plain-text grids, one character per pixel. → [English README](README.en.md)*

<img src="docs/images/field.png" width="400" alt="家と木と川のある草地に、人が立っているマップ"> <img src="docs/images/roran_walk.gif" alt="4方向に歩くキャラクター">

どちらも、このリポジトリの文字のグリッドから作った絵です。たとえば剣は、左の16行から右の絵になります。

<table><tr><td>

```
................
............ooo.
...........oijo.
..........oijko.
.........oijko..
........oijko...
....o..oijko....
...ohooijko.....
...ohhijko......
....owwko.......
....oswso.......
..oosoosso......
.orqo..oo.......
.oqto...........
..oo............
................
```

</td><td><img src="docs/images/sword.png" alt="剣のドット絵"></td></tr></table>

## できること

- **下描きする:** 楕円や多角形で描いた形を、輪郭の付いたドット絵のグリッドに落とす。そこから先はグリッドを直す
- **描く:** 顔・小物・地形・キャラクター・大きめの生き物・横から見た背景・魚のグリッドから PNG を作る
- **組む:** 地形をマップに並べて継ぎ目を確かめ、その上に木や家と人を立てて大きさと重なりを見る。キャラクターは体・髪・装備の部品を、魚は尾やひれの部品を重ねて、動くコマにする
- **調べる:** 大きさ、使ってよい色、隣り合う色の見分けやすさなどを機械で検査する
- **渡す:** 対応表に書いた絵だけを、ゲームのフォルダへまとめて書き出す

## 使い方

Python 3.14 と [uv](https://docs.astral.sh/uv/) を使います。

```bash
uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python tools/render.py assets/item/sword.txt   # build/item/ に剣の PNG ができる
.venv/bin/python tools/contact_sheet.py                  # 全部の絵を1枚に並べる
```

ゲームで使うときは、このリポジトリをゲームのリポジトリの中に丸ごとコピーし、そこでゲームの絵を足します。

## 開発における工夫など

- **文字で持つ:** git の差分の1行が絵の1行なので、どこを直したかが分かる。AI も1ピクセルずつ直せる
- **色は名前で使う:** 絵には「剣の刃（明）」のような用途の名前を書き、実際の色は1か所にだけ置く。そこを直せば、全部の絵に効く
- **機械と人で分ける:** 形式や色の違いは道具が調べ、絵として良いかは人が見て決める

## 開発

```bash
.venv/bin/python tools/validate.py              # 全部のグリッドの形式を調べる
.venv/bin/python -m unittest discover -s tests  # 道具のテスト
```

| 場所 | 中身 |
|---|---|
| `assets/` | 絵の元になるグリッド |
| `palette/` | 色と、用途の名前 |
| `types/` | 種類ごとの決まり（大きさ・構成）と、お手本 |
| `drafts/` | 下描きの見本 |
| `sheets/`・`sets/`・`layouts/` | コマ・物・マップの組み方 |
| `tools/`・`tests/` | 道具と、そのテスト |

できた PNG は `build/` に出ます（git には入れません）。

## 詳しい文書

- [手引き](docs/guide.md)：道具の一通りの使い方と、Claude への頼み方
- [`CLAUDE.md`](CLAUDE.md)：Claude が守る決まり
- [`ISSUES.md`](ISSUES.md)：まだ直していない課題

## ライセンスとクレジット

[MIT License](LICENSE) です。隣り合う色を見分ける検査の考え方としきい値は、[pixellint](https://github.com/Li-Mingshuang/pixellint)（MIT License）を元にしています。
