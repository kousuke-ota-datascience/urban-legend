# 0. ドキュメント情報

## 0.1. 位置付け

本書は、1つの `Entry_ID` に対して、

```text
00_sources
    ↓
10_contents
    ↓
20_analysis
    ↓
Review
    ↓
必要なら修正
    ↓
再Review
```

を完了条件まで反復する、**本番Entry E2E実行の最上位オーケストレーション正本**である。

Workflow 00自身は、Evidence収集、Content再構成、D01〜D21判定、Review意味論、control plane整合判定を再実装しない。

- canonical作成・修正: Workflow 10
- 独立意味論Review: Workflow 20
- control plane同期: Workflow 90

へ責務を委譲し、Workflow 00は**実行順序、反復、停止、完了判定**だけを統括する。

Codex CLI runtimeの通常運用設定はGit管理下の [conf/orchestration/codex.toml](../../../conf/orchestration/codex.toml) を正とし、Creator / Reviewerの `model` と `reasoning_effort` を独立して設定する。設定の優先順位はフィールドごとに (1) runtime constructor引数、(2) 既存の共通環境変数 `WORKFLOW_CODEX_MODEL` / `WORKFLOW_CODEX_REASONING_EFFORT`、(3) role別TOML、(4) Codex CLI設定（未指定時のみ）とする。設定はruntime生成時に一度読み込み、Creatorのresumeや隔離Reviewerにも同じ解決済み設定を適用する。不正・欠損設定ファイルは明示的にエラーとし、CLIが指定モデルを拒否した場合にruntimeは別モデルへ自動Fallbackしない。設定の値が未指定ならCLIに委譲し、実行ログの標準エラーにsession ID・role・設定値・設定元・config pathをJSONで記録する。委譲時の実効値はruntimeで未確定である。比較実験では両値を明示し、CLI version・対象SHA・実行条件を記録する。モデル選択は本Workflowの意味論やVerdictを変更しない。

## 0.2. 設計原則

- Workflow 00は、Workflow 10と同様に**Markdown WorkflowをLLMへ与えて実行するオーケストレーション仕様**であり、Workflow 00専用のPythonランナーを前提としない。
- ユーザーが指定する業務入力は原則 `Entry_ID` のみ。
- 00 → 10 → 20 の依存方向を崩さない。
- Workflow 10はReview-readyで停止し、Workflow 20を内部起動しない。Workflow 10完了後にWorkflow 20を実行するか、correction / re-reviewをどう反復するかはWorkflow 00が決定する。
- Reviewは00 / 10 / 20を同一Review Seqの1 cycleとして扱う。
- Findingがある場合、必要なartifactから修正を開始し、その下流を再評価する。
- 上流artifactを変更したら下流artifactを無条件に信用しない。
- deterministic validationを通過していないartifactをReviewへ渡さない。
- current artifactと最新Review targetが一致していない状態を完了とみなさない。
- Workflow 00はNotionを直接更新しない。
- Workflow 00はReview JSONを直接書かない。
- Workflow 00はD01〜D21やFinding内容を独自に再判定しない。
- Legacy、旧Excel、過去の旧体系成果物を新規分析時の意味論的正解として使用しない。

# 1. 目的

指定された1 Entryについて、調査開始からcanonical artifact生成、Review、Finding修正、再Review、control plane収束までを1回の本番E2E実行として完遂する。

正常終了時には、次をすべて満たす。

1. current `00_sources.json / 10_contents.json / 20_analysis.json` が存在する。
2. current 3 artifactがdeterministic validationをPASSしている。
3. 最新Review cycleの00 / 10 / 20がすべて新基準で受入可能（1.2のPass/Minor、必須gate成立）。旧基準の既存Passは従来の適用契約で維持する。
4. 最新Review targetのcommit SHA / blob SHAがcurrent canonical artifactと一致する。
5. Workflow 90実行後、control planeがcurrent Git / Review事実と整合している。
6. 未解消のblocking Finding、旧Minorの未再評価、stale Review、divergence、未Review current artifactが残っていない。

