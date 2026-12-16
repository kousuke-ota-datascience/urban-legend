# 0. ドキュメント情報

## 0.1. 位置付け

1件の伝承のcanonical generation / correction Workflowの正本。Purpose → Principles → Semantic Contracts → Execution → Physical Contractsの順に定義する。抽象度と規則の強制力は別である。

# 1. Purpose — 目的と到達状態

## 1.1. 研究目的

不可解・不確実な事象を、伝承がどのように理解・予測・対処可能な世界モデルへ組み込むかを明らかにする。研究対象は伝承に保持・伝達される意味形成モデルであり、資料の網羅や記述量の最大化そのものではない。

## 1.2. Workflowの目的

`Entry_ID` のEvidence収集、Content再構成、Version Scope確定、D01〜D21の分析を行う。初回生成・Review後修正とも3 canonical artifactをReview-readyに確定して停止する（§5・§6）。

# 2. Core Principles — 基本原則

## 2.1. 研究上の判断原則

1. **研究目的への適合（Purpose Alignment）** — 理論設計書 §7.1に従い、D07〜D10を最重要、D11〜D18・D21を重要、D01〜D06・D19〜D20を補助とする。重点Dimensionによる世界モデルの解明を優先する。全21 Dimensionの付与義務、コードの意味、正確性は不変。
2. **証拠忠実性（Evidence Fidelity）** — 伝承が語ることと、外部世界で確認された事実を区別する。根拠を超えて断定せず、不明・競合・帰属・確度を保持する。既存コード、過去Review、旧Excelを独立判断前の正解としない。
3. **必要十分性（Sufficiency）** — 目的を満たす調査で終了する。重点Dimensionの必要な具体的意味は積極的に調べ、補助Dimensionの網羅は求めない。根拠ある不明は正常な結果であり、情報量・Secondary数・文字数を成果の尺度としない。
4. **具体的意味の保存（Semantic Preservation）** — 具体的な出来事・規則・構造・帰結・留保を保存し、コード用の抽象語へ還元しない。
5. **責務分離（Separation of Concerns）** — 各layerの必要な意味をその正本に保持する。**Summaryは伝承そのものの要約であって、伝承に関する調査結果の要約ではない。** Content全体の保存責務をSummaryへ重複させない。
6. **最小変更（Minimal Change）** — Findingの実質的欠陥を解消するために必要な変更に限る。追加調査・情報増加を既定手段とせず、支持範囲への主張限定も採用する。必須の意味・根拠・反証を削って合格を目指さない。

## 2.2. 強制的不変条件（Hard Constraints）

- **根拠・Scope・参照・構造の整合性は優先度にかかわらず必須**。調査深度を下げることは誤判定や必要な意味の欠落を許容することではない。
- 実作業前に対象版・Workflow 90同期・`research_started` を確認する。§7の停止条件では続行しない。
- canonical artifactは成果物単位でvalidation後にcommit / pushする。Review履歴を遡及改変せず、Review-readyで停止する。
- 原則間の判断は§3に従う。簡潔さと意味保存が競合する場合、任意情報を省き必要な意味・根拠を保持する。正本間の解消不能な矛盾は§7に従う。

## 2.3. システム責務境界

- Workflow 10は実行順序と意味論上の作成規則を定義し、LLMがcanonical generation / correctionを担う。
- JSON Schemaをデータ構造契約、Pythonをdeterministic enforcementの正とする。Workflow 10はfield、required、enum、型、配列構造、機械的検査（ID重複、参照、taxonomy、commit graph等）を再定義しない。
- Workflow 20は独立意味論Reviewを担う。Workflow 10はReview Seq採番、Review JSON生成、Verdict判定、独立Review、再Review起動を行わない。
- Workflow 00だけがWorkflow 10 / 20を自動接続し、Review反復とE2E完了判定を担う。Workflow 20単独実行はユーザーの明示指示による。
- Workflow 90にcontrol plane同期・更新を一元化し、Workflow 10からNotionを直接取得・更新しない。

# 3. Semantic Contracts — 意味論的な成果物・判断契約

各Stepに適用する作成・修正契約。Workflow 20 §4・§5・§7・§8.0と整合させる。

## 3.1. 調査深度と終了条件

