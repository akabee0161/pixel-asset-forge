# 戦わない人と横から見た背景 実装計画（PR 4）

作成: 2026-12-31。**このファイルは作成時点のログ**。

**仕様:** `docs/2026-12-30-backport-from-games-spec.md` の「PR 4: 戦わない人と、横から見た背景」。決まったことと印（【依】【私】）はそちらが正。
**ブランチ:** `feat/still-people-and-scene`（PR 3 のマージ後の `main` `4a53fdf` から）
**元:** 釣りの旅の写し（`2f52aa5`）

## 作業

1. **人のシートと確認（テストが先）** — `test_sheet`・`test_sheet_gif`・`test_height_check`・`test_unit_rules` を写し、落ちるのを見てから、`sheet.py`・`sheet_gif.py`・`unit_config.py`・`height_check.py`・`unit_rules.py` を写す。
   この 5 本は、forge との違いがこの機能だけだと差分で確かめた。説明の中のゲームの人の名前だけを直す
2. **`types/unit/SPEC.md`** — 「正面だけのユニット」「歩くが戦わない人」。見本の絵は足さない
3. **`scene` 型** — `types/scene/SPEC.md`、見本 5 点（`sand_top`・`sand_body`・`eelgrass`・`round_rock_a`・`far_beach`）とその色。絵は 1 画素も変えない。釣りの場所ごとの決まりは入れない
4. **文書** — `docs/guide.md`・`CLAUDE.md`・`docs/HANDOFF.md`・`HANDOVER.md`・README（日英）

横から見た画面を組む道具は、仕様に無いので作らない。つながる部品は `tilemap.py --type scene --repeat` で見る。

## 確かめ方

仕様 7 節のとおり。絵は写すだけなので、見せる所は無い。
