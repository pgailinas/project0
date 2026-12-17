# Chatbot Agent Design

**Version:** 0.1  
**Owner:** Project0  
**Last Updated:** 2026-12-17  
**Status:** Proposed

## 1. Executive Summary

The proposed Chatbot Agent design implements a reusable preparation workflow and a separate conversational inference workflow. User-designated source evidence is acquired once per preparation revision, transformed into traceable knowledge and derived datasets, and used to prepare and evaluate retrieval-based, fine-tuned, and combined configurations. Accepted configurations are persisted and reloaded independently of preparation execution.

The design favors deterministic workflow control, local execution, established open-source AI/ML libraries, and provider-neutral boundaries. AI reasoning generates and assesses derived examples and answers; it does not establish source authority. The initial VideoQA use case is configuration and test data, not agent-specific logic.

## 2. Purpose and Scope

This document defines the proposed component behavior, artifact organization, execution contracts, configuration, and failure handling needed to satisfy the [Chatbot Agent Functional Specification](Chatbot_Agent_Functional_Spec.md) and [Chatbot Agent Architecture](Chatbot_Agent_Architecture.md). Authority and exclusions remain governed by the [Chatbot Agent Charter](Chatbot_Agent_Charter.md).

This is a pre-implementation design. Technology selections and defaults below are proposed, not verified capabilities. Existing Project0 interfaces shall be inspected before integration; shared services shall be extended only where necessary. Browser routes and public request schemas remain the responsibility of the Interface Design.

## 3. Component Design

### Agent coordination and instance management

Agent coordination validates requests, resolves instance and revision identities, records effective settings and authorization, and dispatches preparation or inference. Instance names are display labels; generated immutable identifiers are used for storage and lookup. Each preparation request creates a revision with a unique run identity. Execution status, evaluation outcome, and acceptance are recorded independently.

A revision is immutable after finalization except for separately recorded acceptance and retirement metadata. An accepted configuration references a specific revision and variant. Acceptance changes that reference only after required artifacts and evaluation criteria are verified. Existing conversations remain bound to their original revision and variant; changing configuration starts a separate conversation. Concurrent preparation and acceptance operations for an instance shall be serialized at the state-update boundary.

### Source acquisition and knowledge preparation

Source descriptors distinguish local documents, websites, and repository content. Local paths are resolved against explicitly permitted locations; remote acquisition validates every destination, including redirects, against the authorized boundary. Repository sources record a commit identifier when available. Website traversal uses an explicit path boundary, depth and document limits, and a visited-location set. Linked PDFs and external destinations require applicable authorization. Source content is never executed.

The proposed extraction adapters use UTF-8 decoding for Markdown and text, an established HTML parser for web content, and a text-extraction PDF library for PDFs. Extraction retains headings, page numbers, repository paths and source identifiers where available. Unsupported or image-only documents are reported rather than silently omitted. Raw snapshots and normalized text are retained with SHA-256 content digests. Exact duplicate content may share a snapshot while retaining all source origins.

Normalized evidence is segmented at document and section boundaries, with bounded overlapping token windows when sections exceed the configured limit. Each segment records its source identity, snapshot digest, locator and text offsets. Segmentation uses the applicable tokenizer and records its identity and settings. Source conflicts are retained as distinct evidence and flagged when detected; the agent does not automatically choose an authoritative winner.

### Dataset generation and validation

The reasoning provider receives bounded source segments and a structured request for question, answer, supporting evidence identifiers and applicable answerability labels. Generation is batched and limited by effective configuration. The provider cannot introduce new authoritative sources. The workflow retains generation settings, raw or sanitized responses, accepted examples and rejected examples with reasons.

Validation first checks schema, nonblank fields, allowed evidence identifiers, and exact support-span references. Semantic assessment then checks relevance, answer support, contradiction and answerability. A second model judgment is useful but is not independent proof of truth. Unsupported or ambiguous examples are rejected or explicitly represented as insufficient-evidence or conflicting-evidence cases when supported by the validation policy.

