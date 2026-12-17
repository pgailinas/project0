# Chatbot Agent Interface Design

**Version:** 0.1  
**Owner:** Project0  
**Last Updated:** 2026-12-17  
**Status:** Proposed

## 1. Purpose and Scope

This document defines the proposed public interfaces of the Project0 Chatbot Agent, including Dashboard operations, platform dispatch, preparation and inference workflows, provider capabilities, persistent artifacts, configuration, and status and error contracts.

The interfaces support multiple independent chatbot instances prepared from user-designated authoritative sources. They separate long-running preparation from conversational inference and preserve user authority over source access, external execution, evaluation criteria, and activation.

Required behavior is governed by the [Chatbot Agent Functional Specification](Chatbot_Agent_Functional_Spec.md). Component responsibilities and design decisions are governed by the [Chatbot Agent Architecture](Chatbot_Agent_Architecture.md) and [Chatbot Agent Design](Chatbot_Agent_Design.md). Shared interfaces remain governed by the [Dashboard Design](../platform/Dashboard_Design.md), [Component Communication Design](../platform/Component_Communication_Design.md), and [Shared Data Models and Error Contracts](../platform/Shared_Data_Models_and_Error_Contracts.md).

Interface names and fields below are proposed logical contracts, not implemented Python signatures, HTTP endpoints, or verified shared platform extensions.

## 2. Interface Boundaries

| Boundary | Responsibility |
| --- | --- |
| User to Dashboard | Designate sources, configure preparation, inspect progress and results, accept eligible configurations, and conduct conversations. |
| Dashboard to platform dispatch | Submit validated operation requests and receive structured results or run references. |
| Dispatch to Chatbot Agent | Route chatbot operations without implementing agent-specific workflow behavior. |
| Agent to preparation and inference workflows | Supply instance identity, effective settings, authorization, and applicable artifact references. |
| Agent to providers and execution resources | Invoke bounded reasoning, embedding, adaptation, inference, and execution capabilities. |
| Agent to artifact persistence | Resolve, verify, persist, and expose authorized instance-scoped artifacts. |

The Dashboard shall reuse the existing Project0 shell, navigation, styles, and applicable status presentation. Chatbot-specific forms, results, and conversation presentation remain agent-owned. Existing Documentation Agent and Research Agent interfaces shall remain compatible.

## 3. Interface Contracts

### User and browser interface

The proposed agent entry route is `/agents/chatbot`, subject to verification against existing Dashboard routing conventions. The following views describe logical presentation states rather than separate required browser routes.

| View | User inputs and actions | Required presentation |
| --- | --- | --- |
| Instance selection | Select an instance or create a new instance. | Instance name, revision availability, accepted configurations, and preparation status. |
| Preparation request | Enter name, designate sources and acquisition boundaries, select configurations, review effective settings and evaluation criteria, authorize applicable resources, and submit. | Required-field errors, effective settings, source scope, and authorization requirements. |
| Preparation progress | Inspect progress or request cancellation. | Run identity, current stage, completed stages, warnings, failures, and actual cancellation outcome. |
| Evaluation and acceptance | Inspect variant results, access artifacts, accept eligible configurations, or leave them inactive. | Source coverage, dataset statistics, comparative metrics, thresholds, limitations, and acceptance status. |
| Conversation | Select an accepted revision and configuration, submit a question, or start a new conversation. | Question and answer history, selected configuration, evidence references, support status, warnings, and errors. |
| Revision and artifact review | Request a new preparation revision, inspect or export artifacts, or explicitly retire a revision. | Source and configuration differences, reuse outcomes, artifact identity and availability, and affected accepted configurations. |

Preparation inputs shall distinguish local documents, website locations, and repository locations. The interface shall support explicit acquisition boundaries and permitted linked content. Initial document formats are UTF-8 Markdown, plain text, and text-extractable PDF. A supplied URL shall not authorize unrestricted traversal.

The preparation form shall expose selected retrieval-based, fine-tuned, and combined configurations and the effective model, dataset, evaluation, and resource settings. Documented defaults may reduce required user input. External execution and transmission of source content require explicit authorization. Missing required sources discovered during preparation shall be reported with an explicit continuation decision; partial coverage shall remain visible in subsequent results.

Long-running preparation and evaluation submissions shall return control to the browser without blocking ordinary Dashboard navigation. Progress shall be scoped to the submitted run and shall not be inferred from another run. Reloading a progress view shall resolve the actual run state where available. A new submission shall not inherit stale progress or error presentation. Cancellation requests shall remain distinguishable from confirmed cancellation.

The evaluation view shall present individual variant outcomes and comparable results without hiding failed variants or unavailable measurements. Acceptance controls shall be available only for configurations satisfying required thresholds and artifact checks. Execution completion shall not imply acceptance. Previously accepted revisions remain available when replacement preparation fails or is cancelled.

