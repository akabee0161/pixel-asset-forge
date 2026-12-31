# 下描きの道具と creature 型 実装計画（PR 2）

作成: 2026-12-30。**このファイルは作成時点のログ**。

**仕様:** `docs/2026-12-30-backport-from-games-spec.md` の「PR 2: 下描きの道具と、大きめのキャラの型」。決まったことと印（【依】【私】）はそちらが正。
**ブランチ:** `feat/draft-and-creature`（PR 1 のマージ後の `main` `45092b5` から）
**元:** ちびドラゴン `tools/art/`（`072b53e`）の `pixel.py`・`kit.py` の `shift`・`dots`、絵は `draw_dragon.py`・`draw_storm.py`

## 作業

### 1. `tools/draft.py`（テストが先）

- 下描きのファイル（Python）は `TYPE` と `drafts()`（名前 → `Draft`）を持つ。`tools/draft.py drafts/dragon.py` で `build/draft/<名前>.txt`・`.png`・`_x8.png` を出す
- `Draft(幅, 高さ)`。`with d.layer() as l:` で 1 層を描き、抜けるときに縮めて輪郭を付け、手前に重ねる。図形は `ellipse`・`polygon`・`line`（どれも `mirror=True` で左右対称）
- 輪郭は `contour`。層ごとに `outline=None`（付けない）か、別の色の名前にできる（PR 3 の `stand` は黒い輪郭を使わないので、そこで要る）
- `d.dot(x, y, 色, mirror=)` は縮めた後の 1 画素。`d.shift(dx, dy)` は絵をずらす
- 色は、その型で使える用途の色の名前。`#rrggbb` が 1 つでも混じる絵は PNG だけを出し、前に書いた升目が残っていれば消す
- 升目の文字は、1 つの下描きのファイルの全部の絵で揃える（コマを並べて読めるように）。`CHARS` で決められる
- 下描きのファイルを 2 回読み直して描き、違えば止める（乱数の種の固定し忘れ）
- 書き出し先に `assets/` の下は指定できない

縮め方（1 マス 8×8 の多数決。透明が半分以下なら塗る。同数のときは左の列から先に出た色）は、ちびの `pixel.py` と画素まで同じにする。
確かめ方: ちびの 3 段階の主人公・ミミズク・大ワシを両方で描いて比べる（1 回だけの確認で、テストには入れない）。
結果: 44 枚すべて同じ。その後、左右対称の描き方だけ変えた。ちびは座標を裏返して描き直すので、図形の端の丸めで左右が 1 画素ずれることがある
（ミミズクで 37 画素）。forge は描いた画素をそのまま裏返す。主人公の絵はどちらでも同じになる。

### 2. `creature` 型と見本

- 種類 `creature`、色見本と `palette/uses/creature.json`（見本が使う分だけ）
- `assets/creature/dragon/front_1`〜`front_4`・`back`、`assets/creature/eagle_owl/front`
- `drafts/dragon.py`（先頭に「正は升目」）
- `types/creature/SPEC.md`

### 3. `unit` の部品の試し

ロランの正面の髪を下描きから作り、手で描いた物と並べる。**ロランの髪は差し替えない。** 効くと依頼者が見たら、`types/unit/SPEC.md` の手順に入れる。

結果（2026-12-31 依頼者）: 髪は合格。麦わら帽子（釣りの旅の部品と比べた）は「前が暗いのが無ければ合格」。山の楕円がつばの下へはみ出していたのが原因で、内側で終わらせて直した。

### 4. 止まる所

見本 3 種と `unit` の比べを Artifact のページで見せる。**OK が出るまで、升目・色・`drafts/` をコミットしない。**

### 5. 文書

`types/unit/SPEC.md`（結果しだい）・`types/item/SPEC.md`（下描きを最初の一手にする）・`docs/guide.md`・`CLAUDE.md`・`docs/HANDOFF.md`（未確定の行）・`HANDOVER.md`。README は型が増えるので日英とも直す。