Partitioning uses a recorded seed and groups exact and detectable near-duplicate examples before assignment. The proposed duplicate detection combines normalized text hashes and configurable semantic similarity checks. Groups are assigned to training, validation and held-out evaluation partitions without crossing boundaries. Supported and insufficient-evidence questions are represented in evaluation. Source overlap and partition counts are recorded. Held-out examples are frozen before adaptation and inaccessible to training and checkpoint-selection operations. If an unseen-source evaluation is requested, the designated source groups are also withheld from training and tuning; retrieval access to those sources is recorded separately. Insufficient valid examples or inadequate partition coverage prevents dependent preparation.

### Model and retrieval preparation

The following technology choices are proposed for initial feasibility testing rather than mandatory permanent dependencies.

| Responsibility | Proposed implementation |
| --- | --- |
| Structured generation and semantic assessment | Existing Project0 reasoning interface and configured Ollama provider where compatible |
| Text embeddings | Sentence Transformers with a locally available pretrained encoder |
| Retrieval | Normalized dense vectors and exact cosine ranking using NumPy; optional indexed backend only when scale requires it |
| Model adaptation | PyTorch, Hugging Face Transformers and PEFT LoRA adapters |
| Comparative inference | Transformers-compatible local inference backend supporting the same base model and adapter; Ollama where equivalent model configuration can be verified |
| Artifact examination | NumPy arrays, structured tabular exports, model metadata and optional offline visualization |

Retrieval preparation encodes each evidence segment, records encoder identity, vector dimension and normalization, and persists the vectors with their segment identifiers. Query embeddings use the same encoder and preprocessing. Retrieval selects bounded top-ranked segments with deterministic tie ordering and records scores and actual context supplied to the model. Context construction respects the selected model token budget; omitted evidence is reported where material.

Adaptation uses supervised causal-language-model fine-tuning of an existing model through LoRA, with answer-token loss masking where supported. Training inputs contain questions and reference answers from the training partition, not held-out examples. The validation partition supports checkpoint selection using a recorded criterion. The effective configuration records base model revision, tokenizer, adapter targets, rank, scaling, dropout, optimizer, learning rate, batch and accumulation settings, sequence length, epochs, seed, precision and checkpoint selection. Quantized training is optional and requires backend and hardware compatibility checks. Adapter weights and tokenizer/model references are persisted; base weights need not be duplicated for each instance.

The retrieval-based variant uses the unadapted base model with retrieved evidence. The fine-tuned variant uses the adapted model without retrieved evidence. The combined variant uses the same adapted model with retrieval. Compatible artifacts are shared within the revision. Comparative evaluation should use the same base model, tokenizer, decoding policy and question set wherever practical; deviations are recorded. No model substitution is permitted without a new effective configuration.

The NVIDIA T1000 is an initial local execution target, not a guaranteed training environment. A small model and bounded workload shall be selected after checking actual GPU memory, CUDA support and library compatibility. CPU execution and authorized Colab execution are alternatives. External execution exchanges explicit input and output artifact packages with manifests; automatic remote job orchestration is not assumed. Returned artifacts must pass integrity and compatibility checks before use.

### Evaluation and acceptance

The evaluator runs each prepared variant against the frozen held-out set without conversation carryover between questions. It records generated answers, actual evidence access, reference answers, support assessments, model identity, decoding settings and per-example outcomes. Deterministic checks validate citation identifiers and exact-match answers where applicable; rubric-based semantic assessment evaluates other answers against source evidence. The evaluator records its model and rubric and does not claim independent correctness from synthetic references or model judgments.

| Measure | Proposed measurement basis |
| --- | --- |
| Source coverage | Successfully acquired and usable required sources divided by designated required sources |
| Dataset acceptance | Accepted generated examples divided by generated examples assessed |
| Answer correctness | Answers judged correct divided by supported evaluation questions assessed |
| Source-reference accuracy | Valid and supporting references divided by references assessed; also report missing required references |
| Unsupported-answer behavior | Appropriate abstentions or qualifications divided by insufficient-evidence questions assessed |
| Resource requirements | Wall-clock preparation and inference duration, device and available peak memory measurements |

