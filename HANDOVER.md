# HANDOVER

## 進捗
作業: ゲームのドット絵のやり方を forge へ戻す
工程:
1. 戻すものと進め方を決める（完了）
2. 共通の道具（PR 1、#15 マージ済み）
3. 下描きの道具と大きめのキャラの型（PR 2、#16 マージ済み）
4. 地形: はみ出す物となじむ境目（PR 3、#17 マージ済み）
5. 戦わない人と横から見た背景（PR 4、#18 マージ済み）
6. 魚（PR 5） ← 今ここ
7. 写しの UPSTREAM.md に記録
段階: 実装と確認が済み、PR 5 のレビュー待ち
次にやること:
- PR 5 をマージする
- 釣り・戦術・海のゲームの写しの `UPSTREAM.md` に、どの PR で戻したか、戻さない理由を書く
- 手元の .venv が Python 3.12 なら、3.14 で作り直す

## 資料

- PR 5 の実装計画: `docs/2026-12-31-fish-plan.md`
- PR 4 の実装計画: `docs/2026-12-31-still-people-and-scene-plan.md`
- PR 3 の実装計画: `docs/2026-12-31-stand-and-terrain-plan.md`
- PR 2 の実装計画: `docs/2026-12-30-draft-and-creature-plan.md`
- PR 1 の実装計画: `docs/2026-12-30-backport-common-tools-plan.md`
- 全体計画と進め方: `docs/2026-12-30-backport-from-games-spec.md`（2026-12-30 依頼者が承認。新しい型 `creature`・`stand`・`scene`・`fish` もこの承認で確定）