# 2. 責務

## 2.1. 担う責務

- Entry_IDを唯一の公開入力として本番E2Eを開始する。
- Workflow 90で事前状態を同期・検査する。
- 現在状態に応じてWorkflow 10 / 20の次実行を決める。
- 00 → 10 → 20のdependencyを保つ。
- Review Finding後の修正cycleを反復する。
- 上流変更時のdownstream invalidationを保証する。
- Review cycle数の安全上限を管理する。
- 最終完了条件を検査する。
- 本番E2E結果を `PASS / BLOCKED / ERROR` で返す。

## 2.2. 担わない責務

- Source探索・Evidence採否の意味論。
- Content unit、summary、variant、uncertaintyの作成判断。
- Version ScopeおよびD01〜D21の意味論判定。
- JSON Schema / reference / taxonomy validationロジック。
- Review Findingの意味論判断。
- Review Seq採番・Review JSON保存。
- Git ancestry / blob比較ロジック。
- Notion stateの直接更新。
- Legacyとの差分監査。

# 3. インターフェイス

## 3.1. 呼出し時の入力

ユーザーはチャット上で次の2点を指定する。

1. 本Workflow Markdown。
2. `Entry_ID`。

業務入力として追加で必要なのは原則 `Entry_ID` のみとする。

例:

```text
0000_workflow_00_entry_pipeline.md に従って Entry_ID 0179 を実行せよ
```

repository path、Review Seq、開始artifact、Notion page ID、pre/post SHA等を通常のユーザー入力として要求しない。

## 3.2. 実行入口

Workflow 00の実行入口は**チャット上のWorkflow指示**である。

- LLMは本書を最上位オーケストレーション正本として読み、指定Entry_IDに対してWorkflow 10 / 20 / 90を必要な順序で実行する。
- Workflow 00専用のPythonランナーや公開CLIは必須としない。
- 各Workflowが委譲しているdeterministic処理だけは、既存のPython公開入口をそのまま使用する。
- Workflow 10 / 20 / 90の内部処理をWorkflow 00用に複製しない。

## 3.3. 実行結果

チャット上の最終報告では少なくとも次を返す。

- `result = PASS / BLOCKED / ERROR`
- `Entry_ID`
- latest Review Seq（存在する場合）
- BLOCKED / ERROR時のreason codeまたは停止理由
- canonical / Review / control planeの最終整合状態

Workflow 90内部の `PASS / UPDATED` はWorkflow 00の最終 `PASS` と同義ではない。Workflow 00の完了不変条件をすべて満たした場合のみ `PASS` とする。

# 4. 依存Workflow

## 4.1. Workflow 10

`0000_workflow_10_each_lore_analysis.md`

責務:

- 調査
- `00_sources.json`
- `10_contents.json`
- Version Scope
- `20_analysis.json`
- validation
- canonical commit / push
- Findingに対するCoder修正

Workflow 00はこれらを再実装しない。

Workflow 10はReview-ready確定で停止し、Workflow 20を内部起動しない。Workflow 00はWorkflow 10から制御を受け戻した後、現在状態に応じてWorkflow 20を別Workflowとして実行する。

## 4.2. Workflow 20

`0000_workflow_20_review.md`

責務:

- Review target freeze
- Review 00
- Review 10
- Review 20
- Review Seq
- Finding
- Verdict
- append-only Review JSON

Workflow 00はReview判断を再実装しない。Workflow 00がWorkflow 20を呼び出すのは、REVIEW_READY / STALE_CURRENT / correction後のre-review等、E2E状態分類上Reviewが必要な場合に限る。

## 4.3. Workflow 90

`0000_workflow_90_sync_controlplane.md`

責務:

- Git / Review / Notion事実の同期
- stale / divergence / malformed state検知
- control plane収束

Workflow 00はNotionを直接操作しない。

# 5. canonical dependency

```text
00_sources
    ↓
10_contents
    ↓
20_analysis
```

