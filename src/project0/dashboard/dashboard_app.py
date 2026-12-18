# ============================================================
# Project0 - Dashboard Framework
#
# File: dashboard_app.py
#
# Purpose:
#     Create and configure the Project0 browser-based dashboard
#     application without implementing agent-specific behavior.
#
# ============================================================

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from project0.agents.documentation.documentation_agent_routes import (
    create_documentation_agent_router,
)
from project0.agents.documentation.documentation_agent_ui_service import (
    DocumentationAgentUIService,
)
from project0.agents.research.research_agent_routes import (
    create_research_agent_router,
)
from project0.agents.research.research_agent_ui_service import (
    ResearchAgentUIService,
)
from project0.agents.chatbot.chatbot_agent_routes import (
    create_chatbot_agent_router,
)
from project0.agents.chatbot.chatbot_agent_ui_service import (
    ChatbotAgentUIService,
)
from project0.agents.chatbot.chatbot_dashboard_factory import (
    create_chatbot_agent_ui_service,
)
from project0.common.logging_config import configure_logging
from project0.config.settings import SETTINGS
from project0.dashboard.dashboard_routes import create_dashboard_router
from project0.models.reasoning_models import (
    ProviderRequest,
    ProviderResponse,
)
from project0.platform.platform_dispatcher import create_platform_dispatcher
from project0.reasoning.providers.ollama_provider import (
    OllamaReasoningProvider,
)
from project0.reasoning.providers.stub_provider import (
    StubReasoningProvider,
)


ApplicationFactory = Callable[[], FastAPI]


def create_dashboard_app(
    project_root: Path | None = None,
    documentation_agent_ui_service: DocumentationAgentUIService | None = None,
    research_agent_ui_service: ResearchAgentUIService | None = None,
    chatbot_agent_ui_service: ChatbotAgentUIService | None = None,
) -> FastAPI:
    """Create and configure the Project0 Dashboard application."""

    resolved_project_root = (
        project_root.resolve()
        if project_root is not None
        else Path.cwd().resolve()
    )

    dashboard_root = Path(__file__).resolve().parent
    static_directory = dashboard_root / "css"

    application = FastAPI(
        title="Project0 Dashboard",
        description=(
            "Browser-based interface for Project0 platform services "
            "and registered AI agents."
        ),
        version="0.1.0",
        docs_url="/api/docs",
        redoc_url=None,
    )

    application.state.project_root = resolved_project_root
    application.state.dashboard_root = dashboard_root

    if documentation_agent_ui_service is not None:
        documentation_agent_root = (
            dashboard_root.parent / "agents" / "documentation"
        )
        documentation_agent_templates = Jinja2Templates(
            directory=[
                str(dashboard_root / "templates"),
                str(documentation_agent_root / "templates"),
            ]
        )

        application.state.documentation_agent_root = documentation_agent_root
        application.state.documentation_agent_ui_service = (
            documentation_agent_ui_service
        )

        application.include_router(
            create_documentation_agent_router(
                ui_service=documentation_agent_ui_service,
                templates=documentation_agent_templates,
            )
        )

        documentation_agent_static_directory = (
            documentation_agent_root / "css"
        )
        if documentation_agent_static_directory.is_dir():
            application.mount(
                "/agents/documentation/css",
                StaticFiles(
                    directory=documentation_agent_static_directory
                ),
                name="documentation-agent-static",
            )

    if research_agent_ui_service is not None:
        research_agent_root = (
            dashboard_root.parent / "agents" / "research"
        )
        research_agent_templates = Jinja2Templates(
            directory=[
                str(dashboard_root / "templates"),
                str(research_agent_root / "templates"),
            ]
        )

        application.state.research_agent_root = research_agent_root
        application.state.research_agent_ui_service = (
            research_agent_ui_service
        )

        application.include_router(
            create_research_agent_router(
                ui_service=research_agent_ui_service,
                templates=research_agent_templates,
            )
        )

        research_agent_static_directory = (
            research_agent_root / "css"
        )

        if research_agent_static_directory.is_dir():
            application.mount(
                "/agents/research/css",
                StaticFiles(
                    directory=research_agent_static_directory
                ),
                name="research-agent-static",
            )

    if chatbot_agent_ui_service is not None:
        chatbot_agent_root = dashboard_root.parent / "agents" / "chatbot"
        chatbot_templates = Jinja2Templates(
            directory=[
                str(dashboard_root / "templates"),
                str(chatbot_agent_root / "templates"),
            ]
        )
        application.state.chatbot_agent_ui_service = chatbot_agent_ui_service
        application.include_router(
            create_chatbot_agent_router(
                chatbot_agent_ui_service,
                chatbot_templates,
            )
        )
        chatbot_css = chatbot_agent_root / "css"
        if chatbot_css.is_dir():
            application.mount(
                "/agents/chatbot/css",
                StaticFiles(directory=chatbot_css),
                name="chatbot-agent-static",
            )

    application.include_router(
        create_dashboard_router(
            project_root=resolved_project_root,
            dashboard_root=dashboard_root,
        )
    )

    if static_directory.is_dir():
        application.mount(
            "/css",
            StaticFiles(directory=static_directory),
            name="static",
        )

    return application


