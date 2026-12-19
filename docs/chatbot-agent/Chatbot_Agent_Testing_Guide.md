# Chatbot Agent Testing Guide

**Version:** 0.1  
**Owner:** Project0  
**Last Updated:** 2026-12-17  
**Status:** Implemented through retrieval-only Dashboard integration; execution not recorded

## 1. Purpose and Scope

This guide defines the proposed procedures for executing, interpreting, and troubleshooting tests of the Project0 Chatbot Agent. It covers automated software verification, browser acceptance, live provider validation, model-quality evaluation, resource measurements, and artifact examination.

Required behavior is governed by the [Chatbot Agent Functional Specification](Chatbot_Agent_Functional_Spec.md), with component and interface boundaries defined by the [Chatbot Agent Architecture](Chatbot_Agent_Architecture.md), [Chatbot Agent Design](Chatbot_Agent_Design.md), and [Chatbot Agent Interface Design](Chatbot_Agent_Interface_Design.md). Project-wide testing conventions remain governed by the [Testing Guide](../platform/Testing_Guide.md). Verification scenarios and acceptance gates belong in the Chatbot Agent Test Plan; executed evidence belongs in the Chatbot Agent Test Results.

Deterministic unit, integration, and browser acceptance locations are implemented. No test execution, live-provider compatibility, or model-quality result is claimed.

## 2. Test Organization and Environment

### Test levels

| Test level | Purpose | Execution basis |
| --- | --- | --- |
| Unit | Verify deterministic validation, provenance, partitioning, lifecycle transitions, and component contracts. | Controlled fixtures and deterministic stub providers. |
| Integration | Verify preparation, persistence, acceptance, inference, and provider boundaries. | Temporary artifact stores, bounded fixtures, and controlled providers. |
| Browser acceptance | Verify Dashboard operations, progress, cancellation, evaluation review, activation, and conversation presentation. | Running Project0 Dashboard with controlled agent configuration. |
| Live provider | Verify actual reasoning, embedding, adaptation, and inference capabilities. | Configured models and compatible local or authorized external execution. |
| Model evaluation | Measure correctness, grounding, unsupported-answer behavior, and comparative resource requirements. | Common held-out evaluation data and recorded scoring criteria. |
| Platform regression | Verify existing Documentation and Research Agent behavior and shared interfaces. | Existing Project0 test suites. |

Stub results verify contracts, not factual accuracy, training effectiveness, or live provider compatibility. Model evaluation does not replace deterministic software verification.

### Execution environment

Use the Project0 development environment described in the [Development Environment](../platform/Development_Environment.md). Record the repository commit and working-tree state, Python and dependency versions, operating system, effective agent settings, provider and model identities, and artifact root. Record random seeds where applicable; seeds alone do not guarantee identical GPU results.

Use CPU execution for bounded deterministic tests where practical. Before live GPU execution, check available device memory, driver and CUDA compatibility, and framework device availability. The NVIDIA T1000 is an initial target, not a verified training configuration. Use CPU or explicitly authorized Colab execution when local resources are insufficient. Do not silently substitute devices or models during a comparison.

Keep test artifacts in an isolated, writable directory outside authoritative sources and the tracked repository. Do not use an accepted operational chatbot as a destructive test fixture. External provider calls, downloads, and transfer of source material require the applicable authorization. Keep credentials out of test reports and exported artifacts.

### Test data

Use small controlled Markdown, plain-text, and text-extractable PDF fixtures with known source references, supported questions, insufficient-evidence questions, conflicting statements, duplicates, and invalid inputs. Use controlled website and repository fixtures to exercise acquisition boundaries without requiring unrestricted network access.

Use the two VideoQA project sites as the initial domain evaluation sources:

- [VideoQA Part 1](https://pgailinas.github.io/videoqa-representation-comparison/)
- [VideoQA Part 2](https://pgailinas.github.io/videoqa-part2/)

Record the authorized source scope and actual snapshots or version references. Use at least one unrelated domain for generalization and isolation verification. Domain-specific fixtures and evaluation criteria must not become hard-coded agent behavior.

## 3. Test Commands and Procedures

### Environment and repository checks

From the local Project0 repository, record the baseline before running tests:

```bash
conda activate project0
git status --short
git rev-parse HEAD
python --version
python -m pip check
```

For a local NVIDIA execution environment, the following diagnostic commands may be used when the corresponding tools and proposed PyTorch dependency are installed:

```bash
nvidia-smi
python -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available())"
```

These checks establish environment information, not model feasibility. Deterministic verification uses `python -m pytest tests/unit/agents/chatbot -v`, `python -m pytest tests/integration/agents/chatbot -v`, and `python -m pytest tests/acceptance/agents/chatbot/test_chatbot_agent_ui_acceptance.py -v`. Do not report an empty collection as a passing suite.

### Automated verification

1. Configure deterministic providers and an isolated artifact root using the implemented configuration interface.
2. Run the agent unit suite and inspect failures before proceeding to integration tests.
3. Run preparation and inference integration tests using controlled source fixtures. Inspect accepted and rejected examples, source references, partition assignments, and configuration-specific evidence access.
4. Exercise persistence by closing and reopening the execution context, verifying artifact integrity, and reloading an accepted configuration without repeating preparation.
5. Exercise failure, cancellation, invalid artifact, unauthorized acquisition, and revision replacement cases. Verify that previously accepted revisions remain usable.
6. Run existing platform and agent regression suites. Record commands, counts, failures, skips, and execution environment.

Use the implemented test runner and selectors; exact commands shall be added after repository inspection. Do not invoke live providers implicitly from deterministic suites.

### Browser acceptance

For deterministic operation, run `export PROJECT0_CHATBOT_PROVIDER=stub` and then `python -m project0.dashboard.dashboard_app`. For live operation, configure and launch with:

```bash
export PROJECT0_CHATBOT_PROVIDER=ollama
export PROJECT0_CHATBOT_OLLAMA_BASE_URL=http://127.0.0.1:11434
export PROJECT0_CHATBOT_GENERATION_OLLAMA_BASE_URL=http://127.0.0.1:11434
export PROJECT0_CHATBOT_ASSESSMENT_OLLAMA_BASE_URL=http://127.0.0.1:11434
export PROJECT0_CHATBOT_EMBEDDING_MODEL=nomic-embed-text
export PROJECT0_CHATBOT_GENERATION_MODEL=qwen2.5:7b
export PROJECT0_CHATBOT_ASSESSMENT_MODEL=gemma3:4b
export PROJECT0_CHATBOT_OLLAMA_TIMEOUT_SECONDS=120
export PROJECT0_CHATBOT_GENERATION_TIMEOUT_SECONDS=120
export PROJECT0_CHATBOT_ASSESSMENT_TIMEOUT_SECONDS=120
export PROJECT0_CHATBOT_EMBEDDING_BATCH_SIZE=32
export PROJECT0_CHATBOT_SOURCE_TIMEOUT_SECONDS=30
export PROJECT0_CHATBOT_MAXIMUM_REDIRECTS=5
export PROJECT0_CHATBOT_MAXIMUM_SOURCES=20
export PROJECT0_CHATBOT_MAXIMUM_DISCOVERED_SOURCES=100
export PROJECT0_CHATBOT_MAXIMUM_DISCOVERY_DEPTH=2
export PROJECT0_CHATBOT_FILESYSTEM_ROOTS=/home/ubuntu/Documents:/mnt/google-drive
python -m project0.dashboard.dashboard_app
```

Open `http://127.0.0.1:8001/agents/chatbot`. Confirm that Create, Open, and Delete are initially unselected. Create an instance by selecting an authorized parent directory; Project0 creates a child directory using the validated instance name. Alternatively, open a compatible instance directory. Configure one or more bounded sources, save the source configuration without acquisition, and explicitly prepare knowledge. Verify progress, revision identity, artifact counts, failures, and representation examination. Authorize evaluation testing without treating it as formal acceptance. Ask supported and out-of-scope questions, then use New Request and reopen the instance to confirm that preparation and chronological conversation state reload without embedding regeneration. Modify Sources and confirm that a new pending revision preserves the previous prepared revision. In live mode, confirm sequential `qwen2.5:7b` generation followed by `gemma3:4b` assessment.

Set `PROJECT0_CHATBOT_FILESYSTEM_ROOTS` to an OS-path-separator-delimited allowlist of server-accessible roots. When unset, Project0 uses the restricted temporary root `${TMPDIR:-/tmp}/project0-chatbot-instances`; this supports deterministic testing but is not durable instance storage. Filesystem selection never assumes that browser-local paths are server paths and does not expose locations outside the active allowlist. Instance manifests use relative internal references and integrity digests, so a closed instance directory can be moved between compatible Ubuntu and mounted Google Drive filesystems. On Colab, mount Drive first, add its mount directory to the allowlist, and do not rely on `/content` for durable artifacts. Atomic replacement and exclusive lock files are used where supported, but mounted Drive does not provide the same filesystem guarantees as local Ubuntu storage. Models are never copied into instances or silently substituted. Automated tests use temporary local directories and do not validate live Google Drive behavior.

Inspect the evaluation and artifact views, attempt activation of an ineligible configuration, and accept an eligible configuration explicitly. Ask supported, insufficient-evidence, conflicting-evidence, and out-of-domain questions. Verify references and support status against the source material. Start a new conversation and switch instances to check isolation. Prepare a replacement revision and verify that an unsuccessful replacement does not change the active revision.

Record the browser environment, instance and revision identifiers, observed states, and any discrepancies between visible results and backend artifacts.

### Live preparation and comparative evaluation

1. Confirm source authorization, provider capabilities, device compatibility, and resource limits. Record effective model and preparation settings.
2. Prepare the source inventory and generated datasets. Inspect accepted and rejected examples and verify provenance. Check partition isolation and detectable cross-partition duplication before adaptation.
3. Establish and record scoring criteria and domain-specific acceptance thresholds before evaluation. Preserve the held-out question set and reference answers; do not use them for adaptation or checkpoint selection.
4. Prepare retrieval-based, fine-tuned, and combined configurations using the same base model where practical. Record any material differences. Verify that fine-tuned-only answer generation receives no retrieved source passages; record any separate source-support assessment distinctly.
5. Evaluate each configuration on the common held-out set. Retain per-question outputs, evidence references, scoring outcomes, and failure reasons. Record source overlap and distinguish question-level holdout from unseen-source evaluation.
6. Inspect a bounded sample of generated reference answers and automated judgments against original evidence. Record review coverage and disagreements; automated judgments are not independent proof of correctness.
7. Record preparation and inference timing, device and resource measurements where available, metric definitions, denominators, and threshold outcomes. Do not activate a configuration that fails required criteria.
8. Repeat the applicable workflow with an unrelated source domain and verify instance isolation.

For authorized Colab execution, export only the approved input package, record its manifest and dependency identities, record the remote environment and actual device, and import returned artifacts through the designed integrity and compatibility checks. Preserve local acceptance authority. Automatic remote orchestration is not assumed.

### Artifact examination and repository safety

Inspect manifests, source snapshots or version references, datasets, partition records, embeddings, applicable model adapters or weights, training history, and evaluation outputs. Verify identifiers, dimensions, dependency references, and digests where applicable. Use safe serialization and authorized inspection paths; do not load untrusted executable model artifacts. Record unsupported inspection capabilities rather than implying complete weight interpretability.

After testing, compare repository status against the recorded baseline. Use `git diff -- <affected-paths>` with actual repository-relative paths when reviewing intended changes. Confirm authoritative source fixtures and unrelated repository files remain unchanged. Preserve evidence before removing temporary test artifacts.

## 4. Result Interpretation

Report software test outcomes separately from live provider and model evaluation outcomes. Distinguish passed, failed, skipped, and not executed tests. A successful preparation run is not equivalent to a configuration satisfying evaluation criteria or receiving user acceptance.

| Evidence | Interpretation |
| --- | --- |
| Deterministic test pass | Verified behavior under the recorded fixture and provider conditions. |
| Live provider success | Observed compatibility for the recorded model, configuration, and environment. |
| Model evaluation result | Measured performance on the recorded question set and scoring method. |
| Missing measurement or skipped test | Unverified capability; not a pass. |
| Failed evaluation threshold | Configuration is ineligible for activation under the recorded criteria. |

Report source coverage, accepted and rejected example counts, answer correctness, source-reference accuracy where applicable, unsupported-answer behavior, and resource measurements using explicit denominators and measurement methods. Disclose incomplete acquisition, invalid references, evaluation limitations, and differences in evidence access. Do not rank configurations using incompatible metrics without qualification.

Record run identities, dates, exact commands, commit or repository state, effective settings, model identities, dataset and artifact references, test counts, failures, skips, warnings, and acceptance decisions in the Test Results. Completion and release decisions shall follow the Test Plan gates and user authority. No universal numerical accuracy threshold is established by this guide.

## 5. Troubleshooting

| Symptom | Checks and corrective action |
| --- | --- |
| Source acquisition or extraction fails | Check authorized boundaries, file format, encoding, access, and extraction diagnostics. Do not treat image-only PDFs as successfully extracted or expand scope implicitly. |
| Generated examples are rejected | Inspect schema, source references, answer support, duplication, and conflicts. Correct the generation configuration and rerun the applicable preparation stage explicitly. |
| Partition leakage is detected | Stop adaptation, inspect duplicate grouping and partition assignments, and regenerate valid partitions before proceeding. Do not tune on held-out answers. |
| Provider unavailable or invalid response | Check provider configuration, model availability, capability checks, and bounded error handling. Do not replace live evaluation with stub output. |
| GPU out of memory or incompatible runtime | Check actual device memory, framework compatibility, and workload settings. Reduce the workload or select an authorized alternative in a recorded new run. |
| Artifact reload fails | Check manifest, required files, digests, dependency identities, and model compatibility. Do not bypass integrity checks or activate incomplete artifacts. |
| Unsupported or incorrect answers | Inspect source coverage, retrieved evidence where applicable, model inputs, reference answers, and support assessment. Keep evaluation evidence separate from subsequent training inputs. |
| Progress or cancellation appears incorrect | Compare run identity, workflow state, and browser presentation. Confirm cancellation outcome before reporting completion or readiness. |
| Cross-instance evidence or context appears | Stop affected testing, preserve diagnostic evidence, and investigate identity resolution, artifact paths, and conversation isolation. |
| Existing agent regression fails | Compare the baseline and shared-interface changes; resolve the regression before platform acceptance. |

Preserve failed-run evidence and report the actual failure boundary. Retry only within authorized settings and documented behavior. Do not assume automatic recovery, checkpoint-level resumption, or rollback. Escalate unresolved defects to implementation review and record them in Test Results when execution has occurred.
