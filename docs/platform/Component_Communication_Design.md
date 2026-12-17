# Component Communication Design

**Version:** 1.2
**Owner:** Project0
**Last Updated:** 2026-12-17
**Source Baseline:** `main` at `eedad41a4a055ca79cdaf623a598103b5db902df`

## Executive Summary

Project0 components communicate through typed, in-process requests and results.
Workflow and reasoning implementations remain synchronous, while Dashboard
submission routes can delegate long-running calls to the shared background-run
manager and return before those calls finish. `PlatformDispatcher` assembles
shared services and directly invokes the Documentation and Research workflows;
the generic `WorkflowEngine` orchestrates only generic task sequences and the
context startup path. Human review and deterministic safeguards remain between
model-generated documentation proposals and repository writes.

The proposed Chatbot Agent extends this composition with separate preparation
and inference paths, revision-scoped persistent artifacts, and AI/ML execution
interfaces. The proposed additions below are not implementation evidence at
the pinned source baseline.

## Purpose and Scope

This document defines runtime composition, call paths, lifecycle events, error
propagation, state ownership, and controlled-update boundaries. Agent-specific
algorithms remain in agent documentation. [Shared Data Models and Error
Contracts](Shared_Data_Models_and_Error_Contracts.md) owns detailed object
definitions.

The design uses direct calls plus process-local background execution, typed protocols, frozen
dataclass results where defined, repository-relative paths, deterministic
services when reasoning is unnecessary, explicit review before writes, and
dependency injection. Frozen records provide shallow rather than deep
immutability.

## Component Design

### Runtime composition and dispatch

`python -m project0.main` configures logging, creates a dispatcher, runs one
startup documentation-context workflow through the generic engine, and reports
its result. `python -m project0.dashboard.dashboard_app` creates the configured
FastAPI application, reasoning providers, separate agent dispatchers and UI
services, agent routes, and shared/agent static assets.

```mermaid
flowchart TD
    Entry["CLI or Dashboard"] --> Dispatcher["Platform Dispatcher"]
    Dispatcher --> Engine["Generic Workflow Engine"]
    Engine --> Context["Context Builder"]
    Dispatcher --> Documentation["Documentation Workflow"]
    Dispatcher --> Research["Research Workflow"]
```

The dispatcher exposes context, Documentation, Research, review-submission, and
Documentation-state operations. It validates startup; creates repository,
context, generic workflow, and skill services; and conditionally assembles
agent workflows when dependencies exist.

### Generic engine and shared services

`WorkflowEngine` validates a non-empty name/task list, executes tasks in order,
records timestamps, stops after the first failure, and returns typed task and
workflow results. Injected publishers receive `WorkflowStarted`,
`WorkflowCompleted`, `WorkflowFailed`, `TaskStarted`, `TaskCompleted`, and
`TaskFailed`; events are neither persisted nor controlling. Validation,
artifact, approval, and audit events are absent.

Repository Service performs deterministic discovery and UTF-8 reads for
supported extensions, contains repository-relative paths, returns structured
read/list errors, preserves partial batch success, and excludes generated/cache
directories. Context Builder applies a workflow rule, filters metadata, reads
selected documents, and returns a `ContextPackage`. Discovery failure fails the
package; partial read failures warn; an empty selection completes with warnings.

Knowledge Service separately scans `docs/**/*.md`, builds an in-memory index,
selects and formats up to five documents by default, and serves ordinary
Documentation requests. Explicit paths suppress broad query matching. The
default Documentation Workflow disables baseline documents. Source-grounded
requests bypass broad selection and read only requested targets and sources.

### Reasoning, validation, artifacts, and skills

Reasoning Service converts a `ReasoningRequest` through `PromptBuilder` into a
provider request, calls Ollama or a stub, validates structured output, and
returns a `ReasoningResult`. Supported provider/parsing/validation failures
become failed results. Active skills are appended to system instructions and
recorded in metadata.

Validation Service executes every configured validator and converts unexpected
validator exceptions into failed results without stopping later validators.
Any failure produces aggregate `failed`; otherwise warnings produce
`passed_with_warnings`; otherwise `passed`. The default Documentation Workflow
uses Markdown, Link, and MkDocs validators, not the implemented Documentation
Consistency validator. Research uses its own structured-output and grounding
checks.

Markdown location services identify bounded sections. Documentation Workflow
owns proposal validation and in-memory review. Only approved, matching proposals
reach Repository Update Service, which enforces repository containment,
existing Markdown targets, stale-content checks, bounded edits, and atomic
replacement. It does not commit, push, publish, or deploy. Final validation and
path-scoped Git differences follow approved writes.

Skill Registry discovers and validates immediate `skills/<name>/SKILL.md`
definitions, loads selected instructions, and never executes or selects them.
Only source-grounded Documentation proposal generation currently loads
`strict-documentation-editor`; Research receives no registry.

### Proposed Chatbot Agent composition

The proposed dispatch path follows the existing dedicated-workflow pattern.
The Dashboard retains the shared shell and agent-owned routes; the dispatcher
assembles Chatbot Agent dependencies and delegates to agent-owned coordination.
The generic engine need not orchestrate chatbot-specific stages.

```mermaid
flowchart TD
    UI[Dashboard chatbot routes] --> D[Platform Dispatcher]
    D --> C[Chatbot Agent coordination]
    C --> P[Preparation and evaluation]
    C --> I[Conversational inference]
    P --> E[AI/ML provider and execution interfaces]
    I --> E
    P --> A[Revision-scoped artifact persistence]
    I --> A
```

