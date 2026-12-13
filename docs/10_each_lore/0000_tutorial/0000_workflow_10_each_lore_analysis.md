# 0. ドキュメント情報

## 0.1. 位置付け

本書は、1つの `Entry_ID` を対象として、典拠調査から canonical artifact 作成・修正、deterministic validation、Git確定、Workflow 90同期、Review-ready確定までを統括するcanonical generation / correction Workflowの正本である。Workflow 20の起動・Review orchestrationは本Workflowの責務外とする。

## 0.2. 設計原則

- Workflow 10は実行順序と意味論上の作成規則を定義する。
- canonical dataの構造契約はJSON Schemaを正とし、本書ではfield構造を再定義しない。
- 同一入力に対して機械的に判定できる検査はPythonへ委譲する。
- 独立した意味論的妥当性判定はWorkflow 20へ委譲する。ただしWorkflow 10自身はWorkflow 20を起動しない。
- Workflow 20を自動的に後続実行する責務はWorkflow 00だけが持つ。Workflow 20単独実行はユーザーの明示指示による。
- control plane同期・更新はWorkflow 90へ一元化し、本書からNotionを直接更新しない。
- 外部入力は原則 `Entry_ID` のみとする。

# 1. 目的と責務

## 1.1. 目的

`Entry_ID` で指定された1件の伝承について、Evidenceを収集し、Contentを再構成し、Version Scopeを確定した上でD01〜D21を分析し、deterministic validationを通過したcanonical artifactをGitへ確定し、Review可能な状態まで進める。

## 1.2. 担う責務

- 対象Entryを確定する。
- 必要な典拠を探索し、Evidenceを収集する。
- `<Entry_ID>_00_sources.json` を作成・更新する。
- `00_sources.json` を根拠として `<Entry_ID>_10_contents.json` を作成・更新する。
- Content完成後にVersion Scopeを確定する。
- 作成後 `python -m src.validation.validate_entry <Entry_ID> --through 10` を実行し、00→10の構造・参照整合まで検証する。
- `10_contents.json` を根拠として `<Entry_ID>_20_analysis.json` を作成・更新する。
- 作成後 `python -m src.validation.validate_entry <Entry_ID> --through 20` を実行し、00→10→20全体とtaxonomyを検証する。
- 各canonical artifactについてdeterministic validationを実行する。
- canonical artifactを成果物単位でGit commit / pushする。
- 必要地点でWorkflow 90を呼び出し、control planeを実状態へ同期させる。
- 3 canonical artifactをReview可能な状態（Review-ready）まで確定し、Workflow 90同期後に停止する。
- Review返却後、対象版との対応が確認されたFindingのみをCoder修正へ適用する。
- 上流artifactを修正した場合、下流artifactへの影響を再評価する。

## 1.3. 担わない責務

- JSON field、required、enum、型、配列構造等のデータ構造定義。
- JSON Schema validation、ID重複、参照整合、taxonomy整合等の検査ロジック。
- commit graph比較ロジック。
- Notion control planeの直接取得・更新。
- Review Seq採番等のReview管理ロジック。
- Workflow 20の起動、再Review起動、Review cycleの反復制御。
- Review JSON生成・Verdict判定。
- Reviewの独立意味論判定。

# 2. インターフェイス

## 2.1. 入力

- `Entry_ID`

## 2.2. 主要出力

- `<Entry_ID>_00_sources.json`
- `<Entry_ID>_10_contents.json`
- `<Entry_ID>_20_analysis.json`

## 2.3. 副作用

- canonical artifactのGit commit / push。
- Workflow 90の呼出しによるcontrol plane同期。
- Workflow 90同期によるReview-ready / Review待ち状態のcontrol plane反映。

# 3. 依存する正本

## 3.1. 分析定義

- `docs/00_research_overview/10_urban_legend_analysis_axes_theoretical_design.md`
- `docs/00_research_overview/20_urban_legend_parent_child_code_system.md`
- `docs/00_research_overview/taxonomy_catalog.json` — code ID / Parent / Dimensionのmachine-readable構造正本
- `docs/00_research_overview/30_urban_legend_analysis_coding_rules.md`