The conversation view shall identify the instance, revision, and configuration in use. Source references shall identify available document, section, page, or repository-path provenance. Fine-tuned-only answers shall distinguish separate verification from evidence supplied during generation. Starting a new conversation shall clear conversational context without changing prepared artifacts. Changing revision or configuration shall not implicitly reuse incompatible conversation context.

### Dispatch and workflow interfaces

The following operation names are descriptive and shall be mapped to verified platform dispatch conventions during implementation.

| Operation | Required request content | Result |
| --- | --- | --- |
| List instances | No domain-specific input required. | Instance summaries and available revisions/configurations. |
| Prepare instance or revision | Name or existing instance identity, sources, selected variants, effective configuration, and applicable authorization. | Run reference or explicit request failure. |
| Inspect preparation | Run identity. | Run-scoped lifecycle, stage progress, warnings, and available results. |
| Authorize partial-source continuation | Run identity, affected source identifiers, explicit decision. | Recorded decision and actual workflow outcome. |
| Request cancellation | Run identity. | Cancellation request outcome and current lifecycle state. |
| Accept configuration | Instance, revision, variant identity, explicit acceptance. | Acceptance and activation outcome or refusal. |
| Retire revision | Instance and revision identity, explicit retirement decision. | Updated availability or refusal. |
| Start conversation | Instance, accepted revision and variant identity. | Conversation identity or failure. |
| Submit question | Instance, revision, variant, nonblank question, optional conversation identity. | Structured inference result. |
| Inspect or export artifact | Instance, revision, applicable variant, artifact identity. | Authorized metadata or content, or explicit failure. |

The agent shall independently validate operation scope, identity, authorization, and applicable state. Browser controls alone shall not enforce acceptance, source access, or artifact isolation. An operation referencing an incompatible instance, revision, variant, conversation, or artifact shall fail without changing unrelated state.

Preparation shall consume recorded effective settings and authorized sources and return stage outcomes and artifact references. Inference shall consume verified accepted artifacts and shall not implicitly invoke preparation, change the active configuration, or expand source boundaries.

### Provider and execution interfaces

| Capability | Input boundary | Output boundary |
| --- | --- | --- |
| Structured reasoning | Bounded evidence and task-specific request. | Validated structured output or explicit provider/validation failure. |
| Embedding | Authorized evidence segments or queries and encoder configuration. | Numeric representations with identity, dimensions, and applicable record mappings. |
| Model adaptation | Base model identity, accepted training and applicable validation records, training settings, authorized execution resources. | Adapted model or adapter references, training history, and execution outcome. |
| Answer generation | Selected model, question, bounded permitted conversation context, and retrieved evidence only for applicable variants. | Original generated answer, applicable citation identifiers, and available execution measurements. |
| Answer support assessment | Original answer, question, variant identity, and authoritative evidence available for verification. | Separate support assessment, validated references, and limitations. |
| Execution | Authorized operation, resource settings, and required dependencies. | Capability checks, actual progress, cancellation capability, resource measurements, and outcome. |

Providers shall expose applicable capability and compatibility checks before dependent work begins. Existing Project0 reasoning interfaces shall be reused where verified. Embedding, adaptation, and execution interfaces shall not be assumed to exist in the current shared platform. Local execution is the proposed default; external execution requires authorization. Deterministic stub results support contract tests but do not establish live model quality.

Fine-tuned-only generation shall receive neither retrieved passages nor source-bearing history from another variant. Separate assessment may access source evidence after generation but shall not silently rewrite the generated answer as retrieval-grounded output.

### Persistence and artifact interface

Artifact access shall use instance, revision, and applicable variant identities rather than unrestricted filesystem paths. The persistence boundary shall expose manifest metadata, dependency references, integrity and compatibility checks, and authorized inspection or export. Required artifacts shall be verified before reuse, activation, or inference.

Inspectable artifacts include source inventories and evidence mappings, accepted and rejected examples, partition assignments, embedding arrays and dimensions, applicable adapter metadata and weight tensors, training loss history, and per-question evaluation results. Unsupported examination capabilities shall be reported. Exported artifacts shall retain provenance and omit provider credentials.

### Configuration interface

Effective settings shall be resolved and recorded before execution. Configuration groups are defined by the Chatbot Agent Design and include sources, reasoning, dataset, retrieval, adaptation, evaluation, execution, persistence, and inference. The interface shall distinguish defaults from user selections, reject incompatible settings before affected stages, and preserve the effective configuration with each revision.

Credentials shall be resolved separately from exported settings. Exact environment variable names, default values, request schemas, browser methods, and shared configuration integration remain subject to repository inspection and feasibility testing.

## 4. Data and Error Contracts

