# Chatbot Agent

The Project0 Chatbot Agent provides a proposed reusable capability for creating, evaluating, and operating domain-specific conversational chatbots from user-designated authoritative sources. It automates knowledge preparation and model development without requiring manually authored training datasets or a separate agent implementation for each knowledge domain.

The agent also provides an environment for investigating automated training-data generation, representation learning, model adaptation, comparative evaluation, and model interpretability.

## Capabilities

The planned agent supports:

- Acquisition and preparation of authoritative documents, websites, and repository content with traceable source provenance.
- Automated generation and validation of derived training and evaluation datasets.
- Preparation and comparative evaluation of retrieval-based, fine-tuned, and combined chatbot configurations.
- Persistent, independently managed chatbot instances and revisions.
- Conversational inference with explicit evidence-support assessment and applicable source references.
- Examination of generated datasets, representations, applicable model artifacts, and evaluation results.
- Local CPU and GPU execution, with authorized external computational resources when needed.
- Integration with the shared Project0 Dashboard while preserving the responsibilities of existing agents.

The preparation workflow produces evaluated chatbot configurations for user acceptance. The inference workflow operates an accepted configuration without repeating completed preparation. User-designated source material remains authoritative; generated examples and model outputs do not establish source facts.

## Initial use case

The initial knowledge domain is VideoQA, using the following published research projects as authoritative sources:

- [VideoQA Part 1 — Representation Comparison](https://pgailinas.github.io/videoqa-representation-comparison/)
- [VideoQA Part 2 — Representation Learning and Evaluation](https://pgailinas.github.io/videoqa-part2/)

VideoQA is the initial development and validation use case, not a dependency of the reusable Chatbot Agent. Validation also requires an unrelated knowledge domain to demonstrate generalization of the workflow.

## Documentation

| Document | Purpose |
| --- | --- |
| [Chatbot Agent Charter](Chatbot_Agent_Charter.md) | Mission, objectives, scope, authority, operating principles, and success criteria. |
| [Chatbot Agent Functional Specification](Chatbot_Agent_Functional_Spec.md) | Required capabilities, inputs, outputs, workflows, constraints, and acceptance criteria. |
| [Chatbot Agent Architecture](Chatbot_Agent_Architecture.md) | Logical components, responsibilities, interactions, dependencies, and boundaries. |
| [Chatbot Agent Design](Chatbot_Agent_Design.md) | Proposed component behavior, technology selections, artifact organization, and execution contracts. |
| [Chatbot Agent Interface Design](Chatbot_Agent_Interface_Design.md) | Dashboard, workflow, provider, data, and error interfaces. |
| [Chatbot Agent Testing Guide](Chatbot_Agent_Testing_Guide.md) | Proposed test execution, interpretation, and troubleshooting procedures. |
| [Chatbot Agent Test Plan](Chatbot_Agent_Test_Plan.md) | Planned verification scenarios, environments, and acceptance gates. |
| [Chatbot Agent Test Results](Chatbot_Agent_Test_Results.md) | Recorded execution evidence and validation decisions. |

## Implementation and validation status

Increments 15.2 through 15.6 introduce the Chatbot Agent package, foundational immutable instance and revision models, in-process identity and lifecycle management, structured errors, and bounded read-only acquisition of explicitly authorized local documents, website locations, and repository files. Acquired snapshots retain instance and revision ownership, timestamps, SHA-256 content hashes, origin metadata, repository revision metadata when available, duplicate relationships, and explicit complete, partial, or failed outcomes. Document processing extracts and normalizes UTF-8 Markdown, plain text, HTML, and text-extractable PDF content and produces deterministic overlapping character chunks with source, section, page, and text-offset provenance. Embedding generation supports deterministic tests and Ollama's `/api/embed` endpoint with configurable model, endpoint, timeout, and batch size; purpose-specific prefixes, disabled truncation, vector validation, complete provenance, and representation examination are explicit. Returned vector values are preserved without automatic normalization. Each representation records its returned L2 norm, measured unit-normalization status, declared provider normalization behavior, and the pre-normalization norm when the provider exposes it; unavailable pre-normalization magnitude remains explicit. The default embedding model is `nomic-embed-text`; dimensionality and vector magnitude remain provider-defined. Retrieval independently supports semantic-only cosine, dot-product, or Euclidean comparison; deterministic BM25 lexical ranking; and hybrid reciprocal rank fusion without combining incompatible raw scores. Cosine is the initial default, while stored vectors remain unchanged and the contracts do not prescribe a single future retrieval metric. Retrieval results retain chunk, document, source, representation, section, page, and text-offset traceability with component scores, ranks, candidate counts, magnitudes, and available timing. Retrieval-only inference constructs bounded evidence contexts, validates generated references, and independently assesses claim support before presenting an answer. Answer generation initially uses `qwen2.5:7b`; semantic support assessment initially uses the distinct `gemma3:4b` model. The two Ollama-compatible operations have independent models, provider settings, timeouts, context budgets, and generation parameters and execute sequentially for constrained local GPU memory. Assessment receives only the original question, generated answer data, and authoritative evidence—not generation reasoning or self-assessment. An unavailable assessor never causes generation-model substitution, and unassessed or unsupported answers are withheld while original outputs remain diagnostic artifacts. Retrieval scores express method-specific ranking signals only; they are not probabilities of correctness or evidence of factual support. Persistent storage, model preparation, ordinary accepted-revision activation, and Dashboard integration remain unimplemented. Test execution has not been recorded; the Test Results document remains authoritative for verification evidence.

Project-wide implementation and validation status are governed by the [Implementation Status](../platform/Implementation_Status.md) and [Project0 Validation Status](../platform/Project0_Validation_Status.md) documents.

[Return to Project0](../index.md)