- 一次資料・同時代資料を優先する。
- ミラー／転載／復刻、信頼できる二次資料・研究資料、後代のまとめ・解説を区別する。
- 一次資料が現存しない場合、その不在を隠さない。
- 「現在確認できる最古資料」と「実際の起源」を区別する。
- 後代資料にのみ現れる設定を、根拠なく初期形へ遡及しない。
- 資料に存在しない流通経路、条件、規則、心理、因果関係、結末、真相を推測で補完しない。
- 一次資料未発見、二次資料のみ、資料間競合、後代付加可能性、確認不能等の留保を保持する。

理論設計書 §7.1およびWorkflow 20 §8.0に従い、次の条件を満たした時点で探索を終了する。

- 対象Entry・Version Scopeを同定し、伝承本体の具体的意味・展開・構造および必要な比較境界・留保を再構成するEvidenceが揃っている。
- 重点Dimensionについて、意味形成・因果・予測・行動・現実接続の必要な判断を支持するEvidenceがあるか、合理的に必要な探索を行っても確定できない理由を説明できる。
- 補助Dimensionについて、合理的な探索に基づく既存の適格証拠から判定を支持できるか、確認範囲・不足を明示して判定を限定またはU等とできる。未確認の媒体、追加の比較事例・別読、Secondaryの空き枠だけを理由に探索を延長しない。
- 既知の重要な反証、根拠不足、必要な比較・帰属・留保が未処理でない。補助情報でも重点DimensionやScope同定に必要なら収集する。
- 収集範囲・資料取得制約・判定上の不明点は既存のnotes、uncertainties、rationale等の該当箇所に必要な範囲で記録する。追加候補を除いた既存の情報で、対象形の意味・必要な比較境界・判定・留保が維持できるなら探索を終了する（Workflow 20 §8.0）。同じ資料・比較形・採用unitの細部を順次発見することは探索継続の理由にならない。既存主張を反証する情報や必要な具体的意味の欠落は処理する。

## 3.2. Source / Evidence

- Sourceと、そのSourceから実際に利用するEvidence unitを区別して記録する。
- 短い原文引用は必要最小限とし、参照位置を保持する。
- SourceのEvidence上の役割、一次資料との関係、不確実性を失わない。Workflow 20 §8.0の目的別基準に照らして必要な情報をEvidence化し、同一資料内でも伝承内容・比較異伝・来歴の主張と帰属を区別する。
- 関連Evidence全体で必要な意味・帰属・確度を復元できるように抽出する（Workflow 20 §5.1・§8.0）。必要な具体的事象、状態遷移、異伝差、来歴・留保はAnalysis code不変でも保持する。既に保存目的を満たす情報の再掲・任意詳細化は必須としない。反証・根拠不足を隠さない。

## 3.3. Content / Summary

**Content layer全体の契約**

- `00_sources.json` のEvidenceのみを根拠に、`content_units / variants / uncertainties` を先にEvidence-faithfulに作成する。Evidence / Content層とAnalysis層を分離する。
- Content layer全体では、伝承本体の具体的意味に加え、必要な比較異伝の共有核・差異・Scope境界・帰属・確度、来歴・受容・補助Dimensionの判定根拠を保持する。Workflow 20 §8.0に従い、周辺資料の全情報を一律にContent化しない。

**Summaryの契約**

- **対象伝承そのものの意味保存圧縮**とする。調査報告書の縮約版でもAnalysis用の概念要約でもない。「誰／何に、何が、どの条件で起き、どう変わり、どう終わるか」を `summary.narrative + summary.structure` から再構成可能にする。
- 資料列挙・流通史・受容史・書誌・学説史・Scope外異伝の詳述は適切な上流・Content layerで保持し、対象伝承の理解・重点Dimensionの意味構造・必要な境界や留保に不可欠な場合だけSummaryに含める。D18でも確認された実際の作用の必要な意味を保持し、受容者調査の内訳の一律再掲は不要。補助Dimensionの根拠はContent全体で保証し、Summaryへの再掲を要求しない。文字数の一律上限は設けない。
- `summary.coverage_refs` はSummary責務に必要なunitを選定する。全Content Unitの機械的列挙は禁止する。混合unitは必要な意味のみ圧縮し、既存refは責務に照らして選び直してよい。必須意味を落とすための除外は禁止する。選定時は次を確認する。
  - 発動・遭遇・主要作用・主要転換・終端に必要な出来事／行動／帰結。
  - transformation、identity change、人物・対象の最終状態。
  - terminal scene、終端警告、最後の行動や余韻など、結末の意味を決める要素。
  - motif echo（怪異と被作用者の形態・行動・言語等の反復／類似）が意味形成上重要な場合の対応要素。
  - 禁忌・回避・制御規則、予測、実在世界との接続、受容者・社会現実への作用のうち、対象モデルの意味を規定するもの。
  - 対象形を取り違えないために必要な主要形・異伝の差と、原因・正体・結末等の断定可否を左右する主要な留保。
