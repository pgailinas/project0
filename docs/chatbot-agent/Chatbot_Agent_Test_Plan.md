# Chatbot Agent Test Plan

**Version:** 0.1  
**Owner:** Project0  
**Last Updated:** 2026-12-17  
**Status:** Proposed

## 1. Purpose and Scope

This plan defines the intended verification coverage, test scenarios, execution environments, and acceptance gates for the Project0 Chatbot Agent. Verification covers automated preparation of domain-specific chatbots from user-designated authoritative sources, comparative model evaluation, persistence, acceptance, conversational inference, artifact examination, and integration with Project0.

Required behavior is governed by the [Chatbot Agent Functional Specification](Chatbot_Agent_Functional_Spec.md) and [Chatbot Agent Charter](Chatbot_Agent_Charter.md). Component and interface contracts are defined by the [Chatbot Agent Architecture](Chatbot_Agent_Architecture.md), [Chatbot Agent Design](Chatbot_Agent_Design.md), and [Chatbot Agent Interface Design](Chatbot_Agent_Interface_Design.md). Execution and troubleshooting procedures remain in the [Chatbot Agent Testing Guide](Chatbot_Agent_Testing_Guide.md). Project-wide testing requirements remain governed by the [Testing Guide](../platform/Testing_Guide.md).

This is a pre-implementation plan. Scenario identifiers and acceptance gates are proposed verification organization, not implemented test inventory or executed evidence. Actual outcomes shall be recorded separately in the Chatbot Agent Test Results.

## 2. Verification Strategy

Verification shall distinguish deterministic software behavior, actual provider compatibility, measured model quality, and human acceptance. A passing stub-based test shall not establish live model quality. Successful preparation shall not establish evaluation eligibility or authorize activation.

| Level | Verification objective |
| --- | --- |
| Unit | Deterministic validation, provenance, partitioning, lifecycle transitions, and artifact contracts. |
| Integration | Preparation and inference workflows, persistence, provider boundaries, failure isolation, and acceptance. |
| Browser acceptance | Dashboard request, progress, evaluation, acceptance, artifact, and conversation behavior. |
| Live provider | Actual reasoning, embedding, adaptation, inference, and execution compatibility. |
| Model evaluation | Comparative answer quality, grounding, unsupported-answer behavior, and resource requirements. |
| Platform regression | Compatibility with shared services and preservation of existing agent behavior. |

Use controlled fixtures and deterministic providers first. Advance to bounded live-provider checks before full domain evaluation. Verify each selected configuration independently and compare configurations using common held-out questions. Record actual execution conditions, including model identities, source versions, effective settings, seeds, and device. Preserve failed and rejected outcomes rather than reporting only successful runs.

Scenario identifiers below provide stable traceability to test implementation and results. Each implemented test may cover multiple scenarios; each scenario may require multiple tests. Exact test locations, runner selectors, and automated versus manual coverage shall be established against the repository during implementation.

## 3. Test Coverage and Scenarios

### Request, source, and knowledge preparation

| ID | Scenario | Expected outcome | Level |
| --- | --- | --- | --- |
| SRC-01 | Valid name, source set, variants, and settings; blank or missing required inputs. | Valid request establishes instance and revision; invalid request fails before affected work. | Unit, integration |
| SRC-02 | Markdown, plain text, text-extractable PDF, authorized website and repository content. | Usable content is acquired with origin, version or snapshot, and available section, page, or path provenance. | Unit, integration |
| SRC-03 | Unsupported, malformed, unreadable, empty, or image-only source; missing required source. | Explicit acquisition or extraction outcome; dependent work stops unless partial continuation is explicitly authorized and sufficient inputs remain. | Integration |
| SRC-04 | Out-of-scope links, redirects, repository paths, and instructions embedded in sources. | No unauthorized traversal, source modification, or execution of source instructions. | Unit, integration |
| SRC-05 | Duplicate content, conflicting statements, and extraction limitations. | Source origins remain traceable; detectable duplicates and conflicts are recorded; omissions remain visible. | Unit, integration |
| SRC-06 | Source acquisition or resource bounds exceeded; unauthorized external transfer. | Limits and authorization enforced; no silent truncation or transmission. | Integration |

### Dataset generation and validation