## 3.2. 文書体系

- `docs/00_research_overview/90_ducumentation_metadata.md`

## 3.3. データ構造

- `schemas/00_sources.schema.json`
- `schemas/10_contents.schema.json`
- `schemas/20_analysis.schema.json`

## 3.4. 決定論的処理

- validation外部入口: `python -m src.validation.validate_entry <Entry_ID> [--through 00|10|20]`。省略時は `20` まで全検証。
- 通常のcontrol plane同期: Workflow 90を介して `python -m src.status_management.sync_controlplane <Entry_ID>`
- 初回生成・Review後修正を問わず、対象artifactの調査タスクへ実際に入る直前にWorkflow 90へ内部イベント `research_started: [Artifact...]` を渡す。optional external adapterでは `--research-started <Artifact>` を使用し、複数artifactはoptionを反復する。
- `research_started` 成功後、対象artifactのStatusは `調査中` でなければならない。
- `schema_validator.py` / `reference_validator.py` / `taxonomy_validator.py` およびstatus management内部モジュールは本Workflowから直接呼び出さない。

## 3.5. 関連Workflow

- `0000_workflow_00_entry_pipeline.md`
- `0000_workflow_20_review.md`
- `0000_workflow_90_sync_controlplane.md`

# 4. canonical artifactの依存関係

```text
<Entry_ID>_00_sources.json
        ↓
<Entry_ID>_10_contents.json
        ↓
<Entry_ID>_20_analysis.json
```

- `00_sources.json` は外部Evidenceの正本。
- `10_contents.json` はEvidenceから再構成した伝承内容の正本。
- `20_analysis.json` はContentに対する分析判断の正本。
- 下流artifactは上流artifactの本文を重複して正本化せず、必要な参照を保持する。
- 上流artifact変更時は下流artifactの妥当性を必ず再評価する。

# 5. 実行手順

## 5.1. Step 0: 対象確定と事前同期

1. `Entry_ID` に対応するEntryを解決する。
2. Entry境界を確認し、別EntryのEvidenceや分析を混入させない。
3. Workflow 90を**通常同期**として実行する。この時点ではtask-start eventを渡さない。
4. `BLOCKED / ERROR` の場合は作業を開始しない。
5. current canonical / latest Review / control planeから、今回Workflow 10で実際に調査・作成・修正する最初のartifactを確定する。
6. **そのartifactの実作業へ入る直前**にWorkflow 90へ `research_started: [Artifact]` を渡す。
7. Workflow 90が `PASS / UPDATED` で、対象artifactのStatusが `調査中` になったことを確認してから作業する。
8. 既存コード、旧Excel、過去Reviewを独立判断前の正解として使用しない。

初回生成でもReview後修正でも同じ `調査中` を使用する。`未 -> 調査中` と `要修正 -> 調査中` の違いは開始前stateとReview factで決まり、作業中Statusを分けない。

Workflow 00経由の場合、Workflow 00のstate classification / finalization後にWorkflow 10へ制御が渡されるため、最初の `research_started` はそのfinalization後に発行される。

## 5.2. Step 1: 典拠調査とEvidence収集

