# 0. 位置付け

本書は、現行の本番Entry Pipelineを**既存canonical / Legacy / 過去Reviewから意味論的に隔離した状態で検証するE2E Test Protocol**の正本である。

本書は00→10→20→Reviewの業務ロジックを再実装しない。

- production orchestration: `0000_workflow_00_entry_pipeline.md`
- canonical生成・修正: `0000_workflow_10_each_lore_analysis.md`
- semantic Review: `0000_workflow_20_review.md`
- control plane同期: `0000_workflow_90_sync_controlplane.md`

E2E Testは上記と同じ意味論を、isolated candidate環境で実行する。

# 1. 目的

E2E Testで確認するのは、過去成果物との一致ではなく、**現行Workflow / Schema / taxonomy / validation / Review contractだけから、Entryを00→10→20→Reviewまで一貫して処理できること**である。

特に次を検証する。

1. Legacyやexisting canonicalを見なくてもEvidenceからcanonicalを生成できる。
2. 00→10→20の依存関係が守られる。
3. summaryがsalient meaningを保持する。
4. Reviewがcurrent candidateだけを対象に独立判定できる。
5. deterministic validation / Review writer / state invariantsが成立する。
6. 差分比較を行っても、その差分が生成過程へ逆流しない。

# 2. 入力

通常入力は:

```text
Entry_ID または Entry_ID[]
```

対象Entry名はEntry_ID解決の補助として使用してよい。

# 3. Blind Phaseで参照禁止のもの

candidate freezeまでは、次を意味論的期待値として参照してはならない。

- `docs/legacy/`
- Legacy Review
- 旧Excel
- existing canonical 00 / 10 / 20
- existing canonicalを基にしたrendered Markdown
- 過去Review JSON
- 過去Golden Reference
- Legacyまたはexisting canonicalから作った「残すべき意味」一覧
- historical Content ID / Evidence ID / variant ID
- historical taxonomy codeを「一致すべき正解」とした期待値

リポジトリ内に物理的に存在すること自体は失格条件ではない。**生成・Review判断へ使用しないこと**が契約である。

# 4. 参照可能なもの

Blind Phaseで使用してよいもの:

- 現行Workflow 00 / 10 / 20 / 90
- 現行JSON Schema
- 現行taxonomy catalog / coding rules
- 現行validation実装
- 外部一次・二次資料
- Entry registry等、Entry_ID解決に必要な非意味論的管理情報

# 5. isolated candidate環境

E2E Testはproduction canonicalを直接上書きしない。

推奨:

```text
main
  └─ isolated E2E branch / candidate workspace
       ├─ candidate 00
       ├─ candidate 10
       ├─ candidate 20
       └─ candidate Review
```

Blind Phase中は:

- production Notion stateを更新しない。
- existing Review historyへcandidate Reviewを混入しない。
- candidate artifactをmain canonicalとして扱わない。

# 6. 実行Phase

## 6.1. Phase A: Blind Generation

外部資料から独立に:

```text
00_sources
    ↓
10_contents
    ↓
20_analysis
```

を生成する。

Workflow 10の意味論をそのまま使用する。

特に10 Contentsでは、流通史・社会反応・書誌事実を無条件にContent Unit化せず、伝承内部の人物・出来事・規則・作用・終端・variant差を中心に再構成する。

## 6.2. Phase B: Deterministic Validation

各candidateを現行validationで検査する。

```text
00 validation
10 validation
20 validation
```

Schema / reference / taxonomy errorが残った状態でReviewへ進まない。

## 6.3. Phase C: Blind Semantic Review

candidate 00 / 10 / 20だけを対象としてWorkflow 20を実行する。

禁止:

- existing Reviewを見て同じFindingを再現すること
- Legacy Reviewを正答として使うこと
- existing canonicalとの差分を見てからReview verdictを決めること

Review 10では、Blind Decodeを先に行い、その後に`summary.coverage_refs`の全件auditを行う。

## 6.4. Phase D: Freeze

以下をfreezeする。

- candidate 00 commit / blob
- candidate 10 commit / blob
- candidate 20 commit / blob
- candidate Review cycle
- validation result
- Review verdict

**Freeze前にexisting canonical / Legacyとの差分比較を行わない。**

# 7. Differential Audit

Freeze後に初めて、candidateを以下と比較してよい。

- existing canonical
- Legacy
- historical Review

差分は少なくとも次へ分類する。

| Class | 定義 |
|---|---|
| `NEW_SYSTEM_FIX` | candidate側の欠落・誤り |
| `OLD_CANONICAL_DEFECT` | existing canonical側の欠陥 |
| `LEGACY_DEFECT` | Legacy側の欠陥 |
| `NORMALIZATION` | Schema / taxonomy /表現方式の正規化 |
| `REPRESENTATION_ONLY` | 意味不変の分割・ID・表現差 |
| `INVESTIGATE` | 根拠不足で分類不能 |