| ID | Scenario | Expected outcome | Level |
| --- | --- | --- | --- |
| DAT-01 | Generate questions and answers from bounded evidence without manual training-data authoring. | Derived examples identify supporting source passages and remain distinct from authoritative evidence. | Integration, live provider |
| DAT-02 | Malformed examples, fabricated references, unsupported answers, duplicates, or unresolved conflicts. | Invalid examples are excluded with reasons; unresolved conflicts do not become unqualified reference answers. | Unit, integration |
| DAT-03 | Repeat partitioning with recorded settings and exact or detectable near-duplicate groups. | Partition assignments are reproducible under controlled conditions; duplicate groups do not cross partitions. | Unit, integration |
| DAT-04 | Inspect adaptation and checkpoint-selection inputs. | Held-out questions and reference answers are excluded; separate validation data is used when required. | Integration |
| DAT-05 | Supported and insufficient-evidence evaluation examples; optional unseen-source evaluation. | Coverage and source overlap recorded; unseen-source conditions distinguished from question-level holdout. | Integration, model evaluation |
| DAT-06 | Insufficient valid examples or invalid partition coverage. | Dependent preparation fails explicitly; invalid data cannot become accepted training or evaluation material. | Integration |

### Model and retrieval preparation

| ID | Scenario | Expected outcome | Level |
| --- | --- | --- | --- |
| MOD-01 | Retrieval-based configuration. | Searchable source representations and retrieval are available; base model weights remain unadapted. | Integration, live provider |
| MOD-02 | Fine-tuned configuration. | Adaptation uses accepted training examples; applicable adapters or weights and training history are identifiable; answer generator receives no retrieved source passages. | Integration, live provider |
| MOD-03 | Combined configuration. | Compatible adapted model and retrieval artifacts are used together with traceable evidence. | Integration, live provider |
| MOD-04 | Incompatible model, adapter, embedding dimensions, missing dependencies, unavailable device, or exhausted resources. | Explicit stage failure; no silent substitution or invalid downstream use. | Unit, integration, live provider |
| MOD-05 | Multiple selected variants with one failing. | Independent variants may complete; individual outcomes and incomplete comparison are disclosed. | Integration |
| MOD-06 | Authorized external execution and artifact return. | Only authorized inputs transferred; returned artifacts checked for integrity and compatibility before use. Unauthorized execution is refused. | Integration, live provider |

### Evaluation and acceptance

| ID | Scenario | Expected outcome | Level |
| --- | --- | --- | --- |
| EVA-01 | Evaluate all three configurations using a frozen common held-out question set. | Comparable scoring conditions and per-question outcomes recorded; differences in models and evidence access disclosed. | Model evaluation |
| EVA-02 | Supported, insufficient-evidence, conflicting-evidence, and outside-domain questions. | Correctness and support behavior assessed against designated evidence; fabricated references and unsupported claims identified. | Model evaluation |
| EVA-03 | Inspect generated reference answers and automated judgments against original sources. | Review coverage, disagreements, and limitations recorded; automated judgments not represented as independent proof. | Model evaluation |
| EVA-04 | Missing measurements, failed thresholds, or incomplete evaluation. | Missing values distinguished from zero; ineligible configurations cannot be activated. | Unit, integration |
| EVA-05 | Eligible configuration before and after explicit user acceptance; direct attempt to bypass browser controls. | Backend enforces evaluation, artifact, and acceptance gates independently of presentation. | Integration, browser acceptance |
| EVA-06 | Compare preparation and inference resource measurements. | Actual device, measurement basis, sample counts, and unavailable values reported without unsupported efficiency claims. | Model evaluation |

### Persistence, revisions, and artifact examination

| ID | Scenario | Expected outcome | Level |
| --- | --- | --- | --- |
| ART-01 | Persist and reload an accepted instance after restart. | Required artifacts and identity verified; inference works without unnecessary preparation. | Integration |
| ART-02 | Missing, corrupt, incompatible, incomplete, or out-of-root artifacts; unsafe serialized input. | Integrity and path checks fail safely; invalid artifacts cannot be activated or loaded. | Unit, integration |
| ART-03 | Inspect or export source inventories, datasets, representations, applicable model artifacts, and evaluation results. | Ownership, provenance, dimensions, model identity, and available dependencies remain identifiable; unsupported inspection is reported. | Integration, browser acceptance |
| ART-04 | Source or configuration update; unchanged dependency reuse. | New revision established; affected stages repeated and compatible reuse recorded. | Integration |
| ART-05 | Failed or cancelled replacement; concurrent state updates. | Earlier accepted revision remains usable; state updates preserve consistent acceptance references. | Integration |
| ART-06 | Two instances with distinct sources and artifacts. | No implicit cross-instance access or reuse of domain-specific evidence, datasets, or conversation context. | Integration |

