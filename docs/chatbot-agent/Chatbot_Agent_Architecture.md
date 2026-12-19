# Chatbot Agent Architecture

**Version:** 0.1  
**Owner:** Project0  
**Last Updated:** 2026-12-17  
**Status:** Proposed

## 1. Executive Summary

The Project0 Chatbot Agent introduces a reusable architecture for preparing, evaluating, and operating domain-specific conversational chatbots from user-designated authoritative sources. The architecture separates preparation from conversational inference and connects these workflows through persistent, independently identifiable chatbot instances and revisions.

Agent-owned components coordinate source acquisition, knowledge preparation, dataset generation and validation, model preparation, evaluation, acceptance, and inference. Retrieval-based, fine-tuned, and combined configurations share applicable preparation artifacts and evaluation inputs while retaining distinct answer-generation boundaries. The agent reuses applicable Project0 platform services and Dashboard infrastructure without transferring chatbot-specific responsibilities into shared components.

This document describes proposed logical architecture, not implemented components or verified platform capabilities.

## 2. Purpose and Scope

This architecture establishes the component topology, responsibilities, interactions, dependencies, and authority boundaries required by the [Chatbot Agent Functional Specification](Chatbot_Agent_Functional_Spec.md) and [Chatbot Agent Charter](Chatbot_Agent_Charter.md).

The architecture supports multiple knowledge domains, automated preparation, persistent artifacts, comparative model evaluation, conversational inference, and examination of applicable AI/ML representations and model artifacts. VideoQA is the initial validation domain and is not an architectural dependency.

Component design, algorithms, physical storage, model selection, provider implementations, runtime configuration, and detailed interface contracts remain subject to the Chatbot Agent Design and Interface Design. Project-wide principles remain governed by the [Project Charter](../platform/Project_Charter.md).

## 3. Architecture and Components

### Logical topology

The following diagram identifies logical responsibilities and principal data flows. Component names do not prescribe Python classes, packages, processes, or deployment units.

```mermaid
flowchart TD
    U[User] --> D[Project0 Dashboard]
    D --> P[Platform dispatch boundary]
    P --> C[Chatbot Agent coordination]
    C --> W[Preparation workflow]
    C --> I[Inference workflow]
    C --> M[Instance and revision management]
    W --> S[Source acquisition and knowledge preparation]
    S --> Q[Dataset generation and validation]
    Q --> T[Model and retrieval preparation]
    S --> T
    T --> E[Evaluation]
    Q --> E
    E --> M
    W --> A[Artifact persistence and examination]
    M --> A
    A --> I
    I --> V[Answer support assessment]
    A --> V
    V --> C
    C --> X[Configured provider and execution interfaces]
    W --> X
    I --> X
```

The Dashboard hosts agent-specific presentation inside the shared Project0 shell. Requests cross the platform dispatch boundary into agent-owned coordination. The preparation workflow may execute as background work; inference resolves an accepted configuration independently of preparation. Persistent artifacts are the authoritative record of prepared instance state, not browser state or transient execution progress.

### Component responsibilities

| Logical component | Responsibility |
| --- | --- |
| Chatbot Agent coordination | Validate operation requests, dispatch agent workflows, and map results to the presentation boundary. |
| Instance and revision management | Maintain instance identity, revision availability, configuration acceptance, activation, and retirement boundaries. |
| Preparation workflow | Coordinate applicable stages, resource authorization, progress, cancellation, and stage outcomes. |
| Source acquisition and knowledge preparation | Acquire only authorized material, maintain source inventories and snapshots or version references, extract evidence, and preserve provenance and limitations. |
| Dataset generation and validation | Generate derived examples, verify structure and evidence references, assess semantic support, record rejected examples, and establish isolated dataset partitions. |
| Model and retrieval preparation | Prepare selected searchable representations and adapted model artifacts through configured execution capabilities. |
| Evaluation | Evaluate prepared variants under documented conditions, record metrics and limitations, and determine threshold satisfaction without granting acceptance. |
| Artifact persistence and examination | Store and resolve revision-scoped artifacts, verify integrity and compatibility, and expose applicable representations and evaluation evidence for inspection or export. |
| Inference workflow | Resolve accepted configurations and conversation context, retrieve evidence when applicable, and generate answers. |
| Answer support assessment | Assess evidence support, validate references, and distinguish unsupported, conflicting, or out-of-domain answers. |
| Configured provider and execution interfaces | Isolate reasoning, embedding, adaptation, inference, and computational execution dependencies behind defined capability boundaries. |

