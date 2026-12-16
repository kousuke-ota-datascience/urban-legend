# 0. ドキュメント情報

## 0.1. 位置付け

本書は、canonical artifactに対する独立意味論Reviewの正本である。Workflow 10とは独立して起動され、Review cycleの実行と保存を担う。

## 0.2. 設計原則

- Reviewerはcanonical artifactを直接修正しない。
- ReviewerはNotion control planeを直接更新しない。
- Schema / deterministic invariantの検査はPythonへ委譲し、Reviewは意味論に集中する。
- Review対象版は開始時にcommit SHA / blob SHAで固定する。
- 過去Review・旧Excel・既存コードを正解としてReviewしない。
- Review結果の正本はGit上のJSONとする。
- canonical JSONの構造は**Schema上のフィールド監査母集団**を定める。一方、semantic completenessの監査母集団は既存JSON要素に限定せず、Source / Evidence / Content間で保持されるべきsalient meaningを含む。
- Review JSONのartifact固有Schemaに定義された必須check・監査証跡を省略しない。
- Workflow 20の実行契機は、ユーザーによる明示実行またはWorkflow 00からの呼出しに限定する。Workflow 10から暗黙に起動しない。
- Reviewタスクの実行中Statusは初回Review / re-reviewとも `レビュー中` に統一し、その遷移はWorkflow 90の明示的 `review_started` eventでのみ行う。

# 1. 目的と責務

## 1.1. 目的

`00_sources.json → 10_contents.json → 20_analysis.json` の連鎖について、EvidenceからContentへの再構成とContentからAnalysisへの判断が意味論的に妥当かを独立に評価する。

## 1.2. 担う責務

- Source / Evidenceの品質・関係・最古確認・不確実性を確認する。
- EvidenceがContentを支持しているか確認する。
- summaryの対象伝承本体の情報保存性・再構成可能性と、Content layer全体の必要な情報保存・分析可能性を区別して確認する。
- 初期形、後代異伝、最古確認、起源の区別を確認する。
- Version Scopeの妥当性を確認する。
- `macro_category / entry_type` がEntry内容と整合するか確認する。
- D01〜D21の意味論的妥当性を確認する。
- sense-making / 因果構造の整合を確認する。
- semantic traceabilityを確認する。
- Findingを根拠・影響・修正方向とともに記録する。

## 1.3. 担わない責務

- JSON Schema validation。
- required field / ID重複 / cross-reference / Parent-Child等の機械的検査。
- control planeの同期・修復。
- Review対象artifactの修正。

# 2. インターフェイス

## 2.1. 入力

- 原則 `Entry_ID` のみ。
- Review開始時に対象Entryのcanonical artifactと対象SHA / blobを内部で固定する。

## 2.2. 出力

- Review結果の正本はGit上のJSONとする。
- 保存先は `reviews/10_each_lore/<Entry_ID>/` とする。
- 1成果物につき1 Review結果ファイルを生成する。
- 命名は `Review_<Entry_ID>_<Artifact>_<Review_Seq>.json` とする。
- `Artifact` は `00 / 10 / 20` のいずれか。
- 同一Review cycleでは対象artifact間で同じ `Review_Seq` を共有する。
- Review JSONはartifactに応じて次のSchemaに準拠する。

```text
Review_<Entry_ID>_00_<Review_Seq>.json -> schemas/review_00_sources.schema.json
Review_<Entry_ID>_10_<Review_Seq>.json -> schemas/review_10_contents.schema.json
Review_<Entry_ID>_20_<Review_Seq>.json -> schemas/review_20_analysis.schema.json
```

- `schemas/review_common.schema.json` は共通 `$defs` のみを提供し、単独のReview validation targetにはしない。
- Review JSONからMarkdown viewを生成する処理はReview cycleの必須工程に含めない。
- 人から明示的な変換指示があった場合のみ `src/rendering/render_review.py` を実行する。
- 生成Markdownはderived viewであり、Review完了条件・Verdict・control plane状態には影響しない。
- 旧Review JSONを上書きせずappend-onlyで追加する。
- Review Seq採番、対象SHA / blob固定、Verdict集約、save-time Schema validation、append-only書込は `src/reviewing/review_writer.py` に委譲する。
- Reviewerが作成するのはartifact固有のsemantic bodyのみとし、`schema_version / entry_id / artifact / review_seq / target / verdict` はPythonが付与する。
- 新規Review cycleはwriterが `schema_version=1.2` を付与する。1.0 / 1.1 は旧Severity規則としてread compatibilityを維持し、1.2は1.1の必須gateを継承する。旧Minorは新基準で再Reviewするまで受入不可。旧Reviewの上書きは禁止。

## 2.3. 実行契機

Workflow 20を開始してよいのは次のいずれかの場合だけとする。

1. ユーザーがWorkflow 20の単独実行を明示的に指示した場合。
2. Workflow 00がE2E状態分類に基づきWorkflow 20の実行を決定し、呼び出した場合。

- Workflow 10単独実行がReview-readyへ到達したこと自体は、Workflow 20の実行契機ではない。
- Workflow 20はFinding確定後にWorkflow 10を自動起動しない。Workflow 00配下のE2E実行では制御をWorkflow 00へ戻し、correction開始と再Review順序はWorkflow 00が決定する。

# 3. Review開始条件

- 対象canonical artifactをGit上で一意に固定できること。
- `python -m src.validation.validate_entry <Entry_ID>` がPASSしていること。
- 最初にWorkflow 90を**通常同期**として実行し、Review対象版を阻害するcontrol plane不整合がないことを確認する。この同期では `review_started` を渡さない。
- Review開始時に内部処理として `python -m src.reviewing.review_writer prepare <Entry_ID>` を実行し、00 / 10 / 20の対象commit SHA / blob SHAと次の共有 `Review_Seq` をcycle snapshotとして固定する。
- prepare時点でcanonical artifactに未commit差分がある、既存Review履歴がSchema不正・不完全cycleである、対象SHA / blobを固定できない場合はfail-stopとする。
- **prepare成功後、semantic Reviewへ入る直前**にWorkflow 90へ `review_started: [00, 10, 20]` を渡す。
  - optional external adapterでは各artifactについて `--review-started <Artifact>` を反復指定する。
  - Workflow 90が `BLOCKED / ERROR` の場合、semantic Reviewへ進まない。
  - Workflow 90が `PASS / UPDATED` の場合、00 / 10 / 20のReview対象行がすべて `Status=レビュー中` であることを確認する。
