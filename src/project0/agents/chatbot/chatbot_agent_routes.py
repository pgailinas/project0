"""Dashboard routes for Chatbot Agent preparation and conversation."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from project0.agents.chatbot.chatbot_agent_ui_service import ChatbotAgentUIService
from project0.dashboard.dashboard_routes import build_dashboard_shell_context
from project0.models.chatbot_models import (
    ChatbotSourceDefinition,
    ChatbotSourceType,
    InferenceModelConfiguration,
    RetrievalMethod,
    SemanticComparisonMetric,
)
from project0.platform.background_runs import BackgroundRunManager, BackgroundRunState


PREFIX = "/agents/chatbot"


def create_chatbot_agent_router(
    ui_service: ChatbotAgentUIService,
    templates: Jinja2Templates | None = None,
    run_manager: BackgroundRunManager | None = None,
) -> APIRouter:
    router = APIRouter(prefix=PREFIX, tags=["chatbot-agent"])
    engine = templates or Jinja2Templates(
        directory=str(Path(__file__).resolve().parent / "templates")
    )
    runs = run_manager or BackgroundRunManager(max_workers=1)

    def parse_sources(
        source_type: list[str], source_location: list[str]
    ) -> tuple[ChatbotSourceDefinition, ...]:
        if len(source_type) != len(source_location):
            raise HTTPException(400, "Source definition fields are incomplete.")
        try:
            return tuple(
                ui_service.define_source(ChatbotSourceType(kind), location)
                for kind, location in zip(source_type, source_location)
                if kind.strip() and location.strip()
            )
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    def render(
        request: Request, run_id: str | None = None, operation: str | None = None
    ) -> HTMLResponse:
        context = build_dashboard_shell_context(request, "agent:chatbot")
        context.update(ui_service.page())
        context.update(
            {
                "active_navigation": "chatbot-agent",
                "active_agent_name": "Chatbot Agent",
                "system_state": "Running" if run_id else "Ready",
                "system_operation": operation if run_id else None,
                "llm_status": ui_service.provider_mode,
                "model_roles": (
                    {"identifier": "embedding", "name": "Embedding", "model": ui_service.embedding_model},
                    {"identifier": "generation", "name": "Generation", "model": ui_service.generation_model},
                    {"identifier": "assessment", "name": "Assessment", "model": ui_service.assessment_model},
                ),
                "run_id": run_id,
                "run_operation": operation,
                "notice": request.query_params.get("notice"),
            }
        )
        return engine.TemplateResponse(
            request=request, name="chatbot_agent_home.html", context=context
        )

    @router.get("", response_class=HTMLResponse)
    async def home(request: Request) -> HTMLResponse:
        return render(request)

    @router.post("/new-request")
    async def new_request() -> RedirectResponse:
        try:
            ui_service.new_request()
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
        return RedirectResponse(f"{PREFIX}?notice=Instance+closed", 303)

    @router.post("/instances")
    async def create_instance(
        name: str = Form(""), parent_directory: str = Form(...)
    ) -> RedirectResponse:
        try:
            instance_id, revision_id = ui_service.create_instance(name, parent_directory)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        return RedirectResponse(
            f"{PREFIX}?instance_id={instance_id}&revision_id={revision_id}&notice=Instance+created", 303
        )

    @router.post("/open")
    async def open_instance(instance_directory: str = Form(...)) -> RedirectResponse:
        try:
            ui_service.open_instance(instance_directory)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        return RedirectResponse(f"{PREFIX}?notice=Instance+opened", 303)

    @router.post("/close")
    async def close_instance(instance_id: str = Form(...)) -> RedirectResponse:
        try:
            ui_service.close_instance(instance_id)
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
        return RedirectResponse(f"{PREFIX}?notice=Instance+closed", 303)

    @router.post("/delete")
    async def delete_instance(
        instance_directory: str = Form(...), confirmation_name: str = Form(...)
    ) -> RedirectResponse:
        try:
            ui_service.delete_instance(instance_directory, confirmation_name)
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
        return RedirectResponse(f"{PREFIX}?notice=Instance+deleted", 303)

    @router.get("/filesystem")
    async def browse_filesystem(
        path: str | None = None, include_files: bool = False
    ) -> dict[str, object]:
        try:
            parent, entries = ui_service.filesystem.browse(
                path, include_files=include_files
            )
        except (OSError, ValueError) as error:
            raise HTTPException(400, str(error)) from error
        return {
            "path": path or (ui_service.filesystem.roots[0] if ui_service.filesystem.roots else None),
            "parent": parent,
            "entries": tuple(
                {"name": item.name, "path": item.path, "is_directory": item.is_directory}
                for item in entries
            ),
        }

    @router.post("/revisions")
    async def create_revision(instance_id: str = Form(...)) -> RedirectResponse:
        revision_id = ui_service.create_revision(instance_id)
        return RedirectResponse(
            f"{PREFIX}?instance_id={instance_id}&revision_id={revision_id}", 303
        )

    @router.post("/modify-sources")
    async def modify_sources(
        instance_id: str = Form(...), revision_id: str = Form(...)
    ) -> RedirectResponse:
        replacement = ui_service.modify_sources(instance_id, revision_id)
        return RedirectResponse(
            f"{PREFIX}?instance_id={instance_id}&revision_id={replacement}", 303
        )

    @router.post("/sources")
    async def save_sources(
        instance_id: str = Form(...),
        revision_id: str = Form(...),
        source_type: list[str] = Form(...),
        source_location: list[str] = Form(...),
        source_boundary: list[str] | None = Form(None),
    ) -> RedirectResponse:
        sources = parse_sources(source_type, source_location)
        try:
            ui_service.save_sources(instance_id, revision_id, sources)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        return RedirectResponse(PREFIX, 303)

    @router.post("/acquisition-settings")
    async def save_acquisition_settings(
        instance_id: str = Form(...), revision_id: str = Form(...),
        maximum_acquired_sources: int = Form(...),
        timeout_seconds: float = Form(...), maximum_redirects: int = Form(...),
    ) -> RedirectResponse:
        try:
            ui_service.save_acquisition_settings(
                instance_id, revision_id, maximum_acquired_sources,
                timeout_seconds, maximum_redirects,
            )
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        return RedirectResponse(PREFIX, 303)

    @router.post("/acquisition-settings/defaults")
    async def restore_acquisition_settings(
        instance_id: str = Form(...), revision_id: str = Form(...)
    ) -> RedirectResponse:
        defaults = ui_service.default_acquisition_settings
        ui_service.save_acquisition_settings(
            instance_id, revision_id,
            int(defaults["maximum_acquired_sources"]),
            float(defaults["timeout_seconds"]),
            int(defaults["maximum_redirects"]),
        )
        return RedirectResponse(PREFIX, 303)

    @router.post("/select")
    async def select(
        instance_id: str = Form(...), revision_id: str = Form(...)
    ) -> RedirectResponse:
        ui_service.select(instance_id, revision_id)
        return RedirectResponse(PREFIX, 303)

    @router.post("/select-instance")
    async def select_instance(instance_id: str = Form(...)) -> RedirectResponse:
        revisions = ui_service.instances.list_revisions(instance_id)
        if not revisions:
            raise HTTPException(400, "Chatbot instance has no revisions.")
        ui_service.select(instance_id, revisions[-1].revision_id)
        return RedirectResponse(PREFIX, 303)

    @router.post("/prepare")
    async def prepare(
        instance_id: str = Form(...),
        revision_id: str = Form(...),
        source_type: list[str] = Form(...),
        source_location: list[str] = Form(...),
        source_boundary: list[str] | None = Form(None),
    ) -> RedirectResponse:
        sources = parse_sources(source_type, source_location)
        try:
            ui_service.save_sources(instance_id, revision_id, sources)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        ui_service.mark_preparation_queued(revision_id)
        run = runs.submit(
            "chatbot",
            lambda: ui_service.prepare(
                instance_id, revision_id, sources
            ),
        )
        return RedirectResponse(f"{PREFIX}/runs/{run.run_id}", 303)

    @router.get("/runs/{run_id}", response_class=HTMLResponse)
    async def preparation_run(request: Request, run_id: str) -> HTMLResponse:
        run = runs.get(run_id)
        if run is None or run.agent_identifier != "chatbot":
            raise HTTPException(404, "Chatbot run not found.")
        return render(
            request,
            (
                None
                if run.state
                in {BackgroundRunState.COMPLETED, BackgroundRunState.FAILED}
                else run_id
            ),
            "Preparation",
        )

    @router.get("/progress")
    async def progress(run_id: str, revision_id: str) -> dict[str, object]:
        run = runs.get(run_id)
        if run is None or run.agent_identifier != "chatbot":
            raise HTTPException(404, "Chatbot run not found.")
        value = ui_service.progress_for(revision_id)
        value.update(
            {
                "run_state": run.state.value,
                "result_url": f"{PREFIX}/runs/{run_id}",
            }
        )
        if run.state is BackgroundRunState.FAILED:
            value.update({"state": "failed", "error": run.error_message})
        return value

    @router.post("/authorize-evaluation")
    async def authorize(
        instance_id: str = Form(...), revision_id: str = Form(...)
    ) -> RedirectResponse:
        ui_service.authorize_evaluation(instance_id, revision_id)
        return RedirectResponse(PREFIX, 303)

    @router.post("/new-conversation")
    async def new_conversation(
        instance_id: str = Form(...), revision_id: str = Form(...)
    ) -> RedirectResponse:
        try:
            ui_service.new_conversation(instance_id, revision_id)
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
        return RedirectResponse(PREFIX, 303)

    @router.post("/ask")
    async def ask(
        instance_id: str = Form(...),
        revision_id: str = Form(...),
        question: str = Form(...),
        retrieval_method: str = Form("hybrid"),
        semantic_metric: str = Form("cosine"),
        top_k: int = Form(5),
        candidate_pool_size: int = Form(20),
        generation_model: str = Form("qwen2.5:7b"),
        assessment_model: str = Form("gemma3:4b"),
        generation_context: int = Form(8192),
        assessment_context: int = Form(8192),
        generation_timeout: float = Form(120),
        assessment_timeout: float = Form(120),
        generation_temperature: float = Form(0),
        assessment_temperature: float = Form(0),
        generation_output_tokens: int = Form(1024),
        assessment_output_tokens: int = Form(1024),
    ) -> RedirectResponse:
        try:
            ui_service.queue_inference(instance_id, revision_id, question)
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
        run = runs.submit("chatbot-inference", lambda: ui_service.ask(
            instance_id, revision_id, question,
            RetrievalMethod(retrieval_method), SemanticComparisonMetric(semantic_metric),
            top_k, candidate_pool_size, InferenceModelConfiguration(
                generation_model,
                context_window_tokens=generation_context,
                reserved_response_tokens=generation_output_tokens,
                temperature=generation_temperature,
                timeout_seconds=generation_timeout,
            ),
            InferenceModelConfiguration(
                assessment_model,
                context_window_tokens=assessment_context,
                reserved_response_tokens=assessment_output_tokens,
                temperature=assessment_temperature,
                timeout_seconds=assessment_timeout,
            ),
        ))
        return RedirectResponse(f"{PREFIX}/inference-runs/{run.run_id}", 303)

    @router.get("/inference-runs/{run_id}", response_class=HTMLResponse)
    async def inference_run(request: Request, run_id: str) -> HTMLResponse:
        run = runs.get(run_id)
        if run is None or run.agent_identifier != "chatbot-inference":
            raise HTTPException(404, "Chatbot inference run not found.")
        return render(
            request,
            None if run.state in {BackgroundRunState.COMPLETED, BackgroundRunState.FAILED} else run_id,
            "Inference",
        )

    @router.get("/inference-progress")
    async def inference_progress(run_id: str, revision_id: str) -> dict[str, object]:
        run = runs.get(run_id)
        if run is None or run.agent_identifier != "chatbot-inference":
            raise HTTPException(404, "Chatbot inference run not found.")
        value = ui_service.progress_for(revision_id)
        value.update({"run_state": run.state.value, "result_url": f"{PREFIX}/inference-runs/{run_id}"})
        if run.state is BackgroundRunState.FAILED:
            value.update({"state": "failed", "error": run.error_message})
        return value

    return router