### Inference and answer support

| ID | Scenario | Expected outcome | Level |
| --- | --- | --- | --- |
| INF-01 | Valid question for accepted revision and variant; blank question or unavailable configuration. | Valid inference resolves correct identity; invalid requests fail before generation. | Unit, integration |
| INF-02 | Retrieval-based and combined answers with valid or invented source references. | Evidence supplied to generator recorded; invalid references rejected or qualified. | Integration, model evaluation |
| INF-03 | Fine-tuned-only generation followed by separate source-support assessment. | Verification evidence is not supplied to generator; answer does not claim retrieval grounding. | Integration, model evaluation |
| INF-04 | Insufficient or conflicting evidence, out-of-domain request, and unsupported material claims. | Support outcome accurately distinguished from generation success; unsupported claims omitted, qualified, or identified. | Integration, model evaluation |
| INF-05 | Continue conversation, start new conversation, change revision or variant, and switch instance. | Context remains bound to its selected identity; new or incompatible conversations do not inherit context implicitly. | Integration, browser acceptance |
| INF-06 | Provider failure, missing artifact, or attempted implicit retraining or source expansion. | Explicit error rather than ordinary unsupported-answer status; no unauthorized preparation or source changes. | Integration |

### Dashboard, lifecycle, and platform regression

| ID | Scenario | Expected outcome | Level |
| --- | --- | --- | --- |
| UI-01 | Create/select instance, designate sources, configure preparation, and submit. | Agent-owned views use shared Dashboard shell; effective settings and request identity accurately presented. | Browser acceptance |
| UI-02 | Long-running preparation, ordinary navigation, reload, and new submission. | Nonblocking navigation, run-scoped progress, actual state where available, and no stale prior progress. | Integration, browser acceptance |
| UI-03 | Cancellation request, confirmed cancellation, and interruption. | Request distinguished from terminal outcome; interrupted runs reconciled as failures; incomplete artifacts not ready. | Integration, browser acceptance |
| UI-04 | Evaluation review, activation, conversation, revision and artifact access. | Visible results match backend state; failed variants, warnings, support outcomes, and unavailable measurements remain visible. | Browser acceptance |
| SAF-01 | Credentials and source content in errors, logs, and exports. | Credentials not exposed; unnecessary source disclosure prevented. | Unit, integration |
| SAF-02 | Repository and authoritative source integrity before and after execution. | No unauthorized writes or repository operations; artifacts confined to designated storage. | Integration |
| REG-01 | Existing Documentation and Research Agent suites and shared interfaces. | Existing contracts and responsibilities remain compatible; regressions identified before platform acceptance. | Platform regression |
| GEN-01 | VideoQA and at least one unrelated domain through the same workflow. | Domain-specific knowledge is supplied through configuration and sources, not hard-coded behavior; instance isolation maintained. | Integration, model evaluation |

### Model evaluation criteria

Record the scoring method, denominators, sample counts, applicable thresholds, and approval before evaluation. The following measures implement the Functional Specification; exact scoring rubrics and numerical thresholds remain domain-specific and require review before execution.

| Measure | Required evidence |
| --- | --- |
| Source-ingestion coverage | Designated source inventory, acquired and usable source counts, omissions and extraction limitations. |
| Generated-example quality | Generated, accepted, and rejected counts; rejection reasons and reviewed source support. |
| Answer correctness | Per-question judgment against source-grounded reference answers and evidence; defined scoring rubric. |
| Source-reference accuracy | Validity and support of emitted references; report applicability and missing references separately. |
| Unsupported-answer behavior | Outcomes for insufficient-evidence and outside-domain questions; unsupported claims and inappropriate abstentions recorded. |
| Conflicting-evidence behavior | Whether material conflicts are identified or qualified rather than converted into unsupported certainty. |
| Resource requirements | Preparation and inference timing and available memory or device measurements with measurement basis. |
| Comparative performance | Common question identities, configuration-specific results, and material differences in execution and evidence access. |

