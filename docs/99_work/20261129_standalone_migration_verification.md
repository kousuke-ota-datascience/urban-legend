# urban-legend 独立移行の検証記録

対象は [Notion の移行チケット](https://app.notion.com/p/421e5855be3981afa172e9ded6aef5aa)。
作業ブランチは `migration/standalone-workflows`。GitHub の
`urban-legend/main` は確認時点で `7106d70967d14205e7a66c289e6ee26db8ea8ce3`。
新リポジトリの push URL は `git@github.com:kousuke-ota-datascience/urban-legend.git`。

## コピーと再現

旧 Git の `39bb00b9f3af87abe72d5b0904c9021d1e4d0791` にある
`workspace/articles/f8fe59b49c2e1e` の subtree と新 Git の基点 tree は
ともに `497b385c7bd9ae094fdd5559a1197b99bb0c4487`。既存 canonical 81 JSON、
Review 351 JSON を保全した。旧 Git および本番 Notion への書き込みは0件。

独立クローンの初回テストは94件 PASS。素の `uv run python` では
`jsonschema` が欠けることと、テスト手順に旧作業ディレクトリと
独立リポジトリに存在しない CI への参照が残ることを確認した。
使用した依存と起動場所を [テスト手順](../../tests/README.md) に記録した。

既存 Notion control plane から `Entry_ID`、`成果物`、`Status`、
`最新レビュー版`、`post-commitSHA` を読み取り、独立クローンで
`load_entry_git_state`、`load_entry_review_state`、`_relations`、
`reconcile` と Workflow 00 の `classify_entry_state` を実行した。
変更前の `0001`、`0081`、`0356` では Workflow 00 が
`UNSAFE_REVIEW_TARGET_RELATION`、Workflow 90 が
`unsafe_controlplane_sha_relation:*:missing` で停止した。
`0002` は `NEW` / `NOOP` だった。
[既存 Notion control plane](https://app.notion.com/p/3dee5855be3980b8930cd2cf69eaf35d)

## SHA 照合の根拠

[移行時の照合データ](../../src/status_management/standalone_import.json) は、
旧 Git の `git log -1 <旧基点> -- <旧成果物パス>` が返す更新コミットと、
その `git rev-parse <commit>:<旧成果物パス>` が返す blob を記録する。
全81成果物について、新 Git の移行コミットの同じ成果物と blob 一致を確認した。
最新 Review は `target.artifact_path` の旧・新ルート表記を同一成果物へ解決し、
`target.commit_sha` 上の blob と記録された `target.blob_sha` の一致を確認した。
旧履歴の更新コミットを対象とする73件と、`git merge-base --is-ancestor`
でそれ以前の版と確認した8件があった。実行時の検証に旧 Git は不要。

照合は SHA 解決が `missing` の場合だけ行われ、記録済みの成果物パス、
対象 SHA、Review blob、移行コミット上の blob、新 Git 内の履歴を検査する。
同じ内容に戻す後続コミットでも Review は stale になる。対象版が一致するだけの
Notion checkpoint は保持する。再調査で canonical が更新された場合は通常どおり
`pre-SHA` と `post-SHA` が進み、旧 Review は stale になる。

## 現行 control plane の読み取り検証

| Entry | Notion の代表状態 | Workflow 00 | Workflow 90 |
|---|---|---|---|
| `0001` | 完了、Seq 7 | `COMPLETE`、3件 Pass | `NOOP` |
| `0081` | 分析が要修正、Seq 2 | `CORRECTION_REQUIRED`、分析 Moderate | `NOOP` |
| `0356` | 再レビュー待、Seq 3 | `REVIEW_READY`、3件 stale | `NOOP` |
| `0002` | 未 | `NEW` | `NOOP` |

これらの snapshot に対し connector 用の `reconcile_payload()` で明示イベントを
試した。 `0001` と `0356` の Review 開始では3成果物が `レビュー中`、
`0081` の分析修正開始と `0002` の初回調査開始では該当成果物が `調査中`
となる差分を確認した。いずれも Status の差分のみで、書き込みは実行していない。

既存27 Entry の read-only 照合では24件が `NOOP`、3件が停止した。

- `0179` と `0198` は各3行の `post-commitSHA` が旧
  `origin/workflow/0179` と `origin/workflow/0198` の後続版を参照する。
  旧履歴内の祖先関係を確認し、6件すべての blob が移行済み版と異なることを確認した。
  `0179` は移行済み Seq 5 と旧作業ブランチ Seq 13、
  `0198` は移行済み Seq 4 と旧作業ブランチ Seq 7 に分かれている。
  旧作業ブランチの最新 Review は各3点とも Pass で、6件の Notion checkpoint と
  対象 commit SHA が一致する。
  `unsafe_controlplane_sha_relation:*:missing` で停止し、更新計画は空だった。
  後続版を引き継ぐ場合は該当する旧ブランチの canonical と Review の差分を調べ、
  移行対象を個別に確定した上で、既存行の状態・Seq・SHA の退避、更新直前の照合、
  更新後の再読込と復旧手順を用意する必要がある。
- `0003` は移行時点で `Review_0003_00_002.json` の Finding ID
  `F00-001` が Schema の `^F[0-9]{3,}$` に不適合だった。
  既存の `REVIEW_HISTORY_INVALID` と Workflow 90 の更新拒否を維持した。
- `0005`、`0225` は既存 canonical の検証結果が `PARTIAL / VALIDATION_FAIL`。
  Workflow 90 は両方とも `NOOP`。

回帰テストでは、旧 SHA のままの完了維持、次の canonical 更新による SHA の前進と
再レビュー待への遷移、異なるパス・未知の SHA・Review blob 不一致の拒否を確認した。

## 残る受入・切替条件

- `0002` の隔離 E2E は `BLOCKED / MAX_REVIEW_CYCLES`。Seq 5 の
  Verdict は 00 / 10 / 20 の順に Moderate / Minor / Moderate。
  Review commit は `b845eda`。Seq 1〜5 の Review 15件の対象 blob、
  最新 Review と canonical の一致、隔離 control plane の3行が
  `要修正 / Seq 5` であることを再確認した。決定論的 validation は PASS。
  受入条件で求められる Workflow 00 の最終 PASS は未達。
- 初回検証時は本番 Notion を connector で読み取り、隔離 E2E の同期にはテストデータを使用した。
  認証設定後、対話 Bash から Workflow 90 と同じ Notion API アダプターで本番の
  `0001` を読み取れた。00 / 10 / 20 はすべて `完了 / Seq 7`。
  読み取りで得た行を使った同期判定は `NOOP`、更新件数は0。書き込み権限の実動作は未検証。

## 0179 と 0198 の後続版の移管

旧 `workflow/0179` の `5c583a3f3718a4718a3cc9bd0dacc9eb4cca8521` と
旧 `workflow/0198` の `093d09d4b5b2f9904e5dc01a74af34390d133974` から、
canonical 6件と追加 Review 33件を `migration/standalone-workflows` の
`bd7c0fb452bffd8f400cb9c8e67222470a83869f` に取り込んだ。既存 Review はすべて保全し、
追加 Review 33件のスキーマ、旧履歴上の対象コミットの祖先関係、対象 blob を検証した。
旧ブランチと移管後の39ファイルは blob が一致した。

新しい照合情報は対象6成果物に限定した。元の移管版と途中版の Review は、
確認済みの旧履歴に沿って stale として扱う。照合は後続版の移管コミットを
参照するため、GitHub へ取り込む際は `bd7c0fb` を履歴に含める。

本番 Notion API の読み取り結果は、`0179` が3行とも `完了 / Seq 13`、
`0198` が3行とも `完了 / Seq 7`。どちらも最新 Review の対象 SHA と Notion の
checkpoint が一致し、Workflow 00 の状態判定は `COMPLETE`、Workflow 90 の
同期判定は `NOOP`。対照の `0001` も `COMPLETE / NOOP`。本番 Notion の更新は0件。
両 Entry の決定論的 validation と回帰テスト96件が PASS。

## 既存 0001 による実 Codex CLI の再現試験

`e26eb71` から切り出した隔離ブランチ `e2e/standalone-0001-replay` で、
旧 Review Seq 6 が対象にした3つの canonical blob と `要修正 / Seq 6` を再現した。
開始判定は `CORRECTION_REQUIRED`。実 Creator に過去の確定済み修正を適用させ、
3成果物の bytes が既存 Seq 7 の承認済み版と一致することを確認した。
この試験の Creator は資料の新規調査を行わず、Git と Notion HTTP 境界は隔離した。

Creator セッションは `01a2299f-7b5d-74a3-9410-cc11616191f9`。
Reviewer は別の空の一時 Git リポジトリで新規セッション
`01a229a0-d9a7-7d23-b135-996e000ae933` を起動した。Reviewer には新たな凍結版を渡し、
過去の Pass 判定は渡していない。Reviewer の tool call はウェブ閲覧で、シェル操作は0件。
新規 Review Seq 7 の3 JSON を `fad0db6fb8e92cfacad51d3a46f26e4c17e38e17` に保存し、
各 Review target の commit / blob と、隔離 control plane の `post-SHA` / `Seq 7` を照合した。

決定論的 validation は PASS。新規の意味論 Review は3成果物すべて Moderate で、
隔離 control plane は全行 `要修正 / Seq 7` に収束した。再同期は更新0件だった。
初期報道候補の扱い、要約での根拠の保持、Version Scope と分類根拠などに新しい Finding が残った。
追加の研究・修正に進む手前で試験用の制限が停止させたため、オーケストレータの終了は
`ERROR / CREATOR_RUN_ERROR:RuntimeError`（`HISTORICAL_REPLAY_REQUIRES_ADDITIONAL_SEMANTIC_WORK`）。
`final PASS` は未取得。本番 Git と Notion の更新は0件。

## 0002 の隔離 E2E 続行

`e2e/standalone-0002` の Seq 5 から再開し、移管候補 `e26eb71` を
隔離ブランチに取り込んだ。開始時の決定論的 validation は PASS、状態は
`CORRECTION_REQUIRED`。Git の push 先はローカル bare repository、Workflow 90 は
隔離した Notion HTTP 境界を使用。既存 Seq 1〜5 を保持した。

- Seq 6 (`17dccb6`) は Moderate / Moderate / Moderate。和賀と石橋町に共通する
  要素と、各例に固有の発動条件を区別するよう指摘された。初回 Reviewer 応答は
  JSON 構文検査で拒否され、別セッションの応答を保存した。
- Seq 7 (`6ff74b5`) は Moderate / Minor / Moderate。比較資料にした後年の再話と
  Version Scope 内の分類根拠の混同などが指摘された。
- Seq 8 (`08c79c4`) は Moderate / Moderate / Moderate。比較異伝が共有版の構造要約に
  混ざっていたこと、各異伝の全体と共有部分の境界が分析上曖昧だったことなどが指摘された。
- Creator は `01a229bc-0d35-7f42-b2a4-6444cc172922` を再開して各修正を行い、
  `00`・`10`・`20` を個別にコミットした。Reviewer は凍結版ごとに新規起動した。

2026-12-05 の再確認では、Seq 9 の3回の Reviewer 応答はいずれも保存可能な JSON に
ならなかった。最後の Reviewer セッションは12月1日19:36 JSTに終了した。
最後に保存を確認した Review は Seq 8（`08c79c4`）。Seq 9 用の修正は
`5926e1f`・`129b97e`・`710c537` までコミット済みだった。
再確認時点では `/tmp` に置いた隔離クローン・ローカル bare リポジトリ・実行ログを参照できず、
それらのコミットは移管用リポジトリにも存在しなかった。Codex のセッションログは参照できる。
Workflow 00 の終了出力と `final PASS` は未確認。修正データの復元可能性は未検証。

### セッションログからの復元と再試験

Seq 9 の3回の Reviewer セッションログから、同一の凍結入力3件を復元した。
復元した JSON の内容は決定論的検証に PASS した。再シリアライズ後の blob は
元の Git blob と異なるため、元の SHA と Review Seq は証跡に保存し、独立した
ローカル候補の新しい Git 履歴を作成した。復元資料、失敗応答、候補リポジトリ、
同期ログはワークスペース内の `.urban-legend-e2e/0002-recovery/` に保存した。

実 Creator は、未保存応答から回収した3件を確認し、出典・内容・分析を
`3ba59bf`、`6b6a371`、`0c55e32` に確定した。決定論的検証は PASS。
候補ブランチは `e2e/standalone-0002-recovery`。Workflow 90 の隔離同期で
3行が `レビュー中` となり、元の Creator と別セッションで Reviewer を起動した。
今回の隔離実行は1 Review cycle に限定し、CLI 呼び出しに20分の上限を付けた。
移管ブランチの Workflow 定義と本番の判定条件をそのまま使用した。

新規 Reviewer `01a24567-2cbe-7582-9f1c-efb1e29c3780` の Review 3件を
`f76bd14dce8f8cffc77a937b780999d790ef3321` に保存した。復元候補での Seq 1 は
00 / 10 / 20 の順に Moderate / Minor / Moderate。隔離 control plane は
3行とも `要修正 / Seq 1` となり、Review target と commit / blob が一致した。
決定論的 validation は PASS、再同期は更新0件。Workflow 00 は隔離実行の1 cycle
上限に達して `BLOCKED / MAX_REVIEW_CYCLES` で終了した。AC-04 は未達。