- 分析コードに都合のよい抽象語へ置換して具体的意味を消してはならない。例えば「人格異変」「危害」「変容」とだけ要約して、怪異との類似、身体・行動の具体的変化、最終場面、identityの喪失表現等を落とさない。
- 具体的描写を保持する際もEvidenceを超えて強い存在論・因果へ変換しない。「怪異そのものへ変身した」と確定できない場合は、「怪異と同様の動きをする状態になり、元の人物ではなくなったかのように描かれる」のように、**具体的描写＋認識論的留保**を同時に保持する。
- `summary.narrative` と `summary.structure` は相互補完してよいが、重要な終端・transformation・identity・motif echoをstructureだけへ追いやってnarrativeから消さない。
- 物語型では主要な進行、転換、終端、未解決部分を再構成可能にする。
- 命題型では対象、条件、中心命題、作用または予測、帰結、回避・制御・利用、Evidence境界を再構成可能にする。
- 「語りが途絶える」「その後不明」を死亡・失踪等へ変換しない。
- 不明、資料間競合、後代解釈を導入しないと決定できない事項は無理に閉じない。
- 書誌・参照位置はSource / Evidenceに保持する。

## 3.4. Version Scope

- 初期調査（§5.1〜5.2）ではEntry名・典拠・流通記録に基づき、対象形の暫定境界を設定する。共有核、対象に含める形、比較・来歴・受容としてのみ扱う形を区別し、未確定部分と反証候補を保持する。初期仮説を確定値とみなさない。
- 研究単位はEntryが指す伝承形・流通命題とその意味形成構造であり、典拠の著作・資料そのものではない。最古のまとまった伝承形が確認できる場合も資料全体を採用しない。著作固有の設定は、その伝承形の中心命題・具体的展開・意味形成を規定する根拠がある範囲で採用し、来歴・比較・受容とは区別する。通俗形との関係をEvidenceで説明し、最古の確認点を起源と同一視しない。
- `00_sources.json` と `10_contents.json` 成立後にVersion Scopeを確定する。暫定境界との差を確認し、既存のvariant、content_refs、Summaryおよびversion_scopeの許容フィールドで対象形の具体的内容・除外境界と根拠を追跡可能にする。IDの一致だけでは意味論的な同一性を保証しない。
- 初回Review-readyの確定Scopeをcorrectionの基準とし、以後は根拠と影響を明示した正当な変更のみ引き継ぐ。直前のReview targetで固定された00/10/20と現行の対象形・共有核・Content参照を比較し、必要時は初回targetと変更履歴に遡って、対象形の意味が拡大・縮小していないか確認する。真正な反証、共有核の誤同定、研究目的上必要な境界訂正のみを変更理由とし、有益な詳細の追加だけでは対象範囲を変えない。
- Scope変更時は根拠、変更前後の対象意味・境界、必要性、影響するEvidence/Content/Summary/Analysisを既存の該当記述・rationale・notes等のSchemaが許容する箇所に記録し、影響する下流判断を再検証する。範囲縮小による真の欠陥隠し、理由のない拡張を禁止する。既存Reviewは変更しない。
- 初期形、主要形、後代異伝、派生形の境界をEvidenceに基づいて判断する。
- Scope外variantを消去せず、Content上の存在とAnalysis対象範囲を区別する。
- Version ScopeはD01〜D21の全判定で一貫して適用する。共有核と採用形固有の意味・因果列の役割を既存のversion_scope記述とContentの帰属で区別し、coding rules §6・§18〜22に従ってコードへ写像する。資料やContent Unitの採用はその全細部の採用を意味しない。
- Content作成時には暫定的に再構成対象の伝承形を同定し、主要形と異伝・派生を区別する。Scope確定時にSummaryの対象形・必須の境界との一致を確認する。不一致は§5.5で処理する。

## 3.5. Analysis