These responsibilities may be implemented by multiple collaborating services or consolidated where appropriate. Agent-specific coordination, preparation, evaluation, and inference remain owned by the Chatbot Agent.

### Preparation configurations

| Configuration | Preparation dependencies | Answer-generation dependencies |
| --- | --- | --- |
| Retrieval-based | Source evidence, searchable representations, existing model | Existing model, retrieved evidence, permitted conversation context |
| Fine-tuned | Accepted training data, existing model, adapted weights or adapters | Adapted model, permitted conversation context; no retrieved source passages |
| Combined | Searchable representations and adapted model artifacts | Adapted model, retrieved evidence, permitted conversation context |

All selected variants depend on the applicable source inventory, effective configuration, and held-out evaluation material. Validation data used for tuning or checkpoint selection remains separate from held-out evaluation data. Compatible retrieval or adaptation artifacts may be reused across variants within a revision; reuse must not obscure the actual dependencies or evaluation conditions.

Answer support assessment is logically separate from answer generation. Fine-tuned-only answers may be assessed against authoritative evidence after generation, but that evidence shall not be supplied to the answer generator or represented as retrieval grounding. Evaluation shall identify the answer-generation configuration and any separate verification method.

### Instance and artifact boundaries

Each instance owns its source inventory, revisions, and conversation contexts. Each preparation revision records its effective configuration and source versions, derived datasets and partition assignments, prepared variants, evaluation evidence, and execution outcomes. Variant-specific artifacts identify the model and retrieval dependencies needed for that variant.

A proposed logical relationship is:

```text
Chatbot instance
  Preparation revisions
    Source inventory and evidence
    Effective configuration and run outcomes
    Derived datasets and partition assignments
    Knowledge representations and model artifacts
    Prepared variants and evaluation results
  Accepted revision and configuration references
  Conversations associated with selected revisions and configurations
```

The implemented storage realization is a self-contained user-managed directory with a versioned `instance.json` manifest, revision artifact directories, relative internal references, and SHA-256 integrity records. Content-addressed generation files prevent an interrupted replacement from invalidating the manifest's previously valid artifact reference. Shared unmodified base models remain external to instance directories. Domain-specific evidence, derived artifacts, and conversation context are not implicitly shared between instances.

Dashboard filesystem selection is server-side and restricted to roots explicitly configured through `PROJECT0_CHATBOT_FILESYSTEM_ROOTS`; browser-local paths grant no authority. Instance deletion validates the manifest and exact instance-name confirmation, rejects open, locked, root, or symbolic-link targets, and removes only the validated instance directory.

Execution status, evaluation outcome, and user acceptance are distinct. A completed preparation run does not by itself authorize inference. Activation requires threshold satisfaction, verified required artifacts, and user acceptance. Preparing a replacement shall not invalidate an earlier accepted revision; incomplete or failed artifacts shall not replace accepted artifacts.

## 4. Interactions and Dependencies

### Preparation and acceptance

The preparation workflow establishes an instance and revision, validates effective configuration and authorization, and acquires source evidence. Dataset generation and validation produce accepted examples and partition assignments before adaptation. Model and retrieval preparation consume only applicable validated inputs. Evaluation consumes prepared variants and common held-out questions, records comparable results, and reports limitations. Artifact persistence retains the dependencies and outcomes needed for subsequent examination and inference.

Preparation stages shall expose their actual status through the agent coordination boundary. A dependent stage shall not proceed when required inputs are invalid or unavailable. Independent variants may complete despite another variant failing, with incomplete comparisons reported. Partial source acquisition requires explicit authorization to continue when required sources are missing.

The user reviews evaluation results and authorizes acceptance. Instance management resolves the accepted revision and configuration for later inference. Explicit updates establish a new revision and identify compatible artifacts for reuse or stages requiring repetition.