Counts, denominators, skipped cases and unavailable measurements accompany each metric. Zero denominators are reported as not applicable, not perfect scores. Failed inference cases remain visible and cannot silently improve reported accuracy; coverage and failure counts accompany scored results. Required metrics and thresholds are approved and frozen before evaluation. Missing required measurements or unmet thresholds block acceptance. User review and explicit acceptance remain necessary even when thresholds pass.

### Artifact persistence and examination

The proposed local artifact store uses a configurable agent-owned directory outside authoritative source locations and the tracked Project0 repository. JSON manifests and JSON Lines records provide inspectable metadata and datasets; NumPy files hold numeric representations; adapter artifacts use the selected framework's safe serialization format where available.

```text
<artifact-root>/
  instances/<instance-id>/
    instance.json
    revisions/<revision-id>/
      manifest.json
      sources/
      evidence/
      datasets/
      retrieval/
      models/
      evaluation/
      runs/
    conversations/<conversation-id>/
```

This is a proposed artifact layout, not an inventory of repository files. Manifests record schema version, relative artifact paths, digests, dependencies, source versions, model identities and stage outcomes. Paths are confined to the artifact root. Writes use temporary files and atomic replacement for manifests and acceptance references. Incomplete artifacts remain distinguishable from finalized artifacts. Reload verifies required files, digests, schema and model compatibility before inference. Reuse requires matching dependency identities and effective settings; changed dependencies invalidate affected downstream artifacts. Held-out evaluation artifacts remain isolated from adaptation inputs.

Examination exposes source-to-segment and example-to-evidence mappings, embedding arrays and dimensions, adapter metadata and available weight tensors, training loss history and per-question evaluation outcomes. Optional offline dimensionality reduction can project embeddings for inspection; projections are derived views, not semantic explanations of individual weights. Exports preserve identifiers and omit credentials. Unsupported inspection capabilities are reported explicitly.

### Conversational inference and answer support

Inference resolves an accepted revision and variant, checks artifact compatibility, and builds a bounded context from the selected conversation. Retrieval-based and combined variants receive selected evidence with opaque citation identifiers. Fine-tuned-only generation receives no retrieved passages, including through conversation history; source-bearing context from other variants is not reused. All variants receive the question and applicable domain instructions.

Answer support assessment occurs after generation and may retrieve authoritative evidence independently. It validates citation identifiers and assesses material claims for support, conflict or insufficiency. Fine-tuned-only answers may receive a separate verification report, but the verifier does not rewrite them using retrieved evidence and still label the result fine-tuned-only. Evaluation retains the original answer and distinguishes generation quality from verification or presentation filtering. Unsupported claims are qualified, omitted from presentation, or explicitly marked unsupported; no fabricated citations are permitted.

The conversation store records the selected configuration, question, answer, support status and references. Starting a new conversation clears conversational context without changing prepared artifacts. Conversation content does not enter training or authoritative evidence automatically.

## 4. Interactions and Contracts

### Preparation and inference interactions

```mermaid
flowchart TD
    A[Validated preparation request] --> B[Source acquisition and evidence]
    B --> C[Dataset generation and validation]
    C --> D[Frozen partitions]
    B --> E[Retrieval preparation]
    D --> F[Model adaptation]
    D --> G[Evaluation]
    E --> G
    F --> G
    G --> H[Persist and verify artifacts]
    H --> I[User acceptance]
    I --> J[Conversational inference]
    J --> K[Answer support assessment]
    K --> L[Dashboard presentation]
```

Retrieval and adaptation branches execute only when required by selected variants. Evaluation waits for each variant's required dependencies, not for unrelated failed branches. Dataset generation and held-out evaluation remain required for retrieval-only preparation.

| Boundary | Contract |
| --- | --- |
| Coordination to preparation | Validated instance/revision identity, effective configuration, authorized sources and resources; stage outcomes and artifact references returned |
| Source to dataset/retrieval | Immutable evidence records with source provenance and snapshot identity |
| Dataset to adaptation | Accepted training and applicable validation records only; no held-out reference answers |
| Preparation to evaluation | Prepared variant handles and frozen evaluation records; per-example results and aggregate metrics returned |
| Persistence to inference | Accepted variant manifest and verified dependency handles; no implicit preparation |
| Inference to assessment | Original generated answer, question, variant identity and applicable evidence references; separate support result returned |
| Agent to Dashboard | Structured lifecycle, progress, evaluation, acceptance, inference and error results |

