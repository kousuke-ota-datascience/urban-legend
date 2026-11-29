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