def _create_reasoning_provider():
    """Create the configured Project0 reasoning provider.

    Used for production Ollama execution and retained as the shared
    provider path when no agent-specific provider overrides are required.
    """

    if SETTINGS.reasoning_provider == "ollama":
        return OllamaReasoningProvider(
            base_url=SETTINGS.ollama_base_url,
            timeout_seconds=SETTINGS.ollama_timeout_seconds,
        )

    if SETTINGS.reasoning_provider == "stub":
        return StubReasoningProvider(
            response=ProviderResponse(
                provider_name="stub",
                model_name="stub-model",
                content=(
                    '{"evaluations": ['
                    '{"paper_id": "stub-paper-001", '
                    '"relevance_score": 95, '
                    '"mechanism_match": "direct", '
                    '"source_mechanism": '
                    '"Semantic visual representation alignment", '
                    '"target_problem_dimension": '
                    '"VideoQA representation semantic alignment", '
                    '"required_adaptation": '
                    '"Apply the objective to the target video encoder", '
                    '"evidence_support": '
                    '["The abstract describes semantic representation '
                    'learning"], '
                    '"research_connections": '
                    '["vision-language alignment"], '
                    '"summary": "Stub research evaluation.", '
                    '"limitations": '
                    '"Stub evaluation for deterministic testing."'
                    '}]}'
                ),
                structured_output={
                    "evaluations": [
                        {
                            "source_id": "stub-paper-001",
                            "relevance_score": 95,
                            "mechanism_match": "direct",
                            "source_mechanism": (
                                "Semantic visual representation alignment"
                            ),
                            "target_problem_dimension": (
                                "VideoQA representation semantic alignment"
                            ),
                            "required_adaptation": (
                                "Apply the objective to the target video "
                                "encoder"
                            ),
                            "evidence_support": [
                                "The abstract describes semantic "
                                "representation learning",
                            ],
                            "relevance_summary": (
                                "Stub research evaluation."
                            ),
                            "strengths": [
                                "Vision-language alignment relevance",
                            ],
                            "limitations": [
                                "Stub evaluation for deterministic testing",
                            ],
                            "research_connections": [
                                "vision-language alignment",
                            ],
                            "warnings": [],
                        },
                    ],
                },
                duration_seconds=0.0,
                metadata={
                    "stub": True,
                    "purpose": "research-agent-development",
                },
            )
        )

    raise ValueError(
        "Unsupported Project0 reasoning provider: "
        f"{SETTINGS.reasoning_provider}"
    )