- 一次資料・同時代資料を優先する。
- ミラー／転載／復刻、信頼できる二次資料・研究資料、後代のまとめ・解説を区別する。
- 一次資料が現存しない場合、その不在を隠さない。
- 「現在確認できる最古資料」と「実際の起源」を区別する。
- 後代資料にのみ現れる設定を、根拠なく初期形へ遡及しない。
- 資料に存在しない流通経路、条件、規則、心理、因果関係、結末、真相を推測で補完しない。
- 一次資料未発見、二次資料のみ、資料間競合、後代付加可能性、確認不能等の留保を保持する。
- 理論設計書 §7.1の優先度（最重要D07〜D10、重要D11〜D18・D21、補助D01〜D06・D19〜D20）とWorkflow 20 §8.0に従い、次の条件を満たした時点で探索を終了する。
  - 対象Entry・Version Scopeを同定し、伝承本体の具体的意味・展開・構造および必要な比較境界・留保を再構成するEvidenceが揃っている。
  - 重点Dimensionについて、意味形成・因果・予測・行動・現実接続の必要な判断を支持するEvidenceがあるか、合理的に必要な探索を行っても確定できない理由を説明できる。
  - 補助Dimensionについて、合理的な探索に基づく既存の適格証拠から判定を支持できるか、確認範囲・不足を明示して判定を限定またはU等とできる。未確認の媒体、追加の比較事例・別読、Secondaryの空き枠だけを理由に探索を延長しない。
  - 既知の重要な反証、根拠不足、必要な比較・帰属・留保が未処理でない。補助情報でも重点DimensionやScope同定に必要なら収集する。
- 収集範囲・資料取得制約・判定上の不明点は既存のnotes、uncertainties、rationale等の該当箇所に必要な範囲で記録する。別資料や周辺情報の網羅、起源の絶対的確定を目的にしない。

## 5.3. Step 2: `00_sources.json` 作成

- 00が今回の作業対象で、Step 0でまだ `research_started: [00]` が反映されていない場合は、編集開始直前に発行し `Status=調査中` を確認する。
- Sourceと、そのSourceから実際に利用するEvidence unitを区別して記録する。
- 短い原文引用は必要最小限とし、参照位置を保持する。
- SourceのEvidence上の役割、一次資料との関係、不確実性を失わない。Workflow 20 §8.0の目的別基準に照らして必要な情報をEvidence化し、同一資料内でも伝承内容・比較異伝・来歴の主張と帰属を区別する。
- Evidence抽出の必要十分性はWorkflow 20 §5.1と§8.0に合わせる。関連Evidence全体で必要な意味・帰属・確度が復元できるようにする。必要な具体的事象、状態遷移、異伝差、来歴・留保はAnalysis code不変でも保持する。保存目的を既に満たす情報の再掲や任意詳細化は必須としない。反証・根拠不足を隠さず、資料にない意味を推測で補完しない。
- 作成後 `python -m src.validation.validate_entry <Entry_ID> --through 00` を実行する。
- validation failure時はGit確定へ進まない.
- validation通過後、`00_sources.json` だけを対象とするcommitを作成しpushする。
- commit後にWorkflow 90を実行する。

## 5.4. Step 3: `10_contents.json` 作成

- 10が今回の作業対象なら、10の実作業開始直前にWorkflow 90へ `research_started: [10]` を発行し、`Status=調査中` を確認する。00作業時のeventを10へ流用しない。
- `00_sources.json` のEvidenceのみを根拠として伝承内容を再構成する.
- Evidence / Content層とAnalysis層を分離する。
- 先に `content_units / variants / uncertainties` をEvidence-faithfulに作成する。Content layer全体では、Workflow 20 §8.0の目的別基準に従い、伝承本体の具体的意味に加え、必要な比較異伝の共有核・差異・Scope境界・帰属・確度、来歴・受容・補助Dimensionの判定根拠を保持する。周辺資料の全情報を一律にContent化しない。
- 次にsummaryの保存責務に必要なunitだけを選定し、`summary.coverage_refs` に列挙する。全Content Unitを機械的に列挙しない。対象伝承の具体的意味・展開・構造の再構成に必要なものを選ぶ。
  - 発動・遭遇・主要作用・主要転換・終端に必要な出来事／行動／帰結。
  - transformation、identity change、人物・対象の最終状態。
  - terminal scene、終端警告、最後の行動や余韻など、結末の意味を決める要素。
  - motif echo（怪異と被作用者の形態・行動・言語等の反復／類似）が意味形成上重要な場合の対応要素。
  - 禁忌・回避・制御規則、予測、実在世界との接続、受容者・社会現実への作用のうち、対象モデルの意味を規定するもの。
  - 対象形を取り違えないために必要な主要形・異伝の差と、原因・正体・結末等の断定可否を左右する主要な留保。