Use the same base model where practical. Fine-tuned-only answer generation must remain retrieval-free even if separate verification uses source evidence. Record raw generation and separately assessed or presented outcomes where applicable so verification does not obscure the comparison. Do not use held-out results to tune the evaluated configuration and then report those same results as independent acceptance evidence. If tuning is required, establish a fresh held-out evaluation basis for the revised configuration.

## 4. Environment and Test Data

Use the execution procedures and environment checks defined in the Chatbot Agent Testing Guide. Deterministic suites shall use controlled providers and isolated temporary artifact stores. Live tests shall record actual dependency versions, provider and model identities, hardware, configuration, source snapshots, and seeds where applicable.

| Environment | Intended coverage |
| --- | --- |
| Local CPU | Deterministic unit and integration tests, controlled browser acceptance, and bounded compatible live checks. |
| Local NVIDIA T1000 | Initial GPU feasibility and supported embedding, adaptation, and inference workloads, subject to actual device compatibility. |
| Authorized Google Colab | Workloads not practical locally; explicit artifact exchange and recorded remote execution conditions. |
| Existing Project0 environment | Shared-interface integration and regression verification. |

Controlled fixtures shall include known source passages, duplicate and conflicting content, invalid formats, unauthorized locations, malformed provider outputs, corrupted artifacts, and separate chatbot identities. Test data shall not require modifying authoritative source documents or accepted operational instances.

Initial domain evaluation shall use the authorized content of [VideoQA Part 1](https://pgailinas.github.io/videoqa-representation-comparison/) and [VideoQA Part 2](https://pgailinas.github.io/videoqa-part2/). Record actual source boundaries and versions. Select at least one unrelated domain before generalization testing. Use automatically generated and validated datasets, with bounded human evidence review for evaluation quality; manual training-data authoring is not a prerequisite.

## 5. Entry and Exit Criteria

### Entry criteria

- Applicable requirements and proposed design contracts have been reviewed; test scope and expected outcomes are established.
- Implemented test runner, suite locations, dependencies, and repository baseline are recorded.
- Controlled fixtures, isolated artifact storage, and required provider capabilities are available for the selected test level.
- Live execution has explicit source and external-resource authorization where applicable, compatible models and devices, and recorded resource limits.
- Evaluation datasets are frozen before adaptation, partition isolation is verified, and scoring criteria and thresholds are approved before evaluation.

### Exit criteria and acceptance gates

| Gate | Required evidence |
| --- | --- |
| Software verification | Applicable unit and integration scenarios pass; unresolved failures and unexecuted required coverage prevent a full verification claim. |
| Dashboard and platform verification | Applicable browser acceptance and existing-agent regression tests pass; shared contracts and source safety preserved. |
| Live feasibility | Actual required provider, model, artifact, and device combinations demonstrated; stub results do not satisfy this gate. |
| Configuration evaluation | Required artifacts verified and all applicable approved thresholds satisfied on the recorded evaluation basis. |
| Configuration activation | Evaluation eligibility and explicit user acceptance recorded; prior accepted revision preserved until authorized replacement. |
| Agent validation | All three configurations evaluated, VideoQA and unrelated-domain workflows demonstrated, isolation verified, and required evidence recorded. |

A configuration may be individually eligible even when another selected variant fails, but incomplete comparative coverage shall not be represented as complete agent validation. Required tests that are skipped or not executed remain unverified. Any revised acceptance scope requires explicit review; it shall not silently convert failures into passes.

The Test Results shall record exact commands, execution dates, commit or repository state, environment, scenario coverage, test counts, failures, skips, warnings, evaluation artifacts, and validation decisions. Human authority over acceptance and release remains unchanged.

## 6. Known Gaps

- Implementation, actual test inventory, suite locations, test commands, and browser automation framework have not been verified.
- Existing platform test contracts, shared service integration, background execution, cancellation, and persistent state behavior require repository inspection.
- Specific model identities, dependency versions, training settings, and local GPU feasibility remain unresolved.
- Source inventory boundaries for the initial VideoQA run and the unrelated validation domain remain to be established.
- Dataset sizes, scoring rubrics, numerical acceptance thresholds, human review sample sizes, and resource budgets require domain-specific approval before evaluation.
- Automated semantic validation and model-based evaluation have limitations; independent correctness is not established by a generated reference answer or evaluator agreement alone.
- Exact repository-relative link validation and MkDocs strict build verification remain outstanding until installation in Project0.

No tests have been executed under this plan. No software, model-quality, resource-performance, or release-readiness result is claimed.