class _DocumentationStubReasoningProvider:
    """Provide a deterministic proposal for the requested document."""

    def __init__(self) -> None:
        self.requests: list[ProviderRequest] = []

    def generate(
        self,
        request: ProviderRequest,
    ) -> ProviderResponse:
        """Return a proposal scoped to a schema-permitted target path."""

        self.requests.append(request)

        document_path_schema = (
            request.response_schema
            .get("properties", {})
            .get("proposed_changes", {})
            .get("items", {})
            .get("properties", {})
            .get("document_path", {})
        )
        permitted_paths = document_path_schema.get("enum", [])
        if not permitted_paths:
            raise ValueError(
                "Documentation stub requires a requested target path."
            )

        document_path = str(permitted_paths[0])

        return ProviderResponse(
            provider_name="stub",
            model_name="stub-model",
            content=(
                '{"summary": "Generated documentation proposal."}'
            ),
            structured_output={
                "summary": (
                    "Generated documentation proposal."
                ),
                "assumptions": [],
                "warnings": [],
                "impacts": [
                    {
                        "document_path": document_path,
                        "summary": "Documentation update",
                        "rationale": (
                            "Expand the workflow sequence to include "
                            "approval before applying "
                            "documentation changes."
                        ),
                        "confidence": 0.95,
                    }
                ],
                "proposed_changes": [
                    {
                        "document_path": document_path,
                        "operation": "update",
                        "rationale": (
                            "Expand the workflow sequence to include "
                            "approval before applying "
                            "documentation changes."
                        ),
                        "proposed_content": (
                            "# Updated Documentation\n\n"
                            "Workflow changes require approval "
                            "before applying documentation changes.\n"
                        ),
                        "anchor_text": "Implemented:",
                        "edit_type": "insert",
                        "confidence": 0.95,
                    }
                ],
            },
            duration_seconds=0.0,
            metadata={
                "stub": True,
                "purpose": "documentation-agent-development",
            },
        )


def _create_documentation_reasoning_provider():
    """Create deterministic Documentation Agent reasoning behavior."""

    return _DocumentationStubReasoningProvider()


class _ResearchStubReasoningProvider:
    """Provide deterministic output for Research Agent reasoning stages."""

    def __init__(self) -> None:
        self.requests: list[ProviderRequest] = []

    def generate(
        self,
        request: ProviderRequest,
    ) -> ProviderResponse:
        """Return deterministic output matching the requested schema."""

        self.requests.append(request)

        properties = request.response_schema.get(
            "properties",
            {}
        )

        if "evaluations" in properties:
            source_id = json.loads(
                request.user_prompt
            )["papers"][0]["source_id"]

            structured_output = {
                "evaluations": [
                    {
                        "source_id": source_id,
                        "relevance_score": 95,
                        "mechanism_match": "direct",
                        "source_mechanism": (
                            "Semantic visual representation alignment"
                        ),
                        "target_problem_dimension": (
                            "VideoQA representation semantic alignment"
                        ),
                        "required_adaptation": (
                            "Apply the objective to the target video encoder"
                        ),
                        "evidence_support": [
                            "The abstract describes semantic representation "
                            "learning",
                        ],
                        "relevance_summary": (
                            "Stub research evaluation."
                        ),
                        "strengths": [
                            "Vision-language alignment relevance",
                        ],
                        "limitations": [
                            "Stub evaluation for deterministic testing",
                        ],
                        "research_connections": [
                            "vision-language alignment",
                        ],
                        "warnings": [],
                    },
                ],
            }
        elif "problem" in properties and "approach" in properties:
            structured_output = {
                "problem": {
                    "content": (
                        "The paper studies self-supervised video "
                        "representations for VideoQA."
                    ),
                    "evidence_ids": [],
                    "section": None,
                },
                "approach": {
                    "content": (
                        "The paper evaluates semantic video "
                        "representation learning."
                    ),
                    "evidence_ids": [],
                    "section": None,
                },
                "representations": [
                    {
                        "content": (
                            "Self-supervised video representations."
                        ),
                        "evidence_ids": [],
                        "section": None,
                    }
                ],
                "modalities": [
                    {
                        "content": "Video and language.",
                        "evidence_ids": [],
                        "section": None,
                    }
                ],
                "learning_objectives": [],
                "datasets_tasks": [],
                "findings": [
                    {
                        "content": (
                            "Semantic alignment is relevant to VideoQA."
                        ),
                        "evidence_ids": [],
                        "section": None,
                    }
                ],
                "limitations": [
                    {
                        "content": (
                            "Direct VideoQA evaluation is limited."
                        ),
                        "evidence_ids": [],
                        "section": None,
                    }
                ],
                "research_relevance": {
                    "content": (
                        "The paper informs vision-language alignment "
                        "for VideoQA."
                    ),
                    "evidence_ids": [],
                    "section": None,
                },
                "warnings": [],
            }
        elif "synthesis" in properties:
            structured_output = {
                "synthesis": {
                    "themes": [],
                    "comparisons": [],
                    "shared_limitations": [],
                    "unresolved_questions": [
                        {
                            "content": (
                                "The analyzed evidence does not establish "
                                "the best semantic alignment objective."
                            ),
                            "evidence_ids": [
                                "E5",
                            ],
                        }
                    ],
                },
                "candidate_directions": [
                    {
                        "direction": (
                            "Investigate improved semantic "
                            "video-language alignment."
                        ),
                        "rationale": (
                            "The retained paper supports further "
                            "investigation of semantic alignment."
                        ),
                        "context_evidence_ids": [],
                        "literature_evidence_ids": [
                            "E6",
                        ],
                        "speculative": False,
                    }
                ],
            }
        else:
            raise ValueError(
                "Unsupported Research Agent stub response schema."
            )

        return ProviderResponse(
            provider_name="stub",
            model_name="stub-model",
            content="",
            structured_output=structured_output,
            duration_seconds=0.0,
            metadata={
                "stub": True,
                "purpose": "research-agent-development",
            },
        )


