# Implementation Status

**Version:** 1.7
**Owner:** Project0
**Last Updated:** 2026-12-17
**Source Baseline:** `main` at `0caecccde37ca8a0e1c02bb8014b4fe1da906d87`

---

## Purpose and Authority

This document summarizes Project0 capabilities visible in source, tests,
templates, configuration, and Markdown documentation.

Status terms mean:

- **Implemented** — production source for the capability exists at the pinned
  commit.
- **Partially realized** — meaningful source exists, but a named deliverable or
  integration is absent or incomplete.
- **Verification incomplete** — source or tests exist, but applicable validation
  was not shown to pass for the pinned commit.
- **Planned; not verified** — future scope is documented; implementation and
  executed verification have not been established.
- **Not implemented** — no shared platform implementation was found.

Implementation, test-source presence, and executed verification are separate
facts. Phase labels organize project history; they do not establish validation.
The [Implementation Roadmap](Implementation_Roadmap.md) owns phase objectives
and future sequencing. The [Testing Guide](Testing_Guide.md) owns commands, and
the platform display record reports the Dashboard's current test text.

## Current or Planned State

**Latest named roadmap phase:** Phase 18 — Chatbot Agent Integration and Generalization
**Latest phase with recorded implementation evidence:** Phase 14 — Project0 Agent Skills Foundation
**Implementation state:** Source corresponding to Phases 1–14 is present
**Repository-wide verification state:** Complete regression not established for the current baseline

The complete phase register below presents Phases 1–18 in roadmap order,
including Phase 12 — Documentation Agent Enhancement. Current defects and
incomplete verification prevent an unconditional all-phases-complete and
verified claim. Phases 15–18 are planning additions dated 2026-12-17;
they do not change the pinned source audit or establish a new evidence commit.

| Phase | Capability | Current state |
| --- | --- | --- |
| 1 | Foundation | Implemented |
| 2 | Core Platform Services | Implemented |
| 3 | Repository Knowledge Services | Implemented; in-memory, non-semantic retrieval |
| 4 | AI Reasoning Integration | Implemented for Ollama and deterministic stub reasoning |
| 5 | Validation Services | Implemented with a default-workflow integration gap |
| 6 | Workflow Integration | Implemented; state remains in memory |
| 7 | Dashboard Framework | Implemented with documented limitations |
| 8 | Documentation Agent User Interface | Implemented |
| 9 | Testing and Verification | Verification incomplete |
| 10 | Platform Validation Consolidation | Partially realized; no separate Platform Test Plan |
| 11 | Research Agent Foundation and Functional Validation | Implemented |
| 12 | Documentation Agent Enhancement | Implemented |
| 13 | Research Agent Context-Aware Literature Analysis | Implemented |
| 14 | Project0 Agent Skills Foundation | Implemented; verification incomplete |
| 15 | Chatbot Agent Foundation, Retrieval, and retrieval-only Dashboard | Implemented; verification incomplete |
| 16 | Chatbot Agent Dataset Generation and Model Adaptation | Planned; not verified |
| 17 | Chatbot Agent Evaluation and Artifact Examination | Planned; not verified |
| 18 | Chatbot Agent Integration and Generalization | Planned; not verified |

### Shared platform

Implemented platform capabilities include Python 3.12+ `src`-layout packaging,
environment settings, logging, repository-structure startup validation,
repository containment and Markdown-safe updates, Git differences,
deterministic context and repository-knowledge processing, provider-neutral
structured reasoning, Ollama and stub providers, composable documentation
validation, synchronous workflow/dispatcher composition, the shared
FastAPI/Jinja2 Dashboard shell, and process-local background execution for
long-running agent submissions.

Startup validation does not verify dependencies, compilation, tests, MkDocs,
Git state, Ollama, models, or research providers. Knowledge retrieval has no
embedding model, vector store, semantic service, or durable index. The generic
Workflow Engine runs generic task sequences and the context workflow; dedicated
Documentation and Research coordinators are dispatched directly.

The executable Dashboard registers Documentation, Research, and Chatbot Agent
work areas. Chatbot preparation reuses the process-local background-run manager.

The default Documentation Workflow composes Markdown, Link, and MkDocs
validators. Documentation Consistency is implemented and explicitly exercised,
but is not included in that default tuple. The executable Dashboard registers
all three agent work areas; the module-level `app` remains the bare shared shell.

### Documentation Agent