このdependencyを本番E2E全体のinvalidation規則として使用する。

| 変更されたartifact | 必ず再評価する範囲 |
|---|---|
| 00 | 00 → 10 → 20 |
| 10 | 10 → 20 |
| 20 | 20 |

- 「再評価」は必ずしも全artifactを書き換えることを意味しない。
- 上流変更後、下流が意味論的に不変と判断できる場合でも、validationとReview対象整合は再確認する。
- 上流変更後の古いReviewをcurrent artifactへのPassとして流用しない。

# 6. 実行状態の分類

Workflow 00開始時に、Workflow 90およびGit / Review事実からEntryを次のいずれかへ分類する。

## 6.1. NEW

- canonical artifactが未作成、または00から新規着手が必要。

処理:

```text
Workflow 10
00 → 10 → 20
↓
Review-readyで停止 / Workflow 00へ制御返却
↓
Workflow 00が次実行を決定
↓
Workflow 20
```

## 6.2. PARTIAL

- 00のみ、または00 / 10まで存在する。
- deterministic validation可能な最深artifactから継続可能。

処理:

- earliest missing / invalid downstream artifactからWorkflow 10を継続する。
- 上流がvalidation FAILなら上流から修正する。

## 6.3. REVIEW_READY

- 00 / 10 / 20がcurrentでvalidation PASS。
- current 3 artifactに対するReview cycleがまだ存在しない。

処理:

```text
Workflow 20
```

## 6.4. CORRECTION_REQUIRED

- latest applicable ReviewにFindingが存在する。
- Review targetと修正開始対象の対応が安全に確認できる。

処理:

```text
Workflow 10 correction
↓
validation / commit / Workflow 90
↓
再Review-readyで停止 / Workflow 00へ制御返却
↓
Workflow 00がWorkflow 20 re-reviewを実行
```

## 6.5. STALE_CURRENT

- latest Reviewは受入可能だが、そのReview targetよりcurrent artifactが新しい。

処理:

- current artifactを未Reviewとして扱う。
- validation後、Workflow 00がWorkflow 20を別Workflowとして実行する。
- 古い受入判定をcurrent版へ流用しない。

## 6.6. COMPLETE

- current 3 artifactがvalidation PASS。
- latest Review targetがcurrent 3 artifactとexact一致。
- 00 / 10 / 20のlatest Reviewがすべて受入可能。
- Workflow 90が `PASS / UPDATED` で収束。

処理:

- 新しいReview cycleやartifact commitを作らず `PASS` を返す。

## 6.7. BLOCKED_STATE

例:

- diverged Git state
- malformed Review history
- incomplete Review cycle
- Review target ahead
- duplicate control-plane rows
- unknown Status
- Entry境界を一意に解決不能
- Schema / coding rules / taxonomy間の解消不能矛盾

処理:

- 自動修復せず `BLOCKED`。

# 7. 本番E2E実行手順

## 7.1. Phase 0: Entry開始

1. `Entry_ID` を受領する。
2. Workflow 90を通常同期として実行する。
3. `BLOCKED / ERROR` なら停止する。
4. current canonical / Review / control planeの状態を分類し、今回の次タスクをfinalizeする。
5. COMPLETEなら新しい副作用を発生させず終了する。
6. 次タスクがWorkflow 10の調査・生成・修正である場合は、finalization後、**最初に実作業へ入るartifactの直前**に `research_started` をWorkflow 90へ渡す。成功後、そのartifactは `調査中` でなければならない。
7. 次タスクがWorkflow 20である場合、Review開始eventはWorkflow 20のtarget freeze後に発行する。Phase 0では `レビュー中` を先取りしない。

したがってWorkflow 00のstate classification / finalization自体はStatusを直接変更せず、finalization後に実際のtaskへ遷移した時点を明示eventとして記録する。

## 7.2. Phase 1: canonical生成・修正

必要な場合、Workflow 10を実行する。

新規Entry:

```text
未
↓ research_started
調査中
↓
00_sources
  ↓ validation / commit
レビュー待
↓
10_contents
↓
20_analysis
```

Workflow 10はartifact単位で、実際の調査・作成へ入る直前に `research_started` を発行する。00の開始eventを10/20へ流用しない。

修正Entry:

- applicable FindingをWorkflow 10へ渡す。
- Finding対象artifactだけを機械的に書き換えるのではなく、Workflow 10が意味論上必要な**最上流修正点**を判断する。
- 例えばReview 10 Findingでも、Evidence不足が原因なら00修正へ遡ることを許容する。
- 実際に修正するartifactごとに `要修正 -> 調査中` を `research_started` で明示する。
- Workflow 00自身はFinding内容から修正本文を決めない。

各canonical commit後、Workflow 90を通常同期として実行する。初回commitは `レビュー待`、Review後修正commitは `再レビュー待` へ収束する。

Workflow 10完了時点ではReview-ready状態で制御をWorkflow 00へ戻す。Workflow 10の内部からWorkflow 20が起動されてはならない。

## 7.3. Phase 2: deterministic validation

Review前に必ず次を満たす。

```text
python -m src.validation.validate_entry <Entry_ID> --through 20
```

- FAIL時はReviewへ進まない。
- validation failureが意味論修正を要求する場合はWorkflow 10へ戻す。
- infrastructure / parser / schema loading等の実行不能は `ERROR` とする。

## 7.4. Phase 3: Review cycle

Workflow 00が現在状態を確認した上で、Workflow 20を独立Workflowとして実行する。これはWorkflow 10内の「引渡し」処理ではない。

Workflow 20は次の順に開始する。

```text
通常Workflow 90同期
↓
review_writer prepare
  - current 00 / 10 / 20 target freeze
  - next Review Seq freeze
↓
review_started: [00, 10, 20]
↓
Workflow 90
↓
00 / 10 / 20 = レビュー中
↓
semantic Review
```

Review cycleは常に:

```text
Seq N
├─ Review 00
├─ Review 10
└─ Review 20
```

の完全な3点セットとする。一部artifactだけを新しいReview Seqとして保存しない。

re-reviewで一部artifactが変更されず直前Reviewで受入済みのままでも、3点セットの新Review cycleへ入る場合、Workflow 20の `review_started` によりそのartifactも `完了 -> レビュー中` へ遷移してよい。

## 7.5. Phase 4: Review結果分岐

### 全artifact受入可能（Pass/Minor）

```text
レビュー中
↓ Review write / push / Workflow 90
00 Pass
10 Minor
20 Pass
↓
00 / 10 / 20 = 完了
↓
Phase 6 最終収束
```

### Moderate/Majorのblocking Findingあり

```text
レビュー中
↓ Review write / push / Workflow 90
要修正
↓
research_started
↓
調査中
↓
Workflow 10
↓
validation / correction commit
↓
再レビュー待
↓
Workflow 20 prepare
↓
review_started
↓
レビュー中
```

へ反復する。各 `Workflow 10 → Workflow 20` の接続はWorkflow 00が明示的に判断・起動し、Workflow 10自身は後続Reviewを起動しない。

Verdict severity自体から修正artifactを決めない。Creatorへの必須検討入力はModerate/Major Findingだけに絞る。CreatorはWorkflow 10 §3.6に従い各blocking Findingを ACCEPT / PARTIAL_ACCEPT / CHALLENGE として応答し、根拠のある異議だけを次の独立Review確定後に照合する。Creator自身にVerdictの変更・受入権限はない。受入済みMinorも上流変更によるinvalidationがあれば再評価する。旧1.0/1.1 Minorは旧Verdictを保持し、必須修正のない場合はcurrent targetを新基準で直接再Reviewする。Moderate/Majorが併存すれば先に必須修正を行う。旧Passは既存の受入契約で維持し、過去Reviewを一括書き換えない。新規cycleは全3artifactを1.2で保存する。