- 初回Reviewでは通常 `レビュー待 -> レビュー中`、修正後re-reviewでは `再レビュー待 -> レビュー中` となる。
- 同一Review cycleは00 / 10 / 20の完全な3点セットであるため、修正されなかったartifactが直前Review `Pass` により `完了` のままでも、current版と直前Review targetがexact一致する場合は `完了 -> レビュー中` を許容する。
- この遷移用の直前 Review 照合には [Workflow 90 §5.3](0000_workflow_90_sync_controlplane.md#53-step-2-sha-relation取得) を使う。新しい cycle の freeze には現行 Git の commit SHA / blob SHA を使う。
- semantic Review中はprepareで得たcycle snapshotを保持し、対象版を後から読み替えない。
- Review中にcanonical artifactが更新された場合はtarget freeze違反であり、Workflow 90の `artifact_changed_during_review` 等によりfail-stopする。

## 3.1. Review実行順序

Blind Decodeへの情報漏洩とlayer bypassを避けるため、同一cycleは原則として次の順で実施する。

1. `prepare` 後、`10_contents.json` の `summary.narrative + summary.structure` **だけ**でReview 10 Blind Decodeを作成し、その記述を固定する。
2. Review 00でSource → Evidenceの妥当性とsalient information completenessを監査する。
3. Review 10でEvidence → Contentのcoverage population completenessを監査し、その後に `coverage_refs` 集合内部のLOSS監査、Reference Story、P01〜P12、Analysis Invarianceを行う。
4. Review 20で**Scoped Contentだけを意味論的根拠**としてContent → Analysisを監査する。

後段でSource / Evidenceから新しい事実を発見しても、Blind Decodeを遡及修正しない。上流layerのomissionとしてFinding化する。


# 4. Review 10: Summary Reconstruction / Coverage Population Review

## 4.1. Blind Decode

- `10_contents.json` の `summary.narrative + summary.structure` だけを入力として、**対象伝承そのものの具体的展開・命題・構造**を再構成する。調査史・流通史・学説史の復元を主目的としない。
- Blind Decode中は `summary.coverage_refs` のID列、`content_units / variants / uncertainties`、Evidence、Sourceを参照しない。ID列や既知の伝承知識からReference Storyを補ってはならない。
- 再構成はAnalysis用抽象概念に縮約せず、「誰／何に、具体的に何が起き、どう変化し、どう終わるか」を記述する。
- transformation、identity change、terminal scene、motif echoがsummaryに存在する場合は、具体的意味として再構成する。
- Blind Decodeは後続監査を読む前に固定し、後から修正しない。

## 4.2. Coverage Population / Salient Content Completeness

Blind Decode固定後、`00_sources.json` のEvidenceと `10_contents.json` のContent層を比較し、**coverage_refsに入った集合の正しさではなく、Content母集団そのものの完全性**を監査する。

- `summary.coverage_refs` や既存 `content_units` の個数を監査母集団の上限としてはならない。
- 母集団は、Evidenceに存在し、理論設計書 §7.1と本書§8.0の保存目的別基準に照らしてContent layer全体で保持すべき情報とする。対象伝承本体の具体的意味に加え、必要な比較異伝の同定・差異・帰属・留保、対象Scopeの必要な来歴・受容・分析根拠も含む。summaryの保存対象より広く、両者を同一視しない。
- 少なくとも次をsalient候補として確認する。候補に該当するだけではsalientとは限らない。§8.0の優先度・保存目的・実質的影響の基準で選別する。
  - 人物・主体の役割、対象
  - 具体的イベント列・順序・反復・遅延・継続
  - 識別に必要な名称・形態・固有の物
  - 発動・作用条件、規則、禁忌
  - 具体的作用・帰結・terminal state
  - 回避・対処・封印・管理・利用
  - 未解決終端・所在不明・不確実性
  - 誰が何を知る／秘匿する等の情報保持構造
  - 地理アンカー
  - variantを分けるdetail、成立時点と後続付加の境界
- Evidence上salientなのに対応するContent Unit、variant、uncertainty等が存在しない場合、**summary LOSSではなくEvidence → Contentの抽出不足**として `checks.salient_content_completeness=FINDING` とし、`salient_content_completeness` Findingを作成する。
- `coverage_audit` の全件が `NONE` でも、Content母集団に欠落があればReview 10全体はPassにしない。
- genericな上位概念（例: 「危害」「変容」「管理」「情報統制」）は具体情報の併記には使えるが、上記salient detailを置換してはならない。
- Source上のsalient information自体がEvidence化されていない場合はReview 10でSourceから直接補完せず、Review 00の `salient_evidence_completeness` Findingとして扱う。
- 同一年・成立直後の資料でも、原投稿、追加報告・追加聴取、参加者推論、後続再話・検証は、意味・時系列・確度が異なる場合は別の情報層として区別する。

## 4.3. Salient Coverage Audit

- Population completeness監査後に `summary.coverage_refs` を読む。§4.2で確認したContent全体から、Workflow 10 §5.4のsummary責務に必要な意味がcoverage_refsに正しく含まれるかを確認する。必要な意味をref集合から除外している場合はNarrative Reconstruction / summary reconstructionの欠陥としてFindingとする。Content母集団自体の欠落とは区別する。
- 各 `coverage_ref` が指すContent unitを1件ずつ確認し、summaryの責務に必要なsalient meaningが固定済みBlind Decodeから復元できたかを監査する。
- 各refについて `content_ref / salient_meaning / blind_reconstruction / difference` を記録する。必要な意味に限り `NONE / LOSS / CONFLICT` を判定する。任意の流通・受容史、書誌・学説史・比較詳細等は適切なlayerに残っていれば、summaryでの未再掲だけではLOSSとしない。既存refにsummaryで保持すべき意味がない場合も監査行を省略せず、理由を記録して `NONE` とする。
- **Analysisを再構成できるかどうかとは独立に判定する。** 分析コードが同じでも、対象伝承の具体的終端、transformation、identity、motif echo、必要なvariant境界等が失われていれば `LOSS` とする。
- summaryが実際に記載した主張の誤りやEvidence上の留保の不当な強化は `CONFLICT` とする。任意の情報であることは誤記を許容する理由にならない。
- `coverage_refs` の全件が監査対象であり、人手で別のアンカー集合を後から選んで代替してはならない。
- 本監査は集合内部のsummary LOSS / CONFLICTを扱い、summaryに必要なrefの選定漏れはNarrative Reconstructionで別途確認する。§4.2のContent母集団の欠落とは別判定とする。

## 4.4. Reference Story

- Coverage Audit後に `content_units / variants / uncertainties` を参照し、基準となるReference Storyを再構成する。
- Reference Storyは現行Content layerから独立に再構成した対象伝承本体の具体的意味・展開・構造を基準とし、summary責務に必要な不確実性・variant境界も保持する。比較異伝・周辺来歴情報の詳細や補助Dimensionの根拠は§4.2・§5.2・§6で別途監査し、対象伝承の理解・重点Dimensionの意味構造・必要な境界や留保に不可欠でない限りReference Storyへの再掲を要求しない。
- Evidence / Sourceにしか存在しないdetailをReference Storyへ直接再導入してContent欠落を隠してはならない。必要なら4.2のFindingとして上流修正へ戻す。

## 4.5. Structural Probe

少なくとも以下をP01〜P12として全件確認する。

- P01 primary actors / roles
- P02 affected targets
- P03 trigger / entry
- P04 cause / agent
- P05 mechanism / action
- P06 state transition
- P07 order / repetition / delay / continuation
- P08 conditions / rules / taboos
- P09 avoidance / control / use
- P10 terminal state
- P11 unresolved / unknown
- P12 initial / later / major variant boundaries

P01〜P12の全件監査は維持する。各Probeは対象伝承の具体的意味とsummary責務に必要な境界・留保についてBlind DecodeとReference Storyを比較する。P12では対象形を識別する必要な差を確認するが、比較異伝全体の再構成や流通年代・媒体史の細部は要求しない。補助情報でも必要な具体的意味の欠落ならFindingとし、任意の未再掲はFindingにしない。

## 4.6. 二層判定

Review 10では次を独立判定する。

1. **Narrative Reconstruction** — summaryだけから対象伝承本体の具体的展開・命題・構造と必要な境界・留保を再構成できるか。
2. **Analysis Reconstruction / Invariance** — summaryから重点Dimensionの対象モデルの意味構造を再構成できるか（§7）。

- Narrative Reconstructionでsummary責務に必要な意味の `LOSS / CONFLICT`、必要なcoverage refの選定漏れがある場合、Analysis ReconstructionがPASSでもsummary reconstructionはPASSにしない。
- 「重大な異変」「危害」「変容」等の抽象語だけでAnalysis codeを再構成できても、対象伝承の重要な具体的終端・identity変化・怪異との類似が消えている場合はFindingとする。
- 比較異伝・来歴情報のうちsummary責務に不可欠な意味・帰属・留保の欠落や誤記はFindingとする。それ以外の未再掲はContent layer全体の必要な保存性・分析可能性と別に扱い、summary LOSSとはしない。
- 4.2のpopulation completenessはこの二層判定より上流のgateであり、ここがFINDINGならcoverage集合内部が完全でもReview 10全体はPassにならない。

## 4.7. 比較と保存

- Blind DecodeとReference Storyを比較する。
- `Review_*_10_*.json` には `blind_decode / reference_story / probes[P01-P12] / analysis_invariance / coverage_audit / verdict` を保存する。
- schema v1.1以降では `checks.salient_content_completeness` を必須とし、notesに監査したEvidence母集団と欠落有無の根拠を残す。比較異伝・周辺来歴情報の必須性は§8.0に従い、必要な意味が既存記述で足りる場合はその根拠を記録する。
- `checks.narrative_reconstruction` は具体的伝承再構成、`checks.summary_reconstruction` はsummary全体の再構成性、`checks.structural_probe` はP01〜P12の状態を表す。
- `summary.coverage_refs` を持つ対象では、`coverage_audit` はcoverage refsと完全一致しなければならない。
- `coverage_audit` に `LOSS / CONFLICT` が1件でもある場合、`reconstruction.verdict` は `FINDING` とし、対応Findingを残す。
- `reconstruction.verdict` はsummary reconstruction内部の判定である。必要なcoverage refの選定漏れ、Narrative Reconstruction・Probe・Analysis Invarianceの実質的欠陥がある場合は既存の対応checkとFindingを整合させて `FINDING` とする。population completeness Findingがある場合、`coverage_audit` が全件 `NONE` で `reconstruction.verdict=PASS` でも、Finding集合から算出されるReview 10全体のVerdictはPassにならない。


# 5. Review 00 / 10: Evidence・Content Review

## 5.1. Review 00: Source → Evidence

- Source種別・資料同定・参照位置が妥当か。
- Sourceと既存Evidenceの対応、quote / paraphraseの扱いが妥当か。
- 一次資料との関係を誤認していないか。
- 「最古確認」と「実際の起源」を混同していないか。
- 一次未発見、二次のみ、競合、後代付加可能性、確認不能等の不確実性を保持しているか。
- **既存Evidenceの正しさだけでなく、Source上のsalient informationがEvidence層から脱落していないかを監査する。**
- 全Sourceについて既存Evidenceの支持・帰属・確度と未抽出情報を独立に監査する。salient候補は4.2、必須性は§8.0の保存目的別基準に従う。候補であること、未抽出であること、追加すれば有益であることは、いずれも単独ではFindingの成立を意味しない。
- **未抽出情報の必須性判定**: 候補ごとに次の順序で照合する。
  1. Sourceの該当箇所と意味・帰属・確度を特定し、凍結された既存Evidence全体（関連する別unitを含む）から復元できる意味・帰属・確度を確認する。単一unitの文言一致や逐語再現を要求しない。Source本文または下流artifactにあるだけではEvidenceの代用としない。
  2. 当該情報に適用される保存目的と関連Dimensionの優先度を特定する。対象伝承本体・重点Dimensionに必要な具体的意味、比較異伝の必要な差異・同定・帰属・留保、補助Dimensionの現行判定を支持・検証するために必要な情報を区別する。
  3. 未抽出のまま既存Evidenceだけを用いる場合、どの必要な再構成・比較・既存主張の検証・必須判断・留保が成立しない、または誤って成立するかを具体的に示す。補助Dimensionでは合理的な探索後の判定限定・U・未確認Secondary除外で妥当性を保てるかを確認し、追加媒体・別解が確認可能というだけでは必須としない。追加情報そのものを復元できないという循環的説明では足りない。Analysis codeが不変でも、必要な具体的意味・異伝差・帰属・確度の損失はFindingとする。
  4. 必要な欠落が確認できた場合は、その損失を解消する最小修正と必要な下流再評価を示し、schema v1.1以降の `checks.salient_evidence_completeness=FINDING` として対応Findingを作成する。既存主張の根拠不足を主張限定で解消できる場合は、該当checkでその最小修正を示し、不要なEvidence追加を要求しない。
- 既存Evidenceで保存目的を満たす場合、または追加情報の必須性を立証できない場合は、その候補だけを理由にcheckをFINDINGにしない。任意の描写・中間段階・比較形の追加場面・周辺文脈は、必要に応じて `review_notes` に分離する。ただし、資料取得不能は意味保存の確認と同一視しない。監査範囲・取得制約を記録し、根拠不足・新たな反証・誤帰属・過剰な確度は対応する既存checkで独立に判定する。過去のPassやFindingを自動継承せず、再Reviewでも全件監査と同じ基準を維持する。
- 原投稿、追加報告・追加聴取、参加者推論、後続再話・検証は、同時期資料であっても出所と認識論的地位が異なる場合に一括化しない。

## 5.2. Review 10: Evidence → Content

- Content主張が参照Evidenceによって実際に支持されるか。
- 4.2および§8.0に従い、Evidence上salientな情報のContent化漏れを独立監査する。比較異伝の必要な差異・共有核・留保や、対象Scopeの来歴・解釈・必須判断に必要な情報を保持する。Source / Evidenceの付随情報をContentへ一律に再掲しない。
- 後代設定を初期形へ遡及していないか。
- 不明・資料間競合・確認不能を不当に閉じていないか。
- Content層へAnalysis判断が混入していないか。
- variant境界がEvidenceと整合するか。
- Review 00で見つかったSource → Evidence omissionを、Review 10がSource直読で補って「Contentは十分」と判定してはならない。上流修正後に再評価する。


# 6. Review 20: Content → Analysis Review

## 6.1. 基本Review

- `macro_category / entry_type` がEntryのContentと意味論的に整合するか。
- Version ScopeがScoped Contentに照らして妥当か。
- D01〜D21の判定がcoding rulesとScoped Contentに整合するか。共有核と採用形固有の構造の役割を区別し、coding rules §6・§18〜22に従う。D12/D13/D15の主因果列とD16の主帰結に至る時間編成を同じ対象構造に対応させ、後続列の具体性だけを理由にPrimaryの変更を要求しない。固有の構造をコード化しない場合も必要な意味・帰属の保持を確認する。
- rationaleが参照Contentを実際に支持しているか。
- manifestationがコード定義の言い換えではなくEntry固有のContent記述か。
- `D / I / U / NA / C` のstatus理由がScoped Contentの支持強度に即しているか。
- taxonomy gapを不適切に既存コードへ押し込めていないか。

## 6.2. Content Layer Bypass禁止

- Review 20のAnalysis正当化に利用できる意味論的事実は、**Version Scopeに属するContent layerで表現されていること**を必須とする。
- Source / Evidenceに存在してもScoped Contentに存在しない具体情報を、rationale、manifestation、status、Version Scope、sense-making model、Dimension判定へ直接再導入してはならない。
- Evidence参照は、Contentの支持強度・不確実性・上流omissionを監査する補助証跡としては利用できるが、Contentにない意味を新規に供給する根拠としては利用しない。
- Analysisを正当化するためにSource / Evidence固有detailが必要だと判明した場合、Review 10のomission / semantic traceability Findingとして上流へ戻し、Content修正後にReview 20を再評価する。
- schema v1.1以降では `checks.content_layer_bypass` を必須とする。bypassを検出した場合は `content_layer_bypass` Findingを作成し、Review 20をPassにしない。

## 6.3. 必須Critical checks

以下は一般的なDimension Reviewへ埋没させず、`Review_*_20_*.json` の個別必須checkとして全件記録する。

- `content_layer_bypass`: Source / Evidence-only情報をScoped Contentを飛ばしてAnalysis正当化へ使用していないか。
- `d12_d13_d15_causal_chain`: D12作用対象 → D13作用・機序 → D15帰結の因果列がContentと整合するか。
- `d18_scope_independent_x_evidence`: D18でL3相当を選ぶ場合、Version Scope内に独立したX Evidenceがあり、かつ必要な意味がContentへ反映されているか。
- `d19_publicability_vs_national_distribution`: 公開可能性・公開媒体の存在を全国流通と誤同一視していないか。
- `d20_missing_info_vs_no_one_knows`: 情報が確認できないことを `NO_ONE_KNOWS` と誤同一視していないか。
- `d21_reality_anchor`: Evidence資料の実在性とScoped Content内の現実アンカーを混同していないか。
- `evidence_confidence_ceiling`: Analysisの確信度がEvidence / Contentの支持強度を超えていないか。
- `entry_classification`: `macro_category / entry_type` がEntry内容と整合するか。

## 6.4. Sense-making再構成

- 20_analysisの判定を読むだけで済ませず、Reviewer自身が**Scoped Contentから**意味形成・因果モデルを再構成する。
- 特にD07〜D10は既存のcanonical codeを起点に逆算せず、Scoped Contentから `D07 → D08 → D09 → D10` の関係を独立に再構成したうえでcanonical Analysisと比較する。
- `Review_*_20_*.json` の必須 `sensemaking_reconstruction` に、`model / content_refs / dimension_refs / status` を保存する。
- `evidence_refs` を補助証跡として持たせる場合も、そのEvidenceにしか存在しないdetailをmodelへ追加してはならない。Content不足なら `content_layer_bypass` / Review 10 omissionとしてFinding化する。
- 再構成結果は新たなcanonical Analysisではなく、20_analysisの意味論を検証した監査証跡である。

### 6.4.1. Sense-making Reviewで参照する文書の役割

D07〜D10を中心とするsense-making Reviewでは、参照文書の責務を次のように分離する。

- `docs/00_research_overview/80_appendix/20_what_is_sense_making.md` は、**何を見るべきかを理解するための理論レンズ**（conceptual guardrail / theoretical lens）として用いる。sense-makingの概念的誤読や、D07 / D08、D09 / D10、D08 / D11等の境界混同を防ぐために参照するが、**normative codebookとして扱わない**。
- D07〜D10を含む各Dimensionの概念定義・次元境界は `docs/00_research_overview/10_urban_legend_analysis_axes_theoretical_design.md` を正とする。
- Parent / Child / Valueの測定体系は `docs/00_research_overview/20_urban_legend_parent_child_code_system.md` を正とする。
- `docs/00_research_overview/30_urban_legend_analysis_coding_rules.md` は、**Evidence / Scoped Contentから具体的コードへ到達し、最終的にどう判定するかの操作規則**として用いる。
- Reviewerはsense-making補足文書を理論レンズとしてScoped Contentを読み、意味形成モデルを独立再構成する。その後、theoretical designで概念境界、taxonomyで候補値、coding rulesでinclude / exclude・Primary / Secondary・`D / I / U / NA / C` を確認し、canonical Analysisとの一致・不一致を判定する。
- coding rulesとの形式的一致だけをもってPassとしてはならず、理論上別の問いを同一視していないか、またcanonical codeに引かれてScoped Contentの意味を読み替えていないかを監査する。


# 7. Analysis Invarianceと判定順序

- Analysis Invarianceは、**完全性監査済みのScoped Content**に対し、summaryが重点Dimension（D07〜D18・D21）に関わる対象伝承の意味形成・因果・予測・行動・作用レイヤー・実在世界との接続の構造および必要なScope境界・留保を実質的に保持するかを確認する。
- D18の現実側の作用やD21の接続を規定する意味は必要な範囲で保持するが、調査報告の回答内訳・媒体・到達範囲・書誌等の付随情報のsummary再掲は要求しない。補助Dimension（D01〜D06・D19〜D20）のコードと根拠は§6でScoped Content全体から検証する。補助情報が重点Dimensionや対象形の意味を規定する場合は必要な部分をsummaryに含める。
- Source / Evidenceにのみ存在する情報をsummary側・Analysis側へ補ってInvarianceを成立させてはならない。必要情報の欠落はReview 00 / 10のomissionとして扱う。InvarianceのPASSはNarrative ReconstructionやContent全体の完全性の代替ではない。
- 重点DimensionおよびVersion Scope / variant boundaryについて、summary単独で何が復元可能かを確認する。補助Dimensionについては既存主張・根拠の全体監査を維持し、summaryへの未再掲のみをInvarianceの不合格理由にしない。
- Review 10の `reconstruction.analysis_invariance` とReview 20の `checks.analysis_invariance` を監査証跡として残す。

判定順序と責務は次の通りとする。

1. **Review 00 semantic completeness**: Source → Evidenceのsalient omission。
2. **Review 10 population completeness**: Evidence → Contentのsalient omission。
3. **Review 10 coverage audit / Blind Decode**: 既存coverage_refs集合内部のsummary LOSS / CONFLICT。
4. **P01〜P12 / Narrative Reconstruction**: 対象伝承本体とsummary責務に必要な意味・境界・留保が再構成可能か。必要なcoverage refの選定漏れも確認する。
5. **Analysis Invariance**: summaryが重点Dimensionの対象モデルの意味構造を保持するか。
6. **Review 20 Content → Analysis**: Scoped ContentだけでAnalysisが正当化され、layer bypassがないか。

上流gateがFINDINGでも後続監査を実施して追加Findingを得ることはできるが、後続層が上流欠落を直接補完してPassへ戻してはならない。

# 8. FindingとVerdict

## 8.0. 今回の審査対象と追加調査

**Scope gate（各layerのmateriality判定の前提、§4〜§7に適用）**

- §4.1のBlind Decodeは既存の入力制限で先に固定する。その後、凍結された00/10/20のEvidence、variant、Content参照、Summary、version_scopeから、実際に対象とする形・共有核・比較形の境界を独立に復元し、その根拠と整合性を検証する。Scopeの宣言を無条件に正とせず、IDの一致や文言だけで範囲同一と判断しない。
- Finding候補ごとに、対象形の必要な意味・判断に関係するか、Scope外でも対象同定・必要な比較境界・反証・既存主張の検証に必要かを確認してから、以下の保存目的・materiality gateを適用する。採用した著作・資料・異伝・Content Unitは研究単位そのものではなく、その全詳細の網羅を要求しない。対象伝承に必要な範囲を独立に判定し、広すぎる既存Scopeも根拠と影響を示して訂正対象とできる。
- 著作の出発点としての位置づけだけで著作固有の全内容を必須化しない。反対に著作固有という理由だけで対象形に必要な因果・条件・帰結・留保を棄却しない。対象の意味や識別・共有性を構成する根拠で判断する。根拠のない対象の拡大・縮小、必須意味の除外、ScopeとSummary/Analysisの実質的不一致は、具体的影響と根拠を示してFindingとする。範囲変更を要求する場合は必要な境界訂正または反証と影響範囲を示す。
- §9.1の履歴照合は独立監査後にのみ行う。過去の対象範囲や結論を独立Reviewerへ渡さない。

- 審査対象は凍結された3成果物、そこで扱うVersion Scopeと必要な比較異伝、および判定に必要な典拠とする。理論設計書 §7.1の優先度（最重要D07〜D10、重要D11〜D18・D21、補助D01〜D06・D19〜D20）を調査深度・追加調査の必要性・保存必須性・materialityに適用する。全21 Dimensionの判定、正確性、証拠の支持強度、既知の反証に対する基準は同じである。
- **探索の終了条件**: Workflow 10 §5.2と同じ条件で判断する。重点Dimensionと対象伝承の具体的意味・必要な比較境界は積極的に検証し、合理的に必要な探索を尽くしても決まらない場合は根拠と留保のあるU等を正常とする。補助Dimensionでは合理的な探索で支持される判定または不明・未確認を受け入れ、対象Scope・重点Dimension・既存主張の妥当性に影響しない網羅的な外部探索を要求しない。
- **保存目的別のsalientness**: 情報の必要性は資料の年代・内外ではなく、対象伝承と判断における役割、および保存先layerで判定する。
  - 対象伝承本体: 意味形成核、具体的事象・構造・順序・作用・帰結・留保の再構成に必要な情報。Analysis codeに影響しなくても必要な具体的意味は保持する。summaryに必要な範囲は§4・§7に従う。
  - 比較異伝: 同定・共有核・識別に必要な差異・Scope境界・帰属と確度に必要な情報をContent layer全体で保持する。追加の学説・全展開は一律に要求せず、summaryには対象形の理解に不可欠なものに限る。
  - 周辺・来歴情報: 対象Scopeの同定、必要な分析判断・留保、現行主張の検証に必要な範囲で適切なlayerに保持する。確認できる流通媒体を追加探索して網羅する義務や、受容史・学説史をsummaryへ再掲する義務はない。Family一般の知見・案内・受容の存在を対象Scopeの主な拡散回路・順位の証明と同一視しない。
  - 補助情報でも対象伝承の具体的意味、重点Dimension、Scope同定・必要な留保に不可欠なら必須であり、Scope外・後代であることだけで棄却しない。
- **Findingとblockingの区別**: §8.1のMinorは、根拠のある現行記述の具体的欠陥であっても、必要な意味・必須判定・比較・支持強度を損なわないことを示せる場合に成立する。以下のmateriality gateは実質的欠陥（Moderate以上）と必須追加調査の判定に適用し、任意の詳細化をMinorに昇格させない。
- **Findingの成立要件（materiality gate）**: ①対象layer・現行箇所と保存目的（または適用規則）を特定し、②根拠と既存記述を比較して、必要な意味・比較可能性・主張・必須判定・留保の何が復元できない／誤っているかを確認し、③未修正の場合の具体的な損失・誤読・判定上の影響と、④それを解消する最小限の修正方向を示す。既存の当該layerの記述全体で必要な意味が復元できるなら、任意の詳細化・別表現・完全逐語再現はFindingにしない。単にProbe候補に該当する、追加可能、より具体的、別解釈も可能というだけでは足りない。発動条件・帰結・必要なvariant差・実質的な留保の欠落や誤りは、Analysis codeが同じでもFindingとなる。
- **欠落候補の反実仮想テスト（全layer）**: 追加候補なしの現行記述（必要なら主張を証拠の支持範囲に限定した記述）から、対象伝承のどの具体的な中心命題・主要転換・条件・作用・帰結・意味形成関係・必要な識別・留保・必須判定が失われるかを示す。候補detailそのものが復元不能という説明やDimensionへの単なる関連だけでは成立しない。現行主張が誤る場合は、追加調査なしの最小訂正で足りるかを先に判定する。必要な具体的意味の欠落はコード不変でもFindingとする。Review 00では§5.1のEvidence全体との対比を用いる。
- **比較・詳細探索の停止**: 既存のEvidenceで対象形との必要な差異・帰属・留保が成立し、現在の最古確認・境界・他の必須判断を支持できるなら、さらなる先行例・翻訳差・著作の追加場面を必須探索しない。追加候補による現行主張の反証・境界の実質的変更・必要な意味の欠落が具体的に成立する場合は例外とする。
- **layer責務と最小記載**: Source / Evidenceは外部証拠の正本、Content layer全体は必要な具体的意味・比較・来歴・分析根拠の正本とする。summaryはそのうち対象伝承本体の再構成に必要な意味の圧縮とし、補助Dimensionの根拠、任意のメタ情報の未再掲だけではFindingにしない。上流にあることだけで必須の下流意味の欠落を許容しない。coverage_refsの選び直しはsummary責務に照らして認めるが、必要な意味の除外・Content削除による欠陥隠しは認めない。同じ根本欠陥は各checkの責務と必要な修正を区別する。
- **re-reviewの範囲**: 独立した全3artifact監査と同一の合格基準を維持する。明示的なScope変更がない限り修正を契機に審査範囲を広げない。新たなFindingも同じmateriality gateを満たす場合に限る。重大な反証や必要な欠落を新たに確認した場合は、独立Reviewとして記録する。
- 既存主張の妥当性や必要な再構成・分析の結論に影響しない追加資料、周辺の比較事例、調査の候補、任意の改善は、必要な場合のみ `review_notes` に「追加調査提案（Research suggestion）」として簡潔に記録する。提案だけで check を `FINDING` にしたり、Verdict を変えたりしない。過去に提案したことや調査上有益であること自体を昇格理由とせず、新証拠による現行主張の反証、必須判断に必要な欠落の具体的立証など、同じmateriality gateを満たすときだけFinding化する。実在する局所欠陥（Minor）と欠陥でない任意改善を混同しない。Minorは§8.1で定める研究上の影響に基づく場合のみ非blockingであり、必要な意味の欠落を許容する規則ではない。Findingが必要な欠陥の見逃しを許容せず、追加調査の完全網羅も求めない。
- 凍結版の主張を覆す根拠や必須判定に必要な欠落が確認できた場合は、未登録の典拠から判明した場合もFindingとする。史料上確定できないことは適切な留保とともに記録されていれば、それ自体をFindingとしない。
- **補助Dimensionの判断例**: D03で対象Scopeの書籍・Webでの流通が支持され、雑誌・TVの対応が未確認なら、coding rulesに従い確認済みの媒体のみを採用してよい。Secondary枠が空いていること、未確認媒体が存在し得ることはFindingではない。ただし、既に把握した適格候補を無視する、未確認媒体を確認済みとする、誤ったPrimaryを採用する場合はFindingとする。
- **修正方向**: 根拠不足の主張は、必須性に応じた追加調査のほか、支持範囲への限定、未確認Secondaryの除外、適切なU等で修正できる。特に補助Dimensionで後者が十分なら優先する。誤り、真正な反証、必要な意味・帰属・比較・留保の欠落を優先度や調査終了を理由に見逃さず、U等でtaxonomy gapを隠さない。

## 8.1. Finding

コード判定に関するmateriality gateでは、次を区別する。

- **実質的欠陥**: 現行判定がScope、証拠、操作規則、必要な意味情報のいずれかに照らして許容できない理由を示す。該当規則・Content、現行判定の誤り／欠落と比較・再構成への具体的影響、必要な修正を記録してFindingとする。真の欠落・反証を検出する既存semantic completeness gateは維持する。
- **合理的な代替判定**: 別のChildや表現も妥当というだけではFindingにしない。現行判定も操作規則と証拠に照らして許容でき、必要な意味が保存されるなら、任意の提案は既存`review_notes`へ分離する。checks / Verdictを変えない。
- **規則自体の曖昧性**: 証拠の競合・不足と、定義やtie-breakの不足を区別する。比較可能性に影響する分類体系上の曖昧さはコードブック改訂候補として`review_notes`に該当規則、未解決の区別、判断への影響を記録する。既存の規則で解消できるかを先に確認する。実質的に必須判定が成立しない場合は、その欠陥と必要な判断を明示しFindingとする。資料不足・構造上非該当・証拠競合という本来の要件を満たさないU/NA/Cを便宜的に用いない。

- Findingは対象artifactのReview Schemaに従う。
- Review 00は `review_00_sources.schema.json`、Review 10は `review_10_contents.schema.json`、Review 20は `review_20_analysis.schema.json` を正とする。
- 各Findingは§8.0に従い、対象箇所の具体的欠陥、根拠（既存記述との比較を含む）、保存目的または適用規則に照らした具体的な意味・比較・再構成・判断上の損失、最小限の修正方向を既存フィールドに記録する。任意の精密化は `review_notes` に分離する。
- Review 00の `salient_evidence_completeness` Findingでは、既存の `rationale` にSourceの根拠・既存Evidenceで復元できる意味・適用する保存目的を、`impact` に未修正では成立しない必要な再構成等を、`fix_direction` に最小修正を記録する。既存の参照フィールドで根拠と関連Evidenceを特定する。任意の追加情報をそのままimpactと言い換えない。
- Finding severityは `Minor / Moderate / Major` とする。未修正時の研究上の影響で決定し、修正量・費用・cycle数では決めない。

| 区分 | 操作的定義 | 受入 |
| --- | --- | --- |
| Major | 対象同定、中心命題、意味形成構造、証拠基盤が重大に損なわれ、当該分析の信頼性が成立しない | 不可 |
| Moderate | 局所的でも必要な意味・比較・Dimension判定・根拠・帰属・留保が未修正なら実質的に損なわれる | 不可 |
| Minor | 実在する欠陥だが、未修正でも必要な意味・判定・比較・根拠の妥当性が維持されると具体的に説明できる | 可（Finding保持） |
| Research suggestion | 欠陥ではない任意の追加調査、精密化、合理的代替解釈 | 可（Finding化しない） |

- Minorでは `summary / rationale` に現行の具体的誤りと根拠、`impact` に局所的な不利益と必須判断・比較・支持強度を損なわない理由、`fix_direction` に任意の修正方向を記録する。「軽微」「修正容易」だけでは足りない。
- 中心命題、Scope、必要なD07〜D10、全21 Dimensionの実質的誤分類、必要な条件・作用・帰結、根拠・帰属・不確実性の実質的な誤りはModerate以上。補助Dimensionも同じ。カテゴリ名だけで重大度を決定しない。
- §4〜7のsalient completeness、Scope、layer bypass、Narrative/Analysis Reconstruction、Invariance、Critical checksにおける実質的失敗はModerate以上。必須gateのFINDINGをMinorにして迂回しない。適用条件付きcheckのNOT_APPLICABLEは理由を残す。任意detailを必須gateの失敗としない。
- 複数Minorが同じ必須判断を累積的に損なう場合は、共通根本欠陥としてModerate以上を記録する。別々の軽微な欠陥が多数あることだけでは格上げしない。曖昧な場合は根拠と反実仮想で影響を検討し、収束目的の格下げは禁止。

### 8.1.1. Materialityの立証責任とReview Meta Output

- Findingの存在とblockingの必要性を区別する。ReviewerがModerate/Majorを要求する場合、現行の必須契約、実在する具体的欠陥、未修正で成立しない必要な意味・判定・比較・根拠、既存記述では代替できない理由を立証する。候補情報そのものの欠落、資料との関連、詳細化の便益だけでは足りない。独自ポリシーを創作しない。
- 既存のrationale / impact / fix_directionに記録し、schema_version 1.2と既存Verdict集約は維持する。Workflow 00配下の独立候補と最終候補について、Moderate/Majorは次のラベルを空欄にせず順序どおり記述する。

```text
rationale:
Requirement: 適用する具体的な規則または必須保存目的
Policy: 現行対象への規則の適用解釈
Defect: 根拠を伴う具体的な不適合
Alternative: 既存記述・既存Evidence全体・合理的な代替では不足する理由
impact:
Consequence: 未修正で成立しない必須の意味・判定・比較・支持
```

- 実在する欠陥であっても必須判断に実質影響がなければMinor、欠陥が示されない精密化はResearch suggestion。監査不能を自動的にMinor/Passとせず、真正な反証・必要な留保・因果構造・必須gateと累積影響は従来どおり検証する。コード不変でも必須意味の欠落はblockingになり得る。
- ラベルの存在・非空欄等の検査は構造検証に限る。記述内容が本当に規則や根拠を支持するかはReviewerの意味論的検証と事後監査の責務である。過去の具体的Findingの評価資料は独立Reviewerのwhitelistに含めない。

- checks / reconstructionの全内容をFindingへ複製せず、修正が必要な単位だけをFinding化する。同一根本欠陥を複数checkで検出しても、既存Schema上必要な対応を保持しつつ重複説明を避け、根拠・影響・修正方向は必要十分に簡潔に記録する。必須check・監査証跡は省略しない。

## 8.2. Verdict

VerdictはFinding集合から決定論的に再計算可能でなければならない。

- Findingなし: `Pass`
- Minorのみ: `Minor`
- Moderateが1件以上かつMajorなし: `Moderate`
- Majorが1件以上: `Major`

ReviewerはFindingの意味論的内容を記述し、独自ルールでVerdictを手計算しない。Workflow受入は `src/reviewing/acceptance_policy.py` の別判定であり、VerdictをPassへ書き換えない。1.2の全3artifactが同一最新cycle・exact current target・Pass/Minor・必須gate成立・deterministic validation PASSの場合に限りWF00が完了する。

# 9. Review保存と再Review

## 9.1. 再Reviewの意味論的整合性照合

1. 新しいReviewerは§3.1に従い凍結された全3artifactを過去Reviewの結論を参照せず独立監査する。Blind Decodeを固定し、初回のchecks・Finding候補と根拠を確定してから履歴照合へ進む。
2. 履歴照合は独立判定後に、直前の完全なReview cycleと必要に応じ関連する過去cycleを用い、対象箇所・Dimension・根拠・修正内容で対応付ける（Finding IDはcycle内の識別子であり、cycle間の同一性を保証しない）。全3artifactの対象commit / blob SHA、Scope、関連Content・Evidence、適用規則、新たに確認した反証の変化を確認する。個別blobが同じでも入力全体が同じとはみなさない。
3. 解消済みFindingは同じ実質的欠陥が残存・再発していない限り再要求しない。過去Passも無条件継承しない。逆転・再発・新規Findingでは§8の成立要件に加えて、何が変わったか、または前回見逃した実質的欠陥・誤判定をどの証拠と規則で確認したかを示す。履歴と異なること自体はFindingでも棄却理由でもない。代替判定にすぎない場合は非blockingとする。
4. 照合では、残存・再発、新規（新根拠または見逃し）、判定逆転、解消、合理的代替・任意改善を区別する。Scope変更については対象IDだけでなく共有核・対象形の具体的意味、根拠、変更理由および影響範囲を照合する。同一根本欠陥の複数layerでの検出は、独立したcheckを保ったまま共通の最小修正方向を示す。照合によって必要な欠陥を確認・解消した場合は、現行cycleの対応checkとFinding候補を整合させ、理由を既存`review_notes`またはFindingの根拠に簡潔に記録する。過去のJSON・Verdict、凍結target、固定したBlind Decodeは変更しない。最終Verdictは既存writer契約に従う。

第7次Amendment 1では第6次Amendment 2の全面調停セッションを再導入せず、Workflow 00による二段階処理を採用する。

- Phase 1：fresh Reviewerは従来のfreeze-bound whitelistだけで独立監査する。候補3bodyをwriterの非保存validationとMateriality検証に通し、SHA256とともに一時ファイルへ固定してから履歴を読み出す。独立候補検証エラーのみ既存上限内のfresh retry対象とする。
- Phase 2：同一Reviewer threadと隔離workspaceをresumeし、過去の同一EntryのReview target・Finding・check statusと、WF00が実際の対象Findingへ紐付けたCreatorの異議を提供する。履歴・応答がない初回は省略する。Creatorの会話・未限定の内部メモは開示しない。
- 出力は変更するbody、3artifactそれぞれのhistory_assessment、各異議へのchallenge_outcomes（UPHELD / REVISED / WITHDRAWN / RESOLVED_BY_CHANGE / UNRESOLVED）と具体的根拠。UPHELDは現行blocking Finding、REVISEDは現行Findingへの参照を要する。WITHDRAWN / RESOLVED_BY_CHANGEは参照null。UNRESOLVED、参照不整合、独立Blind Decode・blind probe・blind coverageの改変、最終候補検証失敗は停止とし、独立候補へのfallbackや全面再監査はしない。人間による確認対象とする。
- 同一対象の再ReviewはWF00の明示判断に限り、異議のみで受入にしない。必要な欠陥は最終Reviewに維持し、過去のFinding/Passを無条件に引き継がない。手動Reviewも同じ意味論的照合順序を守る。

## 9.2. 保存手順

- Review開始時はSection 3に従って `review_writer prepare` 後に `review_started: [00, 10, 20]` を発行し、Review対象3artifactを `レビュー中` へ遷移させる。
- 00 / 10 / 20のsemantic Reviewが完了したら、prepareで得た `cycle` と3 artifactのsemantic bodyを1つのJSON bundleとして `python -m src.reviewing.review_writer write <Entry_ID>` のstdinへ渡す。
- Codex CLI 実行では `--output-schema` を使い、現行 Review Schema 由来の JSON 構造を指定する。出力上の省略可能な `null` は保存前に省略へ戻す。意味論の gate、参照、最終 Schema の検証は writer が行う。
- writerは保存直前に、Entry validation PASS、次Seq、対象commit/blob、working tree一致を再確認する。prepare後にartifact更新または別Review cycleの追加があれば保存せずERRORとする。
- writerは3 artifactを同一 `Review_Seq` で一括validationし、3ファイルすべてが有効な場合だけappend-onlyで保存する。
- Workflow 00配下では同一cycleの独立候補・digest・Creator応答・履歴参照/digest・再裁定出力・最終digestを `reviews/10_each_lore/<Entry_ID>/audit/Audit_<Entry_ID>_<Review_Seq>.json` にappend-onlyで保存する。AuditはReview正本3点のVerdictと別の監査記録であり、既存Review readerの3点集合には含めない。3 Review JSONとAuditを同一commitとしてcommit / pushする。手動writer呼出しの既存3点保存契約は互換性のため維持する。
- push後にWorkflow 90を**通常同期**として実行する。`review_started` は再送しない。
- 新しいReview JSONがcurrent targetとexact一致した時点で、`レビュー中` は各artifactの受入判定に従い `完了` または `要修正` へ収束する。MinorのVerdict・Findingは保存したままとする。
- 修正後または異議申立て後の再Reviewでは再度prepareを行い、現行対象SHA / blobと新Review Seqを固定する。Canonicalが同一の異議による再ReviewはWF00のchallenge_review_seq付き内部イベントに従う。
- Review JSON作成・再Review時にMarkdownを自動生成しない。
- Markdown viewが必要な場合は、人からの明示指示を受けて `render_review.py` を個別実行する。
- 旧Reviewを上書きしない。
- stale Review判定・control plane収束はWorkflow 90 / `sync_controlplane.py` へ委譲する。
- Workflow 20から `notion_controlplane.py` / `git_state.py` / `review_state.py` / `reconcile.py` を直接呼び出さず、Review write側のdeterministic処理は `review_writer.py` の公開入口だけを使用する。

# 10. Review結果の監査不変条件

- Review JSONは特定のcanonical artifact commit SHA / blob SHAを対象とする。
- Review結果ファイル自身を追加したcommit SHAを対象artifactのSHAとして扱わない。
- 同一 `(Entry_ID, Artifact, Review_Seq)` を上書きしない。
- Review本文・Finding・Verdictの正本はJSONであり、derived Markdownではない。
- artifactとReview Schemaの対応を取り違えない。
- Review Schemaが必須化したcheck / reconstructionを省略してPass扱いにしない。
- schema v1.1以降の `salient_evidence_completeness / salient_content_completeness / content_layer_bypass` は独立gateであり、対応checkが `FINDING` の場合は対応Moderate/Major Findingを必須とし、Workflow受入不可とする。1.2 writerとreaderは `validate_current_review` で必須gateとVerdict集約の構造的整合を検証し、不正出力を保存・受入しない。
- `coverage_audit` 全件 `NONE` はcoverage集合内部の保存性しか証明せず、coverage population completenessの代替証拠にはならない。

# 11. deterministic Review write実装

- 実装: `src/reviewing/review_writer.py`
- prepare: `python -m src.reviewing.review_writer prepare <Entry_ID>`
- write: `python -m src.reviewing.review_writer write <Entry_ID>`。入力bundleはstdinから受ける。
- Review Seqは既存canonical Review JSONの全artifact共通最大Seq + 1とする。
- 既存cycleが00 / 10 / 20のexact setでない場合、新規Seqを採番せずfail-stopする。
- writeは00 / 10 / 20のexact setを1単位とし、一部artifactだけを新cycleとして保存しない。
- filenameは `Review_<Entry_ID>_<Artifact>_<Review_Seq:03d>.json` とする。
- 既存destinationが存在する場合は上書きせずERRORとする。
- save-time Schema validationには `src.validation.schema_validator.validate_data` を使用する。
- `src/status_management/review_state.py` は引き続きread-onlyとし、write責務を追加しない。