差分を見つけても、freeze済みcandidateを黙って書き換えて「元からPASSだった」と扱わない。

candidate修正が必要なら、**post-freeze correction cycle**として履歴を分ける。

# 8. Regression contract

回帰テストはhistorical IDへ意味を固定しない。

禁止例:

```text
CNT-009に兄の終端がなければFAIL
```

許可例:

```text
兄が白い存在と同様にくねくね動くsalient Content Unitが存在し、
そのContent IDがsummary.coverage_refsに含まれること
```

つまり比較対象は:

- salient meaning
- coverage contract
- Schema contract
- causal / variant / uncertainty invariants

であり、次ではない。

- Content ID
- unit順序
- historical split
- historical wording

## 8.1. Review contract変更時の統制比較・再Review回帰

既存EntryのReview contractを変更する場合は、§3〜§7のzero-base E2Eとは区別して、以下の回帰試験を行う。既存Reviewを独立判定の期待値として渡さない。

- 同じ凍結00 / 10 / 20（commit / blob SHAを記録）を用い、旧・新Workflowの独立Reviewを隔離環境で実施する。実効モデル・reasoning設定・実行方式・資料アクセス条件を揃え、差異や取得不能資料があれば記録する。Reviewの独立性とBlind Decodeの固定を維持する。
- 各結果の確定後にFindingを対応付け、必要な意味の欠落、根拠・確度、比較異伝の識別、任意の詳細化、判定逆転を評価する。Source→Evidenceの欠落については、当時のtarget blob・Sourceの該当箇所・既存Evidence全体・適用する保存目的・未修正で成立しない必要な意味・最小修正を個別に照合する。既存の必要な欠落・反証・誤帰属・確度の誤りが新規則でも検出できるかを回帰評価し、歴史的Findingを一律に正解または誤りとしない。原資料取得制約や独立Review未実施は区別して記録する。単なる件数減少や文字数減少をPASS基準にしない。
- 対象Entryで現行Workflow 00のE2E再Reviewを実施し、cycleごとの3 Verdict、Findingの妥当性、Source / Evidence / Content Unit / Variant数、3 artifact JSON文字数、summary.narrative / structure本文文字数と伝承本体・メタ情報の内訳（混合・判別不能を区別）、差分理由を記録する。実質的欠陥の解消と全3artifact同時受入を確認する。既に収束した対照Entryでも必要な意味・比較可能性が保持されるか検証する。
- summary責務・Dimension優先度の変更では、同一凍結版の比較に加えて、対象伝承本体の必要な具体的意味の欠落、必要なScope境界・留保の欠落、任意のメタ情報のsummary未再掲、合理的探索後の補助DimensionのU・未確認Secondary除外、根拠不足の断定・真正な反証を対照として検証する。前二者と誤った主張・真正な反証は引き続きFinding、任意の未再掲・妥当な保留だけでは非blockingとなることを確認する。優先度による探索停止が既知の適格証拠を無視する根拠になっていないかも確認する。
- 0349・0169は今回の改善の回帰参照ケースとする（個別の期待コードや文字数を固定しない）。新規Entryのzero-base E2Eでも、通常の実行で5 Review cycle以内に全3artifactが新基準で受入可能となることを品質目標として評価する。上限到達時のBLOCKED・既存合格条件は維持し、未達の原因を記録する。
- 既存pytest suiteとSchema / writer / validation / Workflow 90、fresh Reviewer、freeze、append-only、cycle上限時の未受入契約を確認する。試験用の分岐やproduction状態の更新を独立比較へ混入させない。未実施・比較条件不一致・非収束は明記し、全受入条件達成としない。

## 第7次改善の検証

- 第7次初回改修は第6次Amendment 1固定SHA 53b723001041daac98bc6fd3736af483b14d6a2b を基点とした。第6次Amendment 2 (2ed6354) は7 commit / 5 fileの追加差分で、固定005回帰が3回の独立監査＋調停後の保存契約違反でERRORとなった。第7次初回では全面自動調停を除外し、D11/D16一般規則を継承した。第7次Amendment 1では独立候補の固定後に同一Reviewer threadをresumeする履歴照合を導入し、全面再監査の再試行は行わない。
- 固定005からの回帰E2Eと、改修後0169のゼロベースE2Eを別々の検証ブランチで実施する。既存canonical・Review履歴を固定SHAへ保存してから検証用Git/Notion初期状態を一致させる。別の通常EntryでもゼロベースE2Eを実施する。固定005回帰のみでは合格にしない。
- 5 cycle以内の受入、全3 Verdictと受入判定、Scope、Evidence、D07–D10を含む全21 Dimension、reconstruction/invariance、受入Minorの実質影響を手動評価。旧Severityとの差を記録する。
- Creator/Reviewer別、cycle/retry別にCLI turn.completedのinput/cached/uncached/output/reasoning tokens、elapsed、実行回数、利用枠を区別して集計する。イベント単位・実効モデル/effort・初期状態・欠測を記録し、cache率のみで合格としない。未実施の検証は未達として扱う。