## 7.6. Phase 5: task start events

Workflow 00はtask実行意思を、静的なEntry状態ではなく**実際のWorkflow遷移**としてWorkflow 90へ明示する。

### research_started

`research_started` はWorkflow 10による調査タスク開始を表し、初回作成とReview後修正で共通に使用する。

- NEW / PARTIALで初回生成へ入る場合: `未 -> 調査中`
- CORRECTION_REQUIREDで修正へ入る場合: `要修正 -> 調査中`
- 上流変更の影響で直前Reviewで受入済みの下流artifactを実際に再調査・変更する場合: exact accepted Review/current版一致を条件に `完了 -> 調査中`
- Workflow 00のstate classification / next-task finalization後、対象artifactの実作業へ入る直前に発行する。
- Review後修正ではcurrent artifact / control plane post-SHA / latest blocking Review targetのexact一致をWorkflow 90が検証する。
- 重複eventはidempotentとする。

### review_started

`review_started` はWorkflow 20によるReviewタスク開始を表す。

- Workflow 20の `review_writer prepare` が成功しtargetがfreezeされた後、semantic Reviewへ入る直前に `review_started: [00, 10, 20]` を発行する。
- 初回Review: `レビュー待 -> レビュー中`
- re-review: `再レビュー待 -> レビュー中`
- re-review cycleに含まれる未変更の受入済みartifact: 条件を満たす場合 `完了 -> レビュー中`
- 全blocking Findingへの応答がPARTIAL_ACCEPT/CHALLENGEでCanonicalを変更しない場合、WF00は現行targetと直前cycleのexact一致・応答の全件対応を確認し、内部イベント `challenge_review_seq` を伴う3点の `review_started` により `要修正 -> レビュー中` を許可する。異議だけで完了とはしない。ACCEPTを含む変更なし修正は従来どおりCREATOR_NO_PROGRESS。異議による再Reviewも5 cycle上限に含む。
- Review中にcanonical artifactが更新された場合はfail-stopする。
- 重複eventはidempotentとする。

### 共通

- 追加の公開ユーザー引数を要求しない。
- `Entry_ID` やReview存在だけからtask開始を推測しない。
- 同一artifactにresearch / Review開始eventを同時発行しない。
- event適用可否はWorkflow 90 / current `reconcile.py` に委譲する。

## 7.7. Phase 6: 最終収束

最後にWorkflow 90を実行する。

以下をすべて確認する。

```text
current 00
  = latest Review 00 target

current 10
  = latest Review 10 target

current 20
  = latest Review 20 target

ACCEPTED(latest Review 00 / 10 / 20) = true

validate_entry --through 20 = PASS

Workflow 90 = PASS or UPDATED
```

すべて成立した場合のみWorkflow 00は `PASS` を返す。

# 8. Review Finding後のinvalidation

## 8.1. Review 00 Finding

原則:

```text
00修正
↓
10再評価
↓
20再評価
↓
新Review cycle
```

## 8.2. Review 10 Finding

原則:

```text
10修正
↓
20再評価
↓
新Review cycle
```

ただし、Finding原因がSource / Evidence不足である場合、Workflow 10は00まで遡ってよい。

## 8.3. Review 20 Finding

原則:

```text
20修正
↓
新Review cycle
```

ただし、Finding原因がVersion Scope、Content再構成、Evidence不足にある場合、Workflow 10は10または00まで遡ってよい。

## 8.4. 不変条件

- Workflow 00は「Review 10だから10だけ直す」のような固定的artifact mappingを行わない。
- **最上流の意味論的不具合箇所はWorkflow 10が判断する。**
- Workflow 00はその結果に応じてdownstream invalidationを適用する。

# 9. 反復上限

Review → correction → re-reviewが無限に継続しないよう、1回のWorkflow 00実行にはcycle上限を設ける。

初期運用値:

```text
MAX_REVIEW_CYCLES_PER_RUN = 5
```

