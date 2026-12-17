# Project Directory Structure

**Version:** 0.12
**Owner:** Project0
**Last Updated:** 2026-12-17

---

## Purpose and Authority

This reference describes Project0's intentional repository architecture and
directory responsibilities. It omits generated caches and exhaustive file
inventory. Source, tests, configuration, and private repository contents are
implementation authority; generated MkDocs/GitHub Pages output is not.

## Reference Content

### High-level structure

The tree retains the previously documented implementation structure and adds
the drafted Chatbot Agent documentation directory. Its installation in the
local repository has not been verified. Proposed implementation paths are
listed separately below.

```text
project0/
├── docs/
│   ├── index.md
│   ├── documentation-agent/
│   ├── research-agent/
│   ├── chatbot-agent/
│   └── platform/
├── notebooks/
│   └── Project0_Colab_Launcher.ipynb
├── skills/
│   ├── evidence-grounded-research-analyst/
│   │   └── SKILL.md
│   └── strict-documentation-editor/
│       └── SKILL.md
├── src/project0/
│   ├── agents/
│   │   ├── documentation/
│   │   └── research/
│   ├── artifacts/
│   ├── common/
│   ├── config/
│   ├── dashboard/
│   ├── interfaces/
│   ├── knowledge/
│   ├── models/
│   ├── platform/
│   ├── reasoning/
│   ├── repository/
│   ├── validation/
│   └── workflow/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── acceptance/
│   └── test_data/
├── mkdocs.yml
├── pyproject.toml
├── README.md
├── TEST_COMMANDS.md
└── .gitignore
```

### Chatbot Agent documentation

The proposed documentation baseline consists of:

```text
docs/chatbot-agent/
├── Chatbot_Agent_Architecture.md
├── Chatbot_Agent_Charter.md
├── Chatbot_Agent_Design.md
├── Chatbot_Agent_Functional_Spec.md
├── Chatbot_Agent_Interface_Design.md
├── Chatbot_Agent_Testing_Guide.md
├── Chatbot_Agent_Test_Plan.md
├── Chatbot_Agent_Test_Results.md
└── index.md
```

See the [Chatbot Agent documentation](../chatbot-agent/index.md).

### Directory responsibilities

| Directory | Responsibility |
| --- | --- |
| `docs/` | Authoritative Markdown and MkDocs source |
| `docs/documentation-agent/` | Documentation Agent charter through test records |
| `docs/research-agent/` | Research Agent charter through test records |
| `docs/chatbot-agent/` | Drafted Chatbot Agent charter through test records |
| `docs/platform/` | Shared platform design, contracts, and UI status data; project governance, environment, status, roadmap, and testing references |
| `notebooks/` | Student-access launchers, including the Google Colab environment for the Project0 codebase |
| `skills/` | Repository-local skill packages loaded by Skill Registry |
| `src/project0/agents/` | Agent-specific providers, services, routes, views, templates, and CSS |
| `src/project0/artifacts/` | Shared artifact-location behavior |
| `src/project0/common/` | Shared operational utilities such as logging/startup validation |
| `src/project0/config/` | Environment-backed application settings |
| `src/project0/dashboard/` | Shared FastAPI application, routes, shell, status, templates, and CSS |
| `src/project0/interfaces/` | Shared service and workflow protocols |
| `src/project0/knowledge/` | Repository-document parsing, indexing, selection, and formatting |
| `src/project0/models/` | Shared typed request, result, state, and value records |
| `src/project0/platform/` | Platform composition and dispatch |
| `src/project0/reasoning/` | Provider-neutral prompting, parsing, and provider implementations |
| `src/project0/repository/` | Safe repository discovery, reads, updates, and Git differences |
| `src/project0/validation/` | Documentation validators and aggregation |
| `src/project0/workflow/` | Generic, Documentation, and Research orchestration |
| `tests/unit/` | Isolated component and contract tests |
| `tests/integration/` | Assembled production-component tests |
| `tests/acceptance/` | Browser/external-boundary scenarios |
| `tests/test_data/` | Controlled test fixtures and repository targets |

### Agent and platform boundaries

Research business logic belongs under `src/project0/agents/research/`, its
coordinator under `src/project0/workflow/research_workflow.py`, models under
`src/project0/models/research_models.py`, and protocols under
`src/project0/interfaces/research_interfaces.py`. Documentation follows the
same ownership pattern for its agent UI and dedicated workflow/models.

The Dashboard owns the shared shell/status and registers agent routes. Platform
Dispatcher assembles dedicated workflows. The reusable Markdown/Link/MkDocs
Validation Service serves documentation workflows; Research uses its own
analysis/evaluation validation.

### Planned Chatbot Agent implementation

Following the existing agent ownership pattern, the following paths are
proposed for implementation, subject to repository inspection:

| Proposed path | Responsibility |
| --- | --- |
| `src/project0/agents/chatbot/` | Agent-specific services, providers, routes, views, templates, and CSS |
| `src/project0/workflow/chatbot_workflow.py` | Chatbot workflow coordination |
| `src/project0/models/chatbot_models.py` | Chatbot-specific typed records |
| `src/project0/interfaces/chatbot_interfaces.py` | Chatbot-specific protocols |
| `tests/unit/`, `tests/integration/`, `tests/acceptance/` | Chatbot tests within existing test layers |
| `tests/test_data/` | Controlled Chatbot test fixtures |

These paths are planning references, not evidence of implemented files. Exact
module decomposition and generic shared-service changes will be determined
during implementation. The Dashboard retains shared shell and status ownership;
Chatbot-specific preparation, evaluation, and inference remain agent-owned.
See the [Implementation Roadmap](Implementation_Roadmap.md) for sequencing.

Generated source snapshots, datasets, embeddings, model adapters, evaluation
records, and persistent chatbot state belong in a configurable agent-owned
artifact location outside the tracked repository and authoritative source
locations. The runtime layout is governed by the
[Chatbot Agent Design](../chatbot-agent/Chatbot_Agent_Design.md), not by this
repository inventory.

## Constraints and Notes

- Directory documentation describes stable architecture, not every repository
  file; consult the tree for exact current inventory.
- Generated MkDocs `site/` output is not authoritative.
- Research output may exist as in-memory compatibility `ResearchArtifact`
  values or browser-generated `project0_research_results.md`; neither is
  automatically written to the repository.
- Unit, integration, and acceptance directories are implemented rather than
  planned placeholders, but their presence is not execution evidence.
- Individual agents own Work Area behavior; the Dashboard owns the shared shell
  and status presentation.