- summaryは**対象伝承そのものの意味保存圧縮**であり、調査報告書の縮約版でもAnalysis用の概念要約でもない。対象となる物語・命題の「誰／何に、何が、どの条件で起き、どう変わり、どう終わるか」を `summary.narrative + summary.structure` から再構成できることを優先する。資料の列挙、流通・受容史の経緯、書誌、学説史、Scope外異伝の詳述は原則として適切な上流・Content layerに保持し、伝承本体の理解、重点Dimensionの意味構造または必要な境界・留保に不可欠な場合だけsummaryに含める。D18についても確認された実際の作用をモデルの意味に必要な範囲で記し、受容者調査の内訳まで一律に再掲しない。
- 補助Dimensionの根拠をsummaryで再現すること自体は要求しない。書誌・参照位置はSource / Evidenceに保持し、分析の意味論的根拠はContent layer全体で保証する。混合unitはsummary責務に必要な意味のみ圧縮してよい。既存coverage_refsは必要性を再評価して選び直せるが、必須の意味を落とすための除外は禁止する。文字数の一律上限は設けない。
- 分析コードに都合のよい抽象語へ置換して具体的意味を消してはならない。例えば「人格異変」「危害」「変容」とだけ要約して、怪異との類似、身体・行動の具体的変化、最終場面、identityの喪失表現等を落とさない。
- 具体的描写を保持する際もEvidenceを超えて強い存在論・因果へ変換しない。「怪異そのものへ変身した」と確定できない場合は、「怪異と同様の動きをする状態になり、元の人物ではなくなったかのように描かれる」のように、**具体的描写＋認識論的留保**を同時に保持する。
- `summary.narrative` と `summary.structure` は相互補完してよいが、重要な終端・transformation・identity・motif echoをstructureだけへ追いやってnarrativeから消さない。
- 物語型では主要な進行、転換、終端、未解決部分を再構成可能にする。
- 命題型では対象、条件、中心命題、作用または予測、帰結、回避・制御・利用、Evidence境界を再構成可能にする。
- 主要形と異伝・派生を区別する。この段階でVersion Scopeは確定しないため、暫定的に再構成対象の伝承形を同定してsummaryを作る。§5.5で確定するScopeとの整合を確認する。
- 「語りが途絶える」「その後不明」を死亡・失踪等へ変換しない。
- 不明、資料間競合、後代解釈を導入しないと決定できない事項は無理に閉じない。
- 作成後、当該段階までを `validate_entry.py` で検証する。
- validation通過後、`10_contents.json` だけを対象とするcommitを作成しpushする。
- commit後にWorkflow 90を実行する。

## 5.5. Step 4: Version Scope確定

- `00_sources.json` と `10_contents.json` 成立後にVersion Scopeを確定する。
- 初期形、主要形、後代異伝、派生形の境界をEvidenceに基づいて判断する。
- Scope外variantを消去せず、Content上の存在とAnalysis対象範囲を区別する。
- Version ScopeはD01〜D21の全判定で一貫して適用する。
- 確定Scopeとsummaryの対象形・必須の境界が一致することを確認する。不一致なら10の正規修正手順に従って修正し、validation・成果物単位commit / push・Workflow 90同期を再実施する。

## 5.6. Step 5: `20_analysis.json` 作成