- `macro_category` と `entry_type` をEntry内容に基づくcanonical分類として明示する。Notion運用stateへ代替保存しない。
- Version Scope内のContentを対象としてD01〜D21を独立に判定する。
- 理論設計、Parent / Child code system、coding rulesを正とし、本Workflow内でコード定義を再定義しない。
- 各Dimensionはコード値だけで終わらせず、判定根拠と当該伝承における具体的な現れ方を記述する。
- 判定根拠を `10_contents.json` の具体的Contentへ追跡可能にする。
- `D / I / U / NA / C` はcoding rulesに従って判定し、特に不明・非該当・競合の理由を明示する。§3.1の探索終了条件を満たす補助Dimensionは適切なU、確認済み候補への限定、未確認Secondaryの除外を許容する。既知の適格候補・反証を考慮し、コードの意味・確信度の基準は変えない。
- Evidence不足を推測で補完しない。判定可能な値を意図的にUへ逃がさず、未知を不存在と解釈しない。
- Scope外異伝や後代解釈を分析対象へ無断で混入させない。
- taxonomy gapを既存Childや `U` で隠さない。
- 既存分析値との差分照合は独立判定完了後に行う。

## 3.6. Finding correction

- 対象版一致を確認したFindingのみを修正する（§5.8）。Workflow 20 §5.1・§8.0に従い、既存Evidence全体・保存目的・具体的損失を照合し、実質的欠陥を最小限の変更と必要な下流再評価で解消する。
- 根拠不足の主張は、追加調査で維持する必要があるかを理論設計書 §7.1の優先度とWorkflow 20 §8.0で判断する。全Dimensionで、必要な意味を保持した支持範囲への主張限定、帰属訂正、未確認Secondaryの除外、適切なU等で欠陥を解消できるならこれを優先する。伝承本体の必要な意味、必要な比較境界・帰属・確度、既知の反証や判定根拠の削除による合格は認めない。summaryから任意のメタ情報を除くことと、Content layerから必要な意味を削除することを区別する。
- `review_notes` の追加調査提案・非blockingな改善は修正必須項目にしない。旧ReviewのFindingに新契約上の実質的影響がないと判断した場合も、Review履歴やVerdictを改変せず、必要なら正規の再評価・停止手順で扱う。
- 修正前に確定したFindingを対象SHA・Scope・規則・根拠に結び付け、§3.5の独立判定とWorkflow 20 §8・§9.1に従う。過去の修正方向を正解として機械的にコードを反転させない。解消済みの欠陥を理由に再修正せず、新たな実質的影響があれば必要な範囲だけ再評価する。合理的な代替判定や規則自体の曖昧性は根拠を整理し、必要に応じ正規の再Reviewで判断する。
- Review結果を遡及改変しない。上流変更時の下流再評価は§4・§5.8に従う。

### 3.6.1. Creator Response（Workflow 00配下のcorrection）

- 各blocking Findingの現行契約・根拠・materiality・修正範囲を独立に検討する。ACCEPT（受け入れて修正）、PARTIAL_ACCEPT（認める部分を修正し残る異議を示す）、CHALLENGE（根拠付き異議）を区別する。修正しないための自己正当化を認めず、真の欠陥を放置しない。
- 実際のcorrection終了時の最終応答は次のJSON objectのみ。全blocking FindingへartifactとFinding IDで一意に応答する。reasonには適用規則、証拠、修正内容または異議の具体的理由・代替案を簡潔に記録する。対象Review Seq・targetはWF00が実際の入力bundleから付与する。

```json
{"responses":[{"artifact":"00","finding_id":"F001","decision":"CHALLENGE","reason":"適用規則・具体的根拠・代替案"}]}
```

- ACCEPTを含む場合、実質的修正を行う。全blocking Findingに異議がある場合、Canonicalを変更せず再評価を要求できる。異議だけのためにresearch_startedや空commitを作らない。PARTIAL_ACCEPTの場合も必要な修正を省略しない。決定論的validationと通常同期は維持する。
- 応答はReview正本を変更せず、WF00が独立候補固定後に異議だけをReviewerへ提供する。CreatorはReviewを起動・裁定せず、未解決時はWF00のfail-stopに従う。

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

# 5. Execution Procedure — 実行手順

意味論上の判断は§2・§3、実行・停止は§6・§7に従う。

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