Provider adapters expose capability checks and bounded operations for reasoning, embeddings, adaptation and inference. A deterministic stub supports contract testing but cannot satisfy live model-quality acceptance. Existing Project0 dispatch, reasoning, logging and Dashboard conventions shall be reused where verified. The agent owns its workflow state and presentation mapping; shared infrastructure shall not contain domain-specific behavior.

## 5. Configuration and Failure Behavior

### Configuration

Effective preparation settings are stored per revision. Proposed configuration groups are listed below; exact environment variable names and shared configuration integration require repository inspection.

| Group | Settings |
| --- | --- |
| Sources | Allowed locations, formats, traversal depth, document and byte limits, timeouts |
| Reasoning | Provider, model, generation bounds, structured-output validation and retry limits |
| Dataset | Example targets, seed, partition proportions, duplicate threshold, minimum valid counts |
| Retrieval | Encoder identity, segment token limit, overlap, top-k and context budget |
| Adaptation | Base model, tokenizer, adapter and training settings, checkpoint criterion |
| Evaluation | Frozen question set, rubric, evaluator identity, required metrics and approved thresholds |
| Execution | Device, precision, memory/time limits, external authorization and cancellation capability |
| Persistence | Artifact root, schema version and export policy |
| Inference | Model identity, decoding settings, conversation and context limits |

Local execution is the proposed default; external execution is disabled until authorized. Numerical defaults and supported model combinations shall be established through feasibility testing and documented before implementation acceptance. Credentials are resolved separately from exported configuration. Missing required settings or incompatible combinations fail before the affected operation.

### Lifecycle and failure handling

Preparation runs in a background execution boundary and exposes pending, running, completed, completed with warnings, failed and cancelled states. Progress reports stage identity and actual completed work rather than invented percentages. Cancellation is cooperative at safe operation boundaries; provider calls that cannot be interrupted remain running until their outcome is known. A cancellation request is not a cancelled result. Process restart does not imply automatic resumption; orphaned nonterminal runs are identified as interrupted failures when reconciled.

| Condition | Required behavior |
| --- | --- |
| Invalid source boundary or unauthorized external use | Reject before access or transmission |
| Missing required source | Stop dependent preparation until explicit partial-source authorization is recorded |
| Invalid generated records | Reject records, report reasons; fail dependent stages if minimum requirements are unmet |
| Provider or resource failure | Report stage-specific failure; allow bounded configured retries only where safe |
| Failed variant | Preserve independent valid variants and disclose incomplete comparison |
| Missing or corrupt artifact | Refuse affected reload, reuse or inference |
| Failed evaluation or cancellation | Do not activate incomplete or ineligible variant; preserve earlier accepted revision |
| Insufficient or conflicting answer evidence | Report support status without inventing source facts |

Errors include stage, run identity, safe diagnostic message and retryability where known. Logs exclude credentials and avoid unnecessary source content. No automatic repository modifications or source writes are authorized.

## 6. Constraints and Verification

The design excludes foundation-model training, unrestricted crawling, OCR, automatic interrupted-run recovery and complete semantic interpretation of model internals. Local GPU feasibility, dependency versions, model licensing and compatibility, external artifact transfer, cancellation integration and exact shared platform contracts remain to be verified. No numerical model-quality or resource claims are made.

Verification shall cover deterministic source boundaries and extraction, provenance, duplicate grouping and partition isolation, configuration-specific evidence access, adapter and retrieval compatibility, persistence and integrity checks, acceptance gating, revision preservation, cancellation and instance isolation. Unit tests shall use controlled fixtures and stub providers; integration tests shall exercise actual artifact and workflow contracts; browser acceptance tests shall verify presentation and user decisions. Live model evaluation shall separately record actual models, hardware, metrics and limitations.

The initial VideoQA domain and an unrelated domain shall use the same workflow without domain-specific code. Detailed scenarios, thresholds and execution evidence remain governed by the Chatbot Agent Test Plan, Testing Guide and Test Results. Implementation and validation status shall not be inferred from this proposed design.
