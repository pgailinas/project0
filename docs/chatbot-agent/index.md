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

Increments 15.2 through 15.7b implement portable directory-based chatbot instances and revisions, authorized server-side filesystem selection, safe instance deletion, bounded single-source and discovery acquisition, document extraction and chunking, configurable embeddings, semantic/BM25/hybrid retrieval, retrieval-only inference, independent answer-support assessment, and integration with the shared Project0 Dashboard. The Dashboard supports background preparation, evaluation-only authorization, isolated revision conversations, source references, support classifications, diagnostics, representation examination, pending source revisions, and chronological conversation restoration. Stub and live Ollama modes retain `nomic-embed-text`, `qwen2.5:7b`, and `gemma3:4b` as the initial live models. Returned vectors remain unchanged, model operations remain sequential, and retrieval scores are ranking signals rather than correctness probabilities. Versioned manifests, relative references, checksums, and conflict guards preserve prepared artifacts and conversations across restarts and relocation. Formal acceptance activation, model preparation, and later-phase functionality remain unimplemented. Test execution and live Ubuntu, Colab, mounted-Google-Drive, and browser verification have not been recorded; the Test Results document remains authoritative for verification evidence.

Project-wide implementation and validation status are governed by the [Implementation Status](../platform/Implementation_Status.md) and [Project0 Validation Status](../platform/Project0_Validation_Status.md) documents.

The current Dashboard exposes four general-purpose source types: File, recursively discovered Directory, Web Page, and recursively discovered bounded Website. Authorization boundaries are derived from the selected path or URL rather than entered separately. `PROJECT0_CHATBOT_MAXIMUM_DISCOVERY_DEPTH` has been removed; recursion is bounded by authorization, duplicate detection, timeouts, redirects, and the maximum acquired-source safeguard. Inference runs in the existing background-run infrastructure and prevents overlapping submissions for the active conversation.

[Return to Project0](../index.md)