def _create_research_reasoning_provider():
    """Create deterministic Research Agent reasoning behavior."""

    return _ResearchStubReasoningProvider()


def create_project0_dashboard_app() -> FastAPI:
    """Create the configured Project0 Dashboard application."""

    configure_logging()

    if SETTINGS.reasoning_provider == "stub":
        documentation_reasoning_provider = (
            _create_documentation_reasoning_provider()
        )
        research_reasoning_provider = (
            _create_research_reasoning_provider()
        )

        documentation_dispatcher = create_platform_dispatcher(
            documentation_reasoning_provider=(
                documentation_reasoning_provider
            ),
            research_reasoning_provider=(
                research_reasoning_provider
            ),
            reasoning_model_name=SETTINGS.documentation_ollama_model,
        )
        research_dispatcher = create_platform_dispatcher(
            documentation_reasoning_provider=(
                documentation_reasoning_provider
            ),
            research_reasoning_provider=(
                research_reasoning_provider
            ),
            reasoning_model_name=SETTINGS.research_ollama_model,
        )

    else:
        reasoning_provider = _create_reasoning_provider()

        documentation_dispatcher = create_platform_dispatcher(
            reasoning_provider=reasoning_provider,
            reasoning_model_name=SETTINGS.documentation_ollama_model,
        )
        research_dispatcher = create_platform_dispatcher(
            reasoning_provider=reasoning_provider,
            reasoning_model_name=SETTINGS.research_ollama_model,
        )
    documentation_agent_ui_service = DocumentationAgentUIService(
        workflow=documentation_dispatcher,
    )

    research_agent_ui_service = ResearchAgentUIService(
        workflow=research_dispatcher,
    )
    chatbot_agent_ui_service = create_chatbot_agent_ui_service()

    return create_dashboard_app(
        project_root=SETTINGS.project_root,
        documentation_agent_ui_service=(
            documentation_agent_ui_service
        ),
        research_agent_ui_service=(
            research_agent_ui_service
        ),
        chatbot_agent_ui_service=chatbot_agent_ui_service,
    )


app = create_dashboard_app()


def main() -> None:
    """Run the Project0 Dashboard locally on port 8001."""

    import uvicorn

    uvicorn.run(
        (
            "project0.dashboard.dashboard_app:"
            "create_project0_dashboard_app"
        ),
        host="127.0.0.1",
        port=8001,
        reload=True,
        factory=True,
    )


if __name__ == "__main__":
    main()