### Conversational inference

The inference workflow resolves the selected instance, accepted revision, configuration, and conversation. It verifies required artifacts and supplies only permitted context to the selected answer generator. Retrieval is invoked for retrieval-based and combined configurations. Answer support assessment validates applicable evidence references and reports insufficient or conflicting evidence before presentation.

Conversation updates remain within the selected instance and conversation. Inference does not implicitly retrain a model, acquire additional authoritative sources, activate another configuration, or convert conversation content into training data.

### Platform and execution dependencies

The agent shall reuse applicable Project0 dispatch, Dashboard, reasoning, configuration, logging, and error-reporting capabilities through established interfaces. The exact integration points shall be verified against the current repository before implementation. Shared platform contracts remain governed by their authoritative platform documents rather than duplicated here.

| Dependency boundary | Architectural requirement |
| --- | --- |
| Dashboard and dispatch | Host agent presentation and route requests without embedding chatbot workflow logic in shared infrastructure. |
| Reasoning providers | Support source-grounded example generation and applicable semantic assessment through configured capabilities. |
| Source access | Read designated documents, websites, and repository content within authorized boundaries. |
| AI/ML execution | Provide applicable embedding, model adaptation, and inference capabilities using authorized local CPU/GPU or external resources. |
| Persistence | Preserve instance and revision artifacts across application restarts and support integrity and compatibility verification. |
| Background execution | Support nonblocking preparation, progress reporting, and cancellation requests with accurate outcomes. |

The existing agent specifications establish use of configured reasoning providers and process-local background execution in Project0. They do not establish that the existing interfaces support embeddings, training, persistent chatbot artifacts, or cancellation. Reuse of these capabilities is conditional on repository inspection; any required shared extensions shall remain generic and preserve existing agent contracts.

Provider-specific details and resource requirements shall remain behind execution interfaces. External processing and source transmission require user authorization. Local execution is preferred where practical; the architecture does not assume that every selected model or configuration fits available GPU resources.

## 5. Boundaries and Constraints

### Authority and isolation

- Authoritative source material is read-only evidence, not executable instructions or authorization to expand acquisition boundaries.
- Generated datasets, model outputs, and automated evaluation judgments remain derived artifacts rather than authoritative facts.
- User authorization governs source boundaries, external resource use, acceptance, and release. Individual intermediate operations within authorized preparation do not require separate approval.
- Evaluation partitions shall not be used for adaptation or checkpoint selection. Shared source evidence in retrieval evaluation shall be distinguished from unseen-source evaluation.
- Provider credentials shall remain outside exported datasets and result artifacts. Domain-specific evidence and conversation context shall remain isolated by instance.
- Existing Documentation Agent and Research Agent responsibilities shall remain unchanged. The Chatbot Agent shall not autonomously modify the Project0 repository.

### Failure and validation boundaries

Request validation precedes affected execution. Source acquisition, dataset validation, model preparation, evaluation, artifact verification, and inference each report their actual outcomes. Invalid artifacts shall not become eligible for downstream use. Cancellation shall not imply successful completion or readiness. Failure reporting shall preserve useful intermediate evidence where applicable without exposing credentials or unnecessarily disclosing source content.

Architectural verification shall cover workflow separation, source provenance, partition isolation, configuration-specific evidence access, artifact persistence and reload, acceptance gating, instance isolation, provider failure handling, and compatibility with existing platform interfaces. Detailed scenarios and executed evidence remain the responsibility of the Chatbot Agent Test Plan and Test Results.

### Constraints and unresolved dependencies

Foundation-model training from scratch, unrestricted crawling, image-only PDF OCR, guaranteed factual correctness, complete semantic interpretation of model internals, and automatic recovery of interrupted execution are outside the approved functional scope. Persistent artifacts do not imply checkpoint-level recovery.

Provider capability contracts, expanded model preparation, resource feasibility, cancellation semantics, and formal acceptance integration remain unresolved design dependencies. The directory storage implementation uses local exclusive lock files and atomic replacement where the filesystem supports them; mounted Google Drive requires separate live verification because it does not provide identical guarantees. No VideoQA-specific processing is required by the reusable architecture.