- §3.4の暫定境界を対象同定の資料から設定・更新し、§3.1の優先度・探索終了条件に従って典拠を調査する。対象形の必要な意味と識別・反証に必要なScope外情報を優先し、著作全体・補助Dimensionの網羅を目的としない。

## 5.3. Step 2: `00_sources.json` 作成

- 00が今回の作業対象で、Step 0でまだ `research_started: [00]` が反映されていない場合は、編集開始直前に発行し `Status=調査中` を確認する。
- §3.2に従いSource / Evidenceを作成する。
- 作成後 `python -m src.validation.validate_entry <Entry_ID> --through 00` を実行する。
- validation通過後、`00_sources.json` だけをcommit / pushし、Workflow 90を実行する（§6.1）。

## 5.4. Step 3: `10_contents.json` 作成

- 10が今回の作業対象なら、10の実作業開始直前にWorkflow 90へ `research_started: [10]` を発行し、`Status=調査中` を確認する。00作業時のeventを10へ流用しない。
- §3.3に従いEvidenceからContent layer全体を再構成し、次にSummaryと必要なcoverage_refsを作成する。**伝承そのものを要約し、調査結果全体を要約しない。**
- §3.4に従い暫定的な対象形を同定する。
- 作成後 `python -m src.validation.validate_entry <Entry_ID> --through 10` を実行する（00→10の構造・参照整合）。
- validation通過後、`10_contents.json` だけをcommit / pushし、Workflow 90を実行する（§6.1）。

## 5.5. Step 4: Version Scope確定

- 00 / 10成立後、§3.4に従って暫定境界・Evidence・Contentの整合を点検し、Version Scopeを確定する。必要なら00も正規手順で修正し、10を再評価する。対象形と比較形の区別、根拠、Summaryの再構成範囲を確認する。
- 確定ScopeとSummaryが不一致なら、10の正規修正手順で修正し、実作業前のtask-start event、validation、成果物単位commit / push、Workflow 90同期を再実施する。

## 5.6. Step 5: `20_analysis.json` 作成

- 20が今回の作業対象なら、20の実作業開始直前にWorkflow 90へ `research_started: [20]` を発行し、`Status=調査中` を確認する。上流artifactのeventを20へ流用しない。
- §3.5に従いScoped Contentを根拠として全21 Dimensionを分析する。
- 作成後 `python -m src.validation.validate_entry <Entry_ID> --through 20` を実行する（00→10→20全体およびtaxonomy）。
- validation通過後、`20_analysis.json` だけをcommit / pushし、Workflow 90を実行する（§6.1）。

## 5.7. Step 6: Review-ready確定と停止

- 3 canonical artifactのdeterministic validation PASSとWorkflow 90同期を確認し、§5.9の終了条件を満たすReview-readyを確定する。
- **ここでWorkflow 10を終了する。Workflow 20を起動しない。** `review_writer prepare / write`、Review Seq採番、Review JSON生成、Verdict判定も行わない。
- Workflow 00から呼び出された場合は制御をWorkflow 00へ戻す。Review起動・反復はWorkflow 00が決定する。

## 5.8. Step 7: Review返却後のCoder修正