The Documentation Agent implements repository-context and optional
source-grounded reasoning, localized proposals, human review, controlled
Markdown application, preliminary/final validation, Git differences, and
Dashboard presentation. Review state is in memory; only approved supported
updates are applied; deterministic rules remain authoritative over model output;
and no automatic commit, push, pull request, publication, or deployment occurs.
Source-grounded proposal generation sends a compact exact-claim rewrite context
to the model while retaining full context for deterministic validation. When
one verified claim is available, the workflow assigns its anchor rather than
depending on model location output. Dashboard request and review submissions
return promptly and continue through platform-managed, process-local background
runs.

### Research Agent

The Research Agent implements research planning, bounded multi-query retrieval,
Semantic Scholar/OpenAlex/OpenReview/Crossref/arXiv/stub adapters, optional PDF,
Markdown, or text context, provenance, evidence acquisition, per-paper analysis,
evaluation, synthesis, grounded Direction Analysis, and Dashboard presentation.
Live behavior depends on configured providers; deterministic regression uses
stubs; Dashboard submission uses a process-local background run; no durable
research-session store exists; and the shared Skill Registry
is not passed to the Research Workflow.

### Chatbot Agent

The [Chatbot Agent](../chatbot-agent/index.md) implements portable directory-based
instance and revision management, authorized server-side filesystem selection,
safe confirmed instance deletion, bounded file, recursive directory, web-page,
and recursive website acquisition, extraction and chunking,
Ollama or deterministic embeddings, semantic/BM25/hybrid retrieval, sequential
retrieval-only generation and independent support assessment, and a shared-shell
Dashboard work area. Evaluation authorization is explicitly distinct from
formal acceptance; ordinary inference remains acceptance-gated. Versioned
manifests, relative artifact references, integrity digests, and conflict guards
preserve prepared revisions and conversations across process restarts. Pending
source modifications create new revisions without altering prepared revisions.
The Chatbot Dashboard derives source boundaries, recursively discovers bounded
directory and website content without a user depth setting, and performs
inference through nonblocking background runs with duplicate-submission guards.
Dataset generation, fine-tuning, comparative evaluation, formal acceptance, and Phase 16–18 scope
remain unimplemented. Mounted Google Drive remains subject to its weaker locking
and atomic-write semantics. Test source exists, but no execution result or live model
feasibility claim is established by this update.

### Agent Skills

Implemented skill support includes repository-local `SKILL.md` files, immutable
metadata and definitions, deterministic discovery/loading, dispatcher registry
construction, propagation through reasoning requests, provider prompt inclusion,
and source-grounded Documentation Workflow selection of
`strict-documentation-editor`. Research Workflow selection, external discovery
or installation, trust and approval, signing, version migration, remote
distribution, and runtime user management are not implemented. Skills guide
models; Python retains deterministic policy enforcement.

## Evidence and Dependencies

The historical repository validation record reports **1410 passed, 11 skipped**
for a deterministic pytest suite at `eedad41`. That result is not attributed to
the current source baseline. Browser acceptance, strict MkDocs, compilation,
and live-provider execution are separate gates and are not established by that
count.

Browser tests import Playwright and use pytest browser fixtures, but the browser dependencies are absent from `pyproject.toml`.

The December planning update does not re-audit the pinned source baseline or
carry historical test results forward to a new commit.

## Gaps and Priorities

Verified gaps and current operational boundaries are:

- the Dashboard current-phase display is hard-coded rather than sourced from
  the roadmap or implementation status;
- Documentation Consistency is absent from the default Documentation Workflow;
- browser dependencies are undeclared;
- no checked-in CI workflow exists;
- companion PDF/ODS status artifacts were not verified;
- workflow, review, research-session, audit, telemetry, and activity state are
  not durable;
- durable or distributed execution, authentication, role-based access,
  dynamic registration, external skill trust/installation, automatic Git or
  publication operations, semantic retrieval, and CI/CD are not implemented;
- `/activity` and `/settings` are placeholders; and
- `/documentation` redirects to local MkDocs but does not start or host it.

Immediate priorities are to decide and align the default validator set; make
the Dashboard phase authoritative; define the Playwright environment; and add CI only after its environment and gates are defined.

Chatbot Agent development remains subject to the roadmap dependencies and
verification gates. Shared semantic retrieval, persistence, execution and
Dashboard integration require compatibility review; existing gaps are not
resolved by adding planned phases.

## Update Rules

When updating this status:

- identify the exact evidence commit or repository state;
- separate implementation, test inventory, and executed verification;
- preserve the complete phase register, including historical Phases 1–14, and
  keep names aligned with the roadmap;
- never carry test counts forward to a changed commit;
- record unavailable tools, skipped checks, and live-provider checks explicitly;
- update PDF/ODS companions separately if they remain in use; and
- retain limitations until source and verification evidence resolve them.