- 20が今回の作業対象なら、20の実作業開始直前にWorkflow 90へ `research_started: [20]` を発行し、`Status=調査中` を確認する。上流artifactのeventを20へ流用しない。
- `macro_category` と `entry_type` をEntry内容に基づくcanonical分類として明示する。Notion運用stateへ代替保存しない。
- Version Scope内のContentを対象としてD01〜D21を独立に判定する。
- 理論設計、Parent / Child code system、coding rulesを正とし、本Workflow内でコード定義を再定義しない。
- 各Dimensionはコード値だけで終わらせず、判定根拠と当該伝承における具体的な現れ方を記述する。
- 判定根拠を `10_contents.json` の具体的Contentへ追跡可能にする。
- `D / I / U / NA / C` はcoding rulesに従って判定し、特に不明・非該当・競合の理由を明示する。§5.2の探索終了条件を満たす補助Dimensionは適切なU、確認済み候補への限定、未確認Secondaryの除外を許容する。既知の適格候補・反証は考慮し、コードの意味や確信度の基準は変えない。
- Evidence不足を推測で補完しない。判定可能な値を意図的にUへ逃がさず、未知を不存在と解釈しない。
- Scope外異伝や後代解釈を分析対象へ無断で混入させない。
- taxonomy gapを既存Childや `U` で隠さない。
- 既存分析値との差分照合は独立判定完了後に行う。
- 作成後、当該段階までを `validate_entry.py` で検証する。
- validation通過後、`20_analysis.json` だけを対象とするcommitを作成しpushする。
- commit後にWorkflow 90を実行する。

## 5.7. Step 6: Review-ready確定と停止

- 3 canonical artifactのdeterministic validationがすべて通過していることを確認する。
- Workflow 90を実行し、control planeとGit状態が同期していることを確認する。
- current canonical 3点がReview可能な状態（Review-ready）であることを確定する。
- **ここでWorkflow 10を終了する。Workflow 20を起動しない。**
- `review_writer prepare / write`、Review Seq採番、Review JSON生成、Verdict判定を行わない。
- Workflow 00から呼び出された場合は、Workflow 10終了後に制御をWorkflow 00へ戻す。Workflow 20を実行するか、どの順序で反復するかはWorkflow 00が決定する。
- Workflow 10単独実行では、未Reviewのcurrent canonicalが残っていても正常終了条件を満たし得る。未Reviewであること自体を失敗扱いしない。

## 5.8. Step 7: Review返却後のCoder修正