- 通常のユーザー入力にはしない。
- 同一Entryについて1回のpipeline実行中に新規Review cycleを5回作成しても受入条件へ収束しない場合、`BLOCKED` とする。
- qualityを5回で打ち切るという意味ではない。
- 自動オーケストレーションを停止し、人間による設計・Evidence・taxonomy・Finding反復原因の確認へ上げる安全装置である。

推奨reason code:

```text
MAX_REVIEW_CYCLES
```

# 10. Idempotency

Workflow 00はEntry単位でidempotentに近い挙動を持つこと。

COMPLETE Entryに対して再実行した場合:

1. Workflow 90で状態確認。
2. current artifactsとlatest Review targetのexact一致を確認。
3. validation PASSを確認。
4. latest 00 / 10 / 20が受入可能であることを確認。
5. 新しいartifact commit / Review cycleを作らず `PASS`。

「実行したから新しいReview Seqを作る」という挙動は禁止する。

# 11. semantic leakage防止

## 11.1. 新規生成時

次を意味論的正解として使用しない。

- Legacy artifact
- 旧Excel
- 過去の旧体系Review
- 過去の旧taxonomy code
- E2E regressionで固定された旧Content ID

外部Evidenceと現行Workflow / Schema / taxonomy / coding rulesを正とする。

## 11.2. correction時

current canonical artifactと、そのcurrent版に対するapplicable Review Findingは修正入力として使用してよい。

ただし、

- 過去Review cycleの結論を新しいEvidenceより優先しない。
- 旧Content IDや旧codeを「一致すべき期待値」としない。
- Review Findingを直すためにEvidenceにない意味を付加しない。

# 12. Git運用

- canonical artifactのcommit単位はWorkflow 10に従う。
- Review cycle commitはWorkflow 20に従う。
- Workflow 00はartifact本文・Review JSONを直接commitしない。
- current artifact SHAとReview target SHAの関係はWorkflow 90 / Pythonへ委譲する。
- Review結果ファイル自身のcommit SHAをcanonical artifact SHAとして扱わない。

# 13. control planeとの関係

Workflow 00からNotionを直接更新しない。

呼出し点:

```text
開始前
調査タスク開始時
canonical commit後
Review target freeze後 / Review開始時
Review write後
修正調査開始時
correction commit後
最終完了時
```

で必要に応じWorkflow 90を実行する。

Workflow 90の `PASS / UPDATED` は後続処理可能。

`BLOCKED / ERROR` はWorkflow 00を停止させる。

# 14. 停止条件

以下では推測で継続しない。

- Entry_IDを一意に解決できない。
- Workflow 90がBLOCKED / ERROR。
- deterministic validation FAILを解消できない。
- Git commit / push失敗。
- Review history malformed / incomplete。
- current artifactとReview targetがdiverged。
- Findingの根因を安全に修正できない。
- Evidence不足のまま意味論を補完しないと先へ進めない。
- Schema / taxonomy / coding rules間に解消不能な矛盾がある。
- MAX_REVIEW_CYCLES_PER_RUNへ到達。

# 15. 本番E2EとE2E Test Protocolの関係

本番とテストで、00 → 10 → 20 → Review loopの意味論を二重実装しない。

```text
                    共通処理
                       │
             Workflow 00 Entry Pipeline
                       │
          00 → 10 → 20 → Review loop
                 ┌─────┴─────┐
                 │           │
              Production   E2E Test
                 │           │
              main        isolated branch /
              canonical   candidate workspace
                 │           │
              Notion      production stateを
              sync        汚染しない
```

`0000_e2e_test_protocol.md` はWorkflow 00と同じ処理規則を隔離環境で実行し、

- 既存canonical
- Legacy
- 過去Review

をblind generation / blind Review中の期待値として見ない。

candidate freeze後にだけ差分監査を行う。

# 16. 実行モデル

Workflow 00はMarkdownによるLLMオーケストレーションとして実行する。