### Logical data models

| Record | Required information |
| --- | --- |
| Instance summary | Instance identity and name, revision references, available accepted configurations, and status. |
| Source descriptor and inventory | Source identity, origin, authorized boundaries, snapshot or version reference, acquisition outcome, extraction limitations, and provenance. |
| Preparation request | Instance or new name, source descriptors, selected variants, effective settings, evaluation criteria, and applicable authorization. |
| Preparation result | Instance, revision and run identity, timestamps, lifecycle, stage outcomes, source inventory, dataset statistics and partitions, variant results, artifact references, evaluation, warnings, and applicable error. |
| Evaluation result | Variant and evaluation-set identity, model and evidence-access conditions, scoring method, metrics, denominators, sample counts, thresholds, outcomes, resource measurements, and limitations. |
| Artifact reference | Instance, revision, applicable variant, artifact identity and type, schema/version, dependency and integrity information, and availability. |
| Acceptance record | Instance, revision, variant, eligibility outcome, user decision, and activation outcome. |
| Inference request | Instance, accepted revision and variant, question, and optional conversation identity. |
| Inference result | Instance, revision, variant, conversation identity, question, answer, applicable source references, support status, warnings, optional error, and available measurements. |
| Support assessment | Original answer association, evidence references, support outcome, assessment method, and limitations. |

These records define semantic requirements, not finalized serialization schemas. Shared identity, timestamp, status, and error representations shall follow verified Project0 contracts where applicable. Missing measurements shall remain distinguishable from zero values.

### Lifecycle and status

Preparation lifecycle states are pending, running, completed, completed with warnings, failed, and cancelled. Cancellation requested is an operation outcome or progress indicator, not a terminal lifecycle state. Interrupted runs shall be reconciled as interrupted failures rather than automatically resumed.

Instance availability shall distinguish unprepared, prepared awaiting acceptance, and accepted configurations. Variant preparation outcome, evaluation threshold satisfaction, user acceptance, and active availability shall remain separately represented. Independent successful variants may remain eligible when another variant fails, with the incomplete comparison disclosed.

Inference shall distinguish generation success from factual support. Support outcomes shall distinguish supported, insufficient evidence, conflicting evidence, and outside-domain questions; unsupported material claims shall be qualified, omitted from presentation, or explicitly identified. A provider or artifact failure shall not be presented as an ordinary unsupported-answer outcome.

### Error contract

Errors shall identify the affected operation or stage, applicable run or instance identity, a safe diagnostic message, and retryability where known. Warnings shall preserve material limitations and partial outcomes. Exact error codes and exception mappings shall follow verified shared contracts.

| Condition | Interface behavior |
| --- | --- |
| Invalid input or incompatible identity | Reject the request without modifying unrelated state. |
| Unauthorized source or external execution | Refuse access or transmission before the affected operation. |
| Incomplete required sources | Report missing material and require explicit continuation authorization. |
| Invalid generated examples | Report rejection reasons and fail dependent stages when minimum requirements are unmet. |
| Provider, resource, or preparation failure | Report stage-specific failure and actual partial outcomes. |
| Missing, corrupt, or incompatible artifacts | Refuse affected activation, reuse, or inference. |
| Failed evaluation or incomplete preparation | Refuse acceptance of the affected configuration. |
| Cancellation not yet effective | Report the request and actual running state until the outcome is known. |
| Insufficient or conflicting evidence | Return the applicable support outcome without inventing facts or references. |

Errors, logs, and exports shall not expose credentials or unnecessarily disclose source content. The browser shall present agent results without converting warnings or failures into unsupported success claims.

## 5. Guarantees and Limitations

The proposed interfaces preserve source read-only authority, instance isolation, explicit resource authorization, evaluation and acceptance boundaries, and traceable artifact ownership. They shall not authorize source modification, autonomous repository changes, unrestricted crawling, foundation-model training, or automatic use of conversations as training data.

Preparation shall be bounded by recorded settings. Inference shall use the selected accepted configuration without implicit retraining or source expansion. Persistence does not guarantee interrupted-run recovery. Source references and automated support assessments do not guarantee factual correctness, and artifact examination does not guarantee semantic interpretation of model weights.

Verification shall cover request validation, dispatch compatibility, browser progress and cancellation, acceptance gating, revision preservation, provider isolation, configuration-specific evidence access, artifact access and integrity, conversation isolation, and accurate result and error presentation. Live provider and model-quality evidence shall remain separate from stub-based interface tests.

The proposed route, operation names, record schemas, shared status mappings, background execution integration, and provider capabilities require verification against the existing repository before implementation. Detailed test scenarios and execution evidence shall be maintained in the Chatbot Agent Test Plan, Testing Guide, and Test Results. This document does not claim implemented or validated interfaces.