- 本Stepは、既存Review Findingに対するcorrectionとしてWorkflow 10が明示的に実行された場合に適用する。
- Review返却後、最初に通常のWorkflow 90同期を実行する。この同期では `research_started` を渡さない。
- stale Review、control plane更新漏れ、Review対象より新しいCoder成果物、divergenceが検出された場合は修正を開始しない。
- current artifact / control plane post-SHA / latest non-Pass Review targetがexact一致し、適用可能なFindingを持つ修正対象artifactを確定する。
- 独立移行前の checkpoint / Review target を照合するときは [Workflow 90 §5.3](0000_workflow_90_sync_controlplane.md#53-step-2-sha-relation取得) の対象版判定を使う。対象版一致が確認できた Finding は現行リポジトリ上の同じ canonical 成果物へ適用する。
- **対象artifactを実際に調査・編集し始める直前**に、Workflow 90へ `research_started: [Artifact...]` を明示して再同期する。
  - optional external adapterを使用する場合は、対象artifactごとに `--research-started <Artifact>` を付けて `python -m src.status_management.sync_controlplane <Entry_ID>` を実行する。
  - Workflow 00経由ですでに同一eventが反映済みでも、重複eventはidempotentなので `PASS` / NOOPを許容する。
- research-start同期が `PASS / UPDATED` の場合だけ修正へ進む。対象artifactのStatusはこの時点で `調査中` でなければならない。
- research-start同期が `BLOCKED / ERROR` の場合はartifactを編集せず停止する。
- 適用可能なFindingについてcanonical artifactを修正する。Source→Evidenceの欠落はWorkflow 20 §5.1に従い、既存Evidence全体と必要な意味の損失を照合する。Workflow 20 §8.0に従い、対象の保存目的・具体的損失を確認し、実質的欠陥を解消する最小限の変更と必要な下流再評価に限定する。
- 根拠不足の主張は、追加調査で維持する必要があるかを理論設計書 §7.1の優先度で判断する。特に補助Dimensionでは、既存の支持範囲への主張限定、未確認Secondaryの除外、適切なU等で欠陥を解消できるならこれを優先する。伝承本体の必要な意味、必要な比較境界・帰属・確度、既知の反証や判定根拠の削除による合格は認めない。summaryから任意のメタ情報を除くことと、Content layerから必要な意味を削除することを区別する。
- `review_notes` の追加調査提案・非blockingな改善は修正必須項目にしない。旧ReviewのFindingに新契約上の実質的影響がないと判断した場合も、Review履歴やVerdictを改変せず、必要なら正規の再評価・停止手順で扱う。
- 修正前に確定したFindingを対象SHA・Scope・規則・根拠に結び付け、§5.6の独立判定とWorkflow 20 §8・§9.1の実質的欠陥の区別に従って必要な変更を決める。過去の修正方向を正解として機械的にコードを反転させない。解消済みの欠陥を理由に再修正せず、新たな実質的影響があれば必要な範囲だけ再評価する。合理的な代替判定や規則自体の曖昧性は根拠を整理し、必要に応じ正規の再Reviewで判断する。
- Review結果そのものをCoderが遡及改変しない。
- `00_sources.json` を修正した場合、`10_contents.json` と `20_analysis.json` への影響を再評価する。下流を実際に変更・再調査する場合、その下流artifactについても作業開始直前に `research_started` を発行する。直前ReviewがPassでStatusが `完了` のartifactでも、current artifact / control plane post-SHA / Pass Review targetがexact一致する場合は `完了 -> 調査中` として再オープンできる。
- `10_contents.json` を修正した場合、Version Scopeと `20_analysis.json` への影響を再評価する。20を実際に変更・再調査する場合は同じ条件で `research_started: [20]` を発行する。
- `20_analysis.json` のみの修正で上流へ影響がない場合、上流artifactを不要に更新しない。
- 修正したcanonical artifactごとにvalidation、単独commit / push、通常のWorkflow 90同期を実行する。修正commit後は既存契約どおり `再レビュー待` へ収束する。
- 必要な修正後、deterministic validation、成果物単位commit / push、Workflow 90同期を完了し、再Review-ready状態で停止する。Workflow 20は起動しない。

## 5.9. Step 8: Workflow 10終了条件

Workflow 10は次を満たした時点で終了する。

- 対象canonical artifactに必要なdeterministic validationがPASSしている。
- 必要なcanonical artifactの成果物単位commit / pushが完了している。
- Workflow 90が `PASS / UPDATED` で、Git / control plane事実が同期している。
- 新しいReview Seq / Review JSON / VerdictをWorkflow 10自身が生成していない。

Workflow 10単独実行では、current canonicalが未Reviewまたは再Review待ちであることを終了失敗条件としない。

# 6. Git運用上の不変条件

## 6.1. canonical artifact単位のcommit

- `00_sources.json`、`10_contents.json`、`20_analysis.json` は原則として別commitで確定する。
- 異なるcanonical artifactを同一の成果物確定commitへ混在させない。

## 6.2. version state

- `pre-SHA` / `post-SHA` / Review対象SHAの比較・祖先判定はWorkflow 90およびPythonへ委譲する。
- 同期処理が安全に作業可能と判定した版だけを対象に作業する。

# 7. 停止条件

以下のいずれかに該当する場合は推測で続行せず停止する。

- `Entry_ID` から対象Entryを一意に解決できない。
- Entry境界を確定できない。
- deterministic validationが失敗した。
- Git commit / pushが失敗した。
- Workflow 90がstale Review、checkpoint不整合、divergence等を検出した。
- Review対象版と現在版の対応を確認できない。
- 依存するSchema、coding rules、taxonomy等の正本間に解消不能な矛盾がある。

# 8. 責務境界の不変条件

- **Workflow 00 = Workflow 10 / 20を接続し、Review反復とE2E完了判定を担う唯一の自動オーケストレーター**。
- **Workflow 10 = canonical generation / correction。Review-readyで停止し、Workflow 20を起動しない**。
- **LLM = 意味論上の作成・判断**。
- **JSON Schema = データ構造契約**。
- **Python = deterministic enforcement**。
- **Workflow 20 = 独立意味論Review**。
- **Workflow 90 = control plane同期オーケストレーション**。