```text
User
  └─ Workflow 00 Markdown + Entry_ID
                    ↓
                  LLM
                    ↓
       current state / Workflow 90確認
                    ↓
             Workflow 10実行
                    ↓
          deterministic validation
                    ↓
             Workflow 20実行
                    ↓
              verdict確認
                    ↓
          correction / finalize
```

## 16.1. Workflow 00専用Pythonを前提にしない

現行運用ではWorkflow 10自体がPythonランナーからkickされておらず、MarkdownとEntry_IDをLLMへ与えて実行している。Workflow 00も同じ実行モデルに統一する。

将来、完全自動実行基盤が必要になった場合に別途実装してよいが、それをWorkflow 00の意味論・公開インターフェイス・必須実行条件にはしない。

## 16.2. Pythonを使用する範囲

PythonはLLMオーケストレーションの代替ではなく、deterministic enforcementに限定する。

代表例:

```text
python -m src.validation.validate_entry <Entry_ID> [--through 00|10|20]
python -m src.reviewing.review_writer prepare <Entry_ID>
python -m src.reviewing.review_writer write <Entry_ID>
```

- Workflow 00は上記の内部ロジックを再実装しない。
- Workflow 10 / 20 / 90が定める責務境界をそのまま利用する。
- Workflow 90の本番I/OはGitHub / Notion connectorを使い、state transitionはcurrent `reconcile.py` をdeterministicに実行する。
- 意味論上の「次に何をするか」はWorkflow 00を読んだLLMが判断し、機械的に一意なvalidation / Review保存 / control-plane収束は各deterministic実装へ委譲する。

# 17. 完了不変条件

Workflow 00の `PASS` は、次の論理積を意味する。

```text
VALID(current 00 / 10 / 20)
AND
LATEST_REVIEW_TARGET == current 00 / 10 / 20
AND
ACCEPTED(LATEST_REVIEW(00 / 10 / 20))
AND
CONTROL_PLANE_SYNCHRONIZED
AND
NO_UNRESOLVED_BLOCKING_FINDING_OR_LEGACY_MINOR
AND
NO_STALE_OR_DIVERGED_STATE
```

この条件を満たさないEntryを、部分的な成功のみを理由に `PASS` としてはならない。

# 18. 責務境界の最終形

```text
Workflow 00
  = production E2E orchestration / iteration / completion
  = Workflow 10完了後にWorkflow 20を自動的に接続・反復できる唯一のWorkflow

Workflow 10
  = research / canonical generation / correction

Workflow 20
  = independent semantic Review

Workflow 90
  = control-plane synchronization

JSON Schema
  = data structure contract

Python validation
  = deterministic enforcement

Git JSON
  = canonical artifact / Review fact

Notion
  = operational current state
```

# 19. Executable Orchestrator implementation

The Markdown in this document remains the semantic source of truth for Workflow 00.
The executable orchestration layer is:

```text
src/orchestration/
├─ __init__.py
├─ entry_pipeline.py
└─ codex_cli.py
```

Public execution remains one input:

```bash
python -m src.orchestration.entry_pipeline <Entry_ID>
```

Run from the standalone repository root. With uv, use
`uv run --with jsonschema python -m src.orchestration.entry_pipeline <Entry_ID>`.
Runtime prerequisites are:

- Codex CLI with `codex exec --output-schema` support installed on the execution host.
- Codex CLI authenticated with **ChatGPT login**, verified by
  `codex login status` returning `Logged in using ChatGPT`.
- Python 3.11+ (standard-library `tomllib`) with `jsonschema` installed. Use the same Python environment for Creator commands.
- Existing Workflow 90 Notion credentials in `NOTION_TOKEN` or `NOTION_API_TOKEN`.
- Git credentials that can commit/push the execution branch.
- The push remote is resolved dynamically; the remote name does not have to be `origin`.

The runtime does **not** require `OPENAI_API_KEY` or the Python
`openai-agents` package. The Codex subprocess forces
`forced_login_method="chatgpt"` and rejects a Codex login that is using an
API key, so orchestration uses the ChatGPT/Codex entitlement rather than API
billing.