Existing reasoning and artifact-location services may be reused where their
contracts suffice. Embedding, retrieval, adaptation, inference and execution
capabilities require explicit interfaces; the existing structured reasoning
contract does not establish these capabilities. Chatbot semantic retrieval
does not replace the current Documentation Knowledge Service. Shared extensions
shall remain generic and preserve existing agent contracts. See the
[Chatbot Agent Architecture](../chatbot-agent/Chatbot_Agent_Architecture.md)
and [Design](../chatbot-agent/Chatbot_Agent_Design.md).

## Interactions and Contracts

Documentation Workflow coordinates context, reasoning, placement, validation,
review, updates, and Git differences, retaining review state in memory. Gap
analysis precedes source-grounded proposals. Stage 2 sends the provider a
compact rewrite context containing the request, exact target claim, verified
gap, and source evidence, while retaining the complete repository context for
deterministic validation. When Stage 1 identifies exactly one claim for the
proposal path, the workflow assigns that verified claim as the anchor instead
of relying on provider location output. Deterministic checks retain authority.
Revise returns inputs for resubmission; Reject and Skip do not write; Approve
may proceed through application and final validation.

Research Workflow directly coordinates strategy, queries, providers,
metadata/evidence, evaluation, optional context analysis, paper analysis,
direction analysis, and artifacts. It returns state and statistics through
`ResearchResult`; Direction Analysis failure is isolated as a warning.

Dashboard registers agent routers before the generic fallback. Shared routes
are `/`, `/documentation`, `/agents/{agent_identifier}`, `/api/status`,
`/api/system-status`, and `/api/docs`. System status reports configured
provider/model and instantaneous GPU data, not workflow telemetry or durable
state.

`BackgroundRunManager` accepts an agent identifier and callable, assigns a UUID,
and records queued, running, completed, or failed state with timestamps. Agent
routes retain ownership of run/status URLs and presentation. Research augments
run lifecycle with its existing backend workflow-stage snapshot. Documentation
polls platform run lifecycle and reloads its run URL for review or completion.

Typed protocol families cover repository, generic workflow/events, context,
knowledge, reasoning/provider, validation, artifacts, skills, Documentation,
review/update/diff, and Research boundaries. Project0 does not route every call
through the generic engine or normalize all results into one envelope.

### Proposed Chatbot Agent interactions

Preparation and evaluation submissions return control to the browser while
agent-owned coordination reports run-scoped progress. Reuse of
`BackgroundRunManager` is conditional on capability verification. Its existing
queued/running/completed/failed states do not establish cancellation or durable
execution. Cancellation requests and confirmed cancellation are distinct;
agent lifecycle outcomes must not be inferred solely from manager completion.

Preparation records effective configuration, source provenance, datasets,
model and retrieval artifacts, and evaluation outcomes by instance and
revision. Explicit acceptance activates only eligible configurations.
Inference resolves and verifies the selected accepted revision and configuration
without implicit preparation, retraining, or source expansion. Conversation
state is scoped to the selected instance and configuration. Answer support
assessment remains distinct from generation.

Persistent artifacts and acceptance records are authoritative for prepared
state across restarts; transient progress is not. Interrupted runs are
reconciled as interrupted failures, not automatically resumed. Failed or
cancelled replacement preparation preserves previously accepted revisions.
Artifact access uses scoped identities rather than unrestricted paths.
Detailed operation and lifecycle contracts belong in the
[Chatbot Agent Interface Design](../chatbot-agent/Chatbot_Agent_Interface_Design.md).

## Configuration and Failure Behavior

Dashboard composition recognizes `ollama` and `stub`, with agent-specific model
selection. Logging uses `PROJECT0_LOG_LEVEL`; no persistent audit log exists.

Errors are boundary-specific: invalid workflow/dispatcher requests can raise
`ValueError`; missing optional workflows and Git failures raise `RuntimeError`;
task exceptions become failed task/workflow results; repository failures usually
become `RepositoryError`; context and validation services aggregate supported
errors; Reasoning Service converts supported provider/parsing failures; and
workflow services may return their own failed states. Callers must honor each
boundary instead of assuming exception-only or result-only behavior.

### Proposed Chatbot Agent failure boundaries

Provider capability, resource authorization, configuration, source acquisition,
model execution, evaluation and artifact integrity failures are reported at
the affected boundary. Unsupported capabilities do not silently substitute
providers or configurations. Independent variant outcomes remain visible;
failed or incompatible artifacts cannot become eligible for activation.
External execution, including Colab, requires explicit authorization and
recorded outcomes; no distributed execution capability is assumed. Errors
shall avoid exposing credentials or unnecessary source content.

## Constraints and Verification

All current workflows and reasoning calls are synchronous and in process. The
Dashboard runs selected calls in a local thread-pool executor, but there is no
message queue, external worker, distributed transport, or durable workflow/run/
review store. State is retained in background-run records, returned results, or
the Documentation Workflow instance and is lost on restart. Run records do not
expire automatically and are not shared across server processes. Each agent
router defaults to one background worker; Research stage telemetry remains a
single global snapshot.

Focused unit and integration sources cover dispatch, workflows, repository,
context/knowledge, reasoning, validation, locations, updates, Git differences,
skills, Dashboard composition/routes, and assembled agent paths. Browser and
live-provider checks require separate environments. This record describes
source and test inventory at the baseline; it does not claim execution.

### Proposed Chatbot Agent verification

Verify dispatch and provider contracts, nonblocking submissions, run-scoped
progress, cancellation outcomes, restart reconciliation, artifact integrity
and reload, acceptance gating, conversation isolation, and regression of
existing agent paths. The [Chatbot Agent Test Plan](../chatbot-agent/Chatbot_Agent_Test_Plan.md)
owns detailed scenarios. Exact shared interface changes, execution transport,
and storage mechanisms remain subject to repository inspection and feasibility
verification. No Chatbot Agent implementation or test success is claimed.
