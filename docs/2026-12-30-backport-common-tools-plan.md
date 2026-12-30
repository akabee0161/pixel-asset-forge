# 共通の道具を forge へ戻す 実装計画（PR 1）

作成: 2026-12-30。**このファイルは作成時点のログ**。

**仕様:** `docs/2026-12-30-backport-from-games-spec.md` の「PR 1: 共通の道具」。決まったことと印（【依】【私】）はそちらが正。
**ブランチ:** `feat/backport-common-tools`（`main` の `a66a547` から）

## 元の確認

釣り `2f52aa5`・戦術 `916b562d`・海 `71c21cb`・ちび `072b53e` のあと、どの `main` も進んでいるが、
`pixel-asset-forge/`（ちびは `tools/art/`）には差が無い。上の commit から取り出して読む。

## 決まり

- テストを先に入れ、落ちるのを見てから道具を直す。テストは `assets/` を読まない
- 前からある絵の PNG を 1 画素も変えない。`check_colors.py` の全アセットの出力を 1 行も変えない
- ゲームの名前・パスを道具とテストに入れない（仕様へのリンクと、出どころの 1 行は除く）

## 作業

### 1. `tools/palette.py`

- `TYPES` を消し、`type_names(types_dir)` が `("common", types/ のフォルダ名…)` を返す
- `load(root, types_dir=TYPES_DIR)`。テストは一時フォルダの `types/` を渡す
- `palette/swatches/*.json`・`palette/uses/<型>/*.json` を、1 本のファイルの後に読む（釣りの写し）
- 重複は両方のファイル名を、エラー文は `palette/` からの相対パスを出す

### 2. `tools/check_colors.py`

- `load_touch_ok` と `--touch-ok`（釣りの写し）。forge には見分けなくてよい組が無いので、表のファイルは置かない（無ければ空）
- `OUTLINE_NAMES` を消し、`outline_swatches(pal)` が、種類 `outline` の用途の色が指す色見本を返す。
  `inspect` は輪郭の色見本を**必須の名前付き引数** `outline=` で受け取る（渡し忘れると、輪郭がゆるい基準で黙って通るため）
- 同じ定数を読んでいた `tools/probe_colors.py` も合わせる

### 3. `tools/tilemap.py`

- `--type`・`a+b`・保存先のフォルダ作り（海の写し）
- `a+b@nw`: 重ねる絵の 4 分の 1 だけを、同じ位置に置く。16px のタイルなら 8×8
- 引数なしの実行も、フォルダ分けしたタイルで落ちる（名前をファイル名だけにしていて、フォルダを忘れる）。写しにも残っているので、ここで直す

### 4. `tools/item_check.py`

- 正方形なら何 px でも見る。軸は `x+y=N-1`。行数・行の長さの検査は forge のものを残す（戦術の写しは落としている）
- `FRONT_FACING` を消し、`checks/item_not_symmetric.json`（名前 → 理由。理由は必須、無ければ空）から読む。`--not-symmetric` で差し替え

### 5. 文書

- `types/item/SPEC.md`: 「32px の役割アイコン」の節と解像度の行。ゲームのアイコンの名前と色の表は入れない
- `docs/guide.md`・`CLAUDE.md` のコマンド・`HANDOVER.md`。README は利用者に見える機能が増えないので直さない

## 確かめ方

仕様の 7 節「確かめ方」のとおり。作業前の出力（`render`・`sets`・`sheet`・`tilemap` の PNG と、`validate`・`check_colors`・`--unplaced` の文字）を取っておき、作業後と比べる。