The executable layer does not duplicate Workflow 10 / 20 / 90 deterministic logic.
It reuses `src.validation`, `src.reviewing`, and `src.status_management`.

Creator and Reviewer isolation is enforced at runtime:

- Workflow 10 uses one persistent Codex Creator thread.
- The first Creator turn uses `codex exec --json`; subsequent correction turns
  use `codex exec ... resume <thread_id>` so Creator context is preserved.
- Every Workflow 20 cycle starts a **fresh** Reviewer thread in an isolated
  temporary repository. Only the second phase of the same cycle may resume
  that thread, with the same read-only workspace.
- The independent candidate uses a structured response schema derived from the
  current Review schemas. Validate it against the frozen target and materiality
  assertions without publishing it. Freeze the candidate in a private temporary
  file with a SHA256 digest before loading history. Up to three fresh attempts
  are allowed for independent candidate validation errors; malformed structured
  CLI output remains an execution error.
- When history or Creator responses exist, one same-thread reconciliation turn
  receives compact same-entry history and only scoped objections, not Creator
  conversation history. It returns changed Review bodies, artifact-level history
  assessments and objection outcomes. Preserve Blind Decode and blind probe /
  coverage fields; unresolved or invalid reconciliation fails closed without
  another independent audit. The writer revalidates final bodies, and commits
  the three Review JSON files plus the append-only audit together. Initial cycles
  without history or objections skip phase 2. Audit staging is retained on
  failure for inspection; commit/push/sync errors stop the run.
- Creator and Reviewer CLI calls have a default timeout of 1,200 seconds per
  call, configurable via `WORKFLOW_CODEX_TIMEOUT_SECONDS` as a positive integer.
  A timeout stops the run and reports `CodexCLITimeoutError`.
- Reviewer input is rebuilt from a whitelist containing Entry_ID, Workflow 20,
  the freeze-bound canonical target, schemas, taxonomy/coding rules, and
  external Evidence.
- Creator conversation history, unrestricted rationale, intermediate notes,
  historical Reviews and mutable working-tree canonical copies are excluded
  from the independent Reviewer input. Only validated, Finding-specific
  Creator objections and prior Review history are disclosed in phase 2.
- Reviewer runs in a temporary empty Git repository with a read-only sandbox
  and live web search enabled. The Reviewer prompt explicitly forbids local
  shell use and production repository working-tree inspection.
- Creator runs against the article repository with `sandbox_mode="danger-full-access"`
  and `approval_policy="never"` because Workflow 10 owns canonical edits,
  validation, Git commit, and push. Production execution therefore MUST use a
  dedicated working branch and a clean working tree.
- Deterministic Review commits resolve the push remote in this order:
  `WORKFLOW_GIT_REMOTE` → current branch tracking remote → `remote.pushDefault`
  → `origin` → the sole configured remote. If multiple remotes remain
  ambiguous, set `WORKFLOW_GIT_REMOTE` explicitly.
- `review_writer.prepare_review_cycle` and `write_review_cycle` continue to
  enforce freeze/current SHA consistency and append-only Review persistence.
- `MAX_REVIEW_CYCLES_PER_RUN = 5` remains the fail-stop bound.
- A pipeline run returns `PASS` only after deterministic validation, agreement
  between the current canonical and latest Review targets, three accepted Reviews under the shared versioned policy,
  and final Workflow 90 convergence. Workflow 90 §5.3 defines the limited
  imported-artifact compatibility rule used by all Workflow 00/10/20/90
  target applicability checks. Newly frozen or written Review targets still
  require exact current Git commit/blob agreement. For a previously completed
  entry carried across the cutover, `canonical_review_exact` is false when a
  target was verified as the imported version and its commit SHA differs.

This implementation supersedes the pre-orchestrator operational assumption in
section 16.1 that a dedicated Python runner was not part of the current runtime.
It does not change Workflow 00's public semantics or the responsibility
boundaries defined above.