- 本Stepは、既存Review Findingに対するcorrectionとしてWorkflow 10が明示的に実行された場合に適用する。
- Review返却後、最初に通常のWorkflow 90同期を実行する。この同期では `research_started` を渡さない。
- stale Review、control plane更新漏れ、Review対象より新しいCoder成果物、divergenceが検出された場合は修正を開始しない。
- current artifact / control plane post-SHA / latest blocking Review targetがexact一致し、Moderate/Major Findingを持つ修正対象artifactを確定する。Minorは強制修正から除外し、旧Minorは新基準で再Reviewする。上流変更の影響を受けるartifactの再評価・必要な修正は維持する。
- 独立移行前の checkpoint / Review target を照合するときは [Workflow 90 §5.3](0000_workflow_90_sync_controlplane.md#53-step-2-sha-relation取得) の対象版判定を使う。対象版一致が確認できた Finding は現行リポジトリ上の同じ canonical 成果物へ適用する。
- **対象artifactを実際に調査・編集し始める直前**に、Workflow 90へ `research_started: [Artifact...]` を明示して再同期する。
  - optional external adapterを使用する場合は、対象artifactごとに `--research-started <Artifact>` を付けて `python -m src.status_management.sync_controlplane <Entry_ID>` を実行する。
  - Workflow 00経由ですでに同一eventが反映済みでも、重複eventはidempotentなので `PASS` / NOOPを許容する。
- research-start同期が `PASS / UPDATED` の場合だけ修正へ進む。対象artifactのStatusはこの時点で `調査中` でなければならない。
- research-start同期が `BLOCKED / ERROR` の場合はartifactを編集せず停止する。
- §3.4・§3.6に従い、適用可能なFindingと固定Scope・影響範囲を先に照合する。同一根本欠陥はlayer別のFindingを保持したまま、一つの最小修正と必要な下流検証で処置する。既に確認済みの根拠・規則・成果物を再利用し、具体的な欠落・反証・根拠不足の検証に必要な場合だけ再探索する。根拠不足時は支持範囲への限定も検討する。
- `00_sources.json` を修正した場合、`10_contents.json` と `20_analysis.json` への影響を再評価する。下流を実際に変更・再調査する場合、その下流artifactについても作業開始直前に `research_started` を発行する。直前Reviewで受入済みでStatusが `完了` のartifactでも、current artifact / control plane post-SHA / accepted Review targetがexact一致する場合は `完了 -> 調査中` として再オープンできる。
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

# 6. Physical Contracts — インターフェイス・決定論的処理

## 6.1. canonical artifact単位のcommit

- `00_sources.json`、`10_contents.json`、`20_analysis.json` は原則として別commitで確定する。
- 異なるcanonical artifactを同一の成果物確定commitへ混在させない。

## 6.2. version state

- `pre-SHA` / `post-SHA` / Review対象SHAの比較・祖先判定はWorkflow 90およびPythonへ委譲する。
- 同期処理が安全に作業可能と判定した版だけを対象に作業する。

## 6.3. 入出力と副作用

- 外部入力は原則 `Entry_ID` のみ。
- 主要出力: `<Entry_ID>_00_sources.json`、`<Entry_ID>_10_contents.json`、`<Entry_ID>_20_analysis.json`。
- 副作用: canonical artifactのGit commit / push、Workflow 90によるcontrol plane同期およびReview-ready / Review待ち状態の反映。

## 6.4. 依存する正本

**分析定義**

- `docs/00_research_overview/10_urban_legend_analysis_axes_theoretical_design.md`
- `docs/00_research_overview/20_urban_legend_parent_child_code_system.md`
- `docs/00_research_overview/taxonomy_catalog.json` — code ID / Parent / Dimensionのmachine-readable構造正本
- `docs/00_research_overview/30_urban_legend_analysis_coding_rules.md`

**文書体系**

- `docs/00_research_overview/90_ducumentation_metadata.md`

**データ構造**

- `schemas/00_sources.schema.json`
- `schemas/10_contents.schema.json`
- `schemas/20_analysis.schema.json`

**関連Workflow**

- `0000_workflow_00_entry_pipeline.md`
- `0000_workflow_20_review.md`
- `0000_workflow_90_sync_controlplane.md`

## 6.5. 決定論的処理の公開入口

- validation外部入口: `python -m src.validation.validate_entry <Entry_ID> [--through 00|10|20]`。省略時は `20` まで全検証。
- 通常のcontrol plane同期: Workflow 90を介して `python -m src.status_management.sync_controlplane <Entry_ID>`
- 初回生成・Review後修正を問わず、対象artifactの調査タスクへ実際に入る直前にWorkflow 90へ内部イベント `research_started: [Artifact...]` を渡す。optional external adapterでは `--research-started <Artifact>` を使用し、複数artifactはoptionを反復する。
- `research_started` 成功後、対象artifactのStatusは `調査中` でなければならない。
- `schema_validator.py` / `reference_validator.py` / `taxonomy_validator.py` およびstatus management内部モジュールは本Workflowから直接呼び出さない。
- validation failure時はGit確定へ進まない（§7）。

# 7. 停止条件

以下のいずれかに該当する場合は推測で続行せず停止する。

- `Entry_ID` から対象Entryを一意に解決できない。
- Entry境界を確定できない。
- deterministic validationが失敗した。
- Git commit / pushが失敗した。
- Workflow 90がstale Review、checkpoint不整合、divergence等を検出した。
- Review対象版と現在版の対応を確認できない。
- 依存するSchema、coding rules、taxonomy等の正本間に解消不能な矛盾がある。