## 第7次 Amendment 1 の統制比較

- 比較起点は第7次初回E2E直前の固定SHA `0eebfb4619b82c5fd6d489536f21f8ae2bf0e30b`（0169 Review 010）。比較対象は初回E2E終了固定SHA `7afd64014952dc784254cb57494c7da62d4d3b51`（015、未収束）。改修本体はenhance/workflow_improvement_v7、検証先はtest/workflow_v7_amendment1_0169。010時点へAmendment 1の改修コミットだけをcherry-pickし、011〜015のCanonical/Reviewを混入させない。既存分岐からの実行前に追加改修コミットを取り込む。
- 検証用Control Planeを初期Canonical commit/blobとReview 010に整合させる。Notionを本番と共用する場合は明示的な初期化承認・旧値の記録・他workflowとの排他を確保する。初期条件の不整合は修正前にBLOCKEDとし、guardを迂回しない。015からの継続試験、固定005回帰、ゼロベースE2Eとは別の実験として記録する。
- 既存pytestに加え、blocking Meta Output、応答の全件参照、変更なしChallengeの正規遷移、独立候補固定後の同一thread照合、Blind Decode等の不変条件、未解決・不正参照のfail-stop、AuditとReviewのappend-only保存を確認する。構造検証と意味論的判定を区別する。
- Review 011〜015で観測された詳細化連鎖、必要な先行比較、真の因果・判定欠陥を事後に対照評価する。過去の期待Verdictや個別境界例は独立Reviewerに渡さない。各異議の成立根拠、最終Findingへの対応、独立候補との差、受入Minor、逆転・再発、追加detailの実質的必要性を監査する。人間による原典確認が必要な判断は未検証と記録する。
- 5 cycle上限を維持。各sessionのCLI usageと時間を独立監査・照合・Creatorに分離し、再試行、全cycleの累積負荷、未取得値を記録する。追加照合の負荷が減少したcycle数で相殺されるか実測し、収束のみで品質保証完了としない。

# 9. Promotion

candidateをmainへpromotionする条件:

1. 00 / 10 / 20 validation PASS。
2. candidate Review 00 / 10 / 20が同一cycle・現行target・schema 1.2・Pass/Minor・必須gate成立。Minor Findingを手動監査し、実質的欠陥の格下げがないことを確認する。
3. freeze後差分監査が完了。
4. `INVESTIGATE` の未解消差分がproduction correctnessに影響しない、または解消済み。
5. promotion対象が明示されている。
6. promotion後に本番Workflow 90でcontrol planeを収束可能。

promotion後はcandidate Reviewをそのまま「既存main artifactへのReview」とみなさず、target commit / blob一致を検査する。

# 10. E2E Testの成功条件

E2E TestのPASSは次を意味する。

```text
BLIND_GENERATION_COMPLETED
AND
VALID(candidate 00 / 10 / 20)
AND
ACCEPTED(BLIND_REVIEW(00 / 10 / 20), policy=1.2)
AND
CANDIDATE_FROZEN_BEFORE_DIFF
AND
NO_SEMANTIC_EXPECTATION_LEAKAGE
AND
DIFFERENTIAL_AUDIT_COMPLETED
```

existing canonicalとの一致率やLegacy再現率はPASS条件ではない。

# 11. 本番Workflowとの関係

E2E Test専用の00→10→20実装を作らない。

```text
Workflow 00
    ├─ Production
    │    └─ main canonical + production control plane
    │
    └─ E2E Test Protocol
         └─ isolated candidate + no production mutation before promotion
```

E2E Testで発見したWorkflow defectは、test-only workaroundではなく本番Workflow / Schema / validationへ戻して修正する。

# 12. 記録

E2E記録には最低限以下を残す。

- Entry_ID
- candidate branch / workspace
- 00 / 10 / 20 commit / blob
- validation result
- Review Seq / verdict
- freeze時点
- differential classification
- correction cycleの有無
- promotion結果
- discovered workflow / schema / test defects

# 13. 不変条件

- BlindとDifferential Auditを混ぜない。
- Legacyをexpected outputとして扱わない。
- existing canonicalをexpected outputとして扱わない。
- Reviewはcandidateだけを見て判定する。
- ID一致をmeaning preservationの代替にしない。
- production stateへ副作用を出すのはpromotion後だけ。
- 差分起因の修正は別cycleとして記録する。
