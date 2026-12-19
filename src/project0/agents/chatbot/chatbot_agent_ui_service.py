"""Dashboard coordination for persistent Chatbot Agent instances."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re
from threading import Lock
from typing import Mapping

from project0.agents.chatbot.chatbot_instance_service import ChatbotInstanceService
from project0.agents.chatbot.chatbot_instance_store import ChatbotInstanceStore
from project0.agents.chatbot.chatbot_filesystem_service import ChatbotFilesystemService
from project0.agents.chatbot.document_processing_service import ChatbotDocumentProcessingService
from project0.agents.chatbot.embedding_service import ChatbotEmbeddingService
from project0.agents.chatbot.inference_service import ChatbotInferenceService
from project0.agents.chatbot.source_acquisition_service import ChatbotSourceAcquisitionService
from project0.models.chatbot_models import (
    ChatbotError,
    ChatbotErrorCode,
    ChatbotLifecycleStatus,
    ChatbotSourceDefinition,
    CreateChatbotInstanceRequest,
    CreateChatbotRevisionRequest,
    DocumentProcessingRequest,
    EmbeddingGenerationRequest,
    InferenceConfiguration,
    InferenceModelConfiguration,
    InferenceRequest,
    RetrievalConfiguration,
    RetrievalMethod,
    SemanticComparisonMetric,
    SourceAcquisitionRequest,
)


@dataclass(frozen=True, slots=True)
class ChatbotPreparation:
    instance_id: str
    revision_id: str
    acquisition: object
    processing: object
    embeddings: object
    source_locations: Mapping[str, str]


@dataclass(slots=True)
class ChatbotUIState:
    selected_instance_id: str | None = None
    selected_revision_id: str | None = None
    preparation_by_revision: dict[str, ChatbotPreparation] = field(default_factory=dict)
    evaluation_authorizations: set[tuple[str, str]] = field(default_factory=set)
    conversations: dict[tuple[str, str], list[dict[str, object]]] = field(default_factory=dict)
    progress: dict[str, dict[str, object]] = field(default_factory=dict)
    instance_directories: dict[str, str] = field(default_factory=dict)
    source_definitions: dict[str, tuple[ChatbotSourceDefinition, ...]] = field(default_factory=dict)


class ChatbotAgentUIService:
    """Coordinate existing Chatbot services for browser interaction."""

    def __init__(
        self,
        instance_service: ChatbotInstanceService,
        acquisition_service: ChatbotSourceAcquisitionService,
        processing_service: ChatbotDocumentProcessingService,
        embedding_service: ChatbotEmbeddingService,
        inference_service: ChatbotInferenceService,
        provider_mode: str,
        embedding_model: str,
        generation_model: str,
        assessment_model: str,
        maximum_sources: int = 20,
        maximum_redirects: int = 5,
        maximum_discovered_sources: int = 100,
        maximum_discovery_depth: int = 2,
        instance_store: ChatbotInstanceStore | None = None,
        filesystem_service: ChatbotFilesystemService | None = None,
    ) -> None:
        self.instances = instance_service
        self.acquisition = acquisition_service
        self.processing = processing_service
        self.embeddings = embedding_service
        self.inference = inference_service
        self.provider_mode = provider_mode
        self.embedding_model = embedding_model
        self.generation_model = generation_model
        self.assessment_model = assessment_model
        self.maximum_sources = maximum_sources
        self.maximum_redirects = maximum_redirects
        self.maximum_discovered_sources = maximum_discovered_sources
        self.maximum_discovery_depth = maximum_discovery_depth
        self.store = instance_store or ChatbotInstanceStore()
        self.filesystem = filesystem_service or ChatbotFilesystemService(())
        self.state = ChatbotUIState()
        self._lock = Lock()

    def create_instance(self, name: str, parent_directory: str) -> tuple[str, str]:
        normalized_name = name.strip()
        if (
            not normalized_name
            or normalized_name in {".", ".."}
            or "/" in normalized_name
            or "\\" in normalized_name
            or not re.fullmatch(r"[^\x00-\x1f]+", normalized_name)
        ):
            raise ValueError("Instance name is not a valid directory name.")
        parent = self.filesystem.validate(parent_directory, require_directory=True)
        destination_directory = parent / normalized_name
        instance = self.instances.create_instance(
            CreateChatbotInstanceRequest(name=normalized_name)
        )
        try:
            root = self.store.create(destination_directory, instance)
        except Exception:
            self.instances.remove_instance(instance.instance_id)
            raise
        self.state.instance_directories[instance.instance_id] = str(root)
        revision = self.instances.create_revision(
            CreateChatbotRevisionRequest(instance_id=instance.instance_id)
        )
        self.select(instance.instance_id, revision.revision_id)
        self._persist_instance(instance.instance_id)
        return instance.instance_id, revision.revision_id

    def open_instance(self, directory: str) -> tuple[str, str]:
        directory = str(self.filesystem.validate(directory, require_directory=True))
        instance, revisions, artifacts = self.store.open(directory)
        self.instances.restore_instance(instance, revisions)
        self.state.instance_directories[instance.instance_id] = str(
            Path(directory).expanduser().resolve()
        )
        for revision_id, values in artifacts.items():
            if values.get("preparation"):
                preparation = values["preparation"]
                self.state.preparation_by_revision[revision_id] = ChatbotPreparation(
                    instance_id=instance.instance_id,
                    revision_id=revision_id,
                    acquisition=preparation["acquisition"],
                    processing=preparation["processing"],
                    embeddings=preparation["embeddings"],
                    source_locations=preparation["source_locations"],
                )
            self.state.source_definitions[revision_id] = tuple(values.get("sources", ()))
            self.state.conversations[(instance.instance_id, revision_id)] = list(
                values.get("conversation", ())
            )
            if values.get("evaluation_authorized"):
                self.state.evaluation_authorizations.add((instance.instance_id, revision_id))
        selected = revisions[-1].revision_id if revisions else self.create_revision(instance.instance_id)
        self.select(instance.instance_id, selected)
        return instance.instance_id, selected

    def delete_instance(self, directory: str, confirmation_name: str) -> str:
        resolved = self.filesystem.validate(directory, require_directory=True)
        if str(resolved) in self.filesystem.roots:
            raise ValueError("An authorized filesystem root cannot be deleted as an instance.")
        if str(resolved) in self.state.instance_directories.values():
            raise ValueError("Close the active chatbot instance before deleting it.")
        return self.store.delete(resolved, confirmation_name).name

    def new_request(self) -> None:
        instance_id = self.state.selected_instance_id
        if instance_id is None:
            return
        revision_id = self.state.selected_revision_id
        if revision_id and self.progress_for(revision_id).get("state") in {"queued", "running"}:
            raise ValueError("The active operation must finish before starting a new request.")
        self.close_instance(instance_id)

    def close_instance(self, instance_id: str) -> None:
        self._persist_instance(instance_id)
        revision_ids = tuple(
            revision.revision_id for revision in self.instances.list_revisions(instance_id)
        )
        self.instances.remove_instance(instance_id)
        with self._lock:
            self.state.instance_directories.pop(instance_id, None)
            for revision_id in revision_ids:
                self.state.preparation_by_revision.pop(revision_id, None)
                self.state.source_definitions.pop(revision_id, None)
                self.state.conversations.pop((instance_id, revision_id), None)
                self.state.evaluation_authorizations.discard((instance_id, revision_id))
            if self.state.selected_instance_id == instance_id:
                self.state.selected_instance_id = None
                self.state.selected_revision_id = None

    def create_revision(self, instance_id: str) -> str:
        revision = self.instances.create_revision(
            CreateChatbotRevisionRequest(instance_id=instance_id)
        )
        self.select(instance_id, revision.revision_id)
        self._persist_instance(instance_id)
        return revision.revision_id

    def save_sources(
        self,
        instance_id: str,
        revision_id: str,
        sources: tuple[ChatbotSourceDefinition, ...],
    ) -> None:
        revision = self.instances.get_revision(instance_id, revision_id)
        if revision.status is not ChatbotLifecycleStatus.PENDING:
            raise ValueError("Sources can only be edited on a pending revision.")
        if not sources or len(sources) > self.maximum_sources:
            raise ValueError(f"Source configuration requires 1-{self.maximum_sources} valid sources.")
        with self._lock:
            self.state.source_definitions[revision_id] = sources
        self._persist_instance(instance_id)

    def modify_sources(self, instance_id: str, revision_id: str) -> str:
        self.instances.get_revision(instance_id, revision_id)
        replacement_id = self.create_revision(instance_id)
        existing = self.state.source_definitions.get(revision_id, ())
        if existing:
            self.state.source_definitions[replacement_id] = existing
            self._persist_instance(instance_id)
        return replacement_id

    def select(self, instance_id: str, revision_id: str) -> None:
        self.instances.get_revision(instance_id, revision_id)
        with self._lock:
            self.state.selected_instance_id = instance_id
            self.state.selected_revision_id = revision_id

    def prepare(
        self,
        instance_id: str,
        revision_id: str,
        sources: tuple[ChatbotSourceDefinition, ...],
    ) -> ChatbotPreparation:
        if not sources or len(sources) > self.maximum_sources:
            raise ValueError(
                f"Preparation requires 1-{self.maximum_sources} sources."
            )
        self._progress(revision_id, "acquisition", "running", source_count=len(sources))
        self.instances.transition_revision(
            instance_id, revision_id, ChatbotLifecycleStatus.RUNNING
        )
        try:
            acquisition = self.acquisition.acquire(
                SourceAcquisitionRequest(instance_id, revision_id, sources)
            )
            if not acquisition.snapshots:
                raise ValueError("No source snapshots were acquired.")
            self._progress(
                revision_id,
                "document_processing",
                "running",
                acquired_count=len(acquisition.snapshots),
                source_failure_count=len(acquisition.failures),
            )
            processing = self.processing.process(
                DocumentProcessingRequest(
                    instance_id, revision_id, acquisition.snapshots
                )
            )
            if not processing.chunks:
                raise ValueError("No document chunks were produced.")
            self._progress(
                revision_id,
                "embedding_generation",
                "running",
                document_count=len(processing.documents),
                chunk_count=len(processing.chunks),
            )
            embeddings = self.embeddings.generate_documents(
                EmbeddingGenerationRequest(
                    instance_id, revision_id, processing.chunks
                )
            )
            if not embeddings.representations:
                raise ValueError("No valid embeddings were generated.")
            preparation = ChatbotPreparation(
                instance_id=instance_id,
                revision_id=revision_id,
                acquisition=acquisition,
                processing=processing,
                embeddings=embeddings,
                source_locations={
                    snapshot.source_id: snapshot.resolved_location
                    for snapshot in acquisition.snapshots
                },
            )
            warnings = bool(
                acquisition.failures
                or processing.failures
                or embeddings.failures
            )
            self.instances.transition_revision(
                instance_id,
                revision_id,
                ChatbotLifecycleStatus.COMPLETED_WITH_WARNINGS
                if warnings
                else ChatbotLifecycleStatus.COMPLETED,
            )
            with self._lock:
                self.state.preparation_by_revision[revision_id] = preparation
                self.state.source_definitions[revision_id] = sources
            self._persist_instance(instance_id)
            self._progress(
                revision_id,
                "complete",
                "completed_with_warnings" if warnings else "completed",
                representation_count=len(embeddings.representations),
            )
            return preparation
        except Exception as error:
            self._progress(revision_id, "failed", "failed", error=str(error))
            try:
                self.instances.fail_revision(
                    instance_id,
                    revision_id,
                    ChatbotError(
                        code=ChatbotErrorCode.RETRIEVAL_FAILED,
                        operation="prepare_chatbot",
                        message=str(error),
                        instance_id=instance_id,
                        revision_id=revision_id,
                    ),
                )
            except ValueError:
                pass
            self._persist_instance(instance_id)
            raise

    def authorize_evaluation(self, instance_id: str, revision_id: str) -> None:
        revision = self.instances.get_revision(instance_id, revision_id)
        if revision.status not in {
            ChatbotLifecycleStatus.COMPLETED,
            ChatbotLifecycleStatus.COMPLETED_WITH_WARNINGS,
        } or revision_id not in self.state.preparation_by_revision:
            raise ValueError("Only a successfully prepared revision may be evaluated.")
        with self._lock:
            self.state.evaluation_authorizations.add((instance_id, revision_id))
        self._persist_instance(instance_id)

    def ask(
        self,
        instance_id: str,
        revision_id: str,
        question: str,
        retrieval_method: RetrievalMethod,
        semantic_metric: SemanticComparisonMetric,
        top_k: int,
        candidate_pool_size: int,
        generation_configuration: InferenceModelConfiguration,
        assessment_configuration: InferenceModelConfiguration,
    ) -> object:
        preparation = self.state.preparation_by_revision.get(revision_id)
        if preparation is None or preparation.instance_id != instance_id:
            raise ValueError("The selected revision has not been prepared.")
        evaluation_mode = (
            instance_id,
            revision_id,
        ) in self.state.evaluation_authorizations
        history_key = (instance_id, revision_id)
        history = self.state.conversations.setdefault(history_key, [])
        result = self.inference.infer(
            InferenceRequest(
                instance_id=instance_id,
                revision_id=revision_id,
                question=question,
                chunks=preparation.processing.chunks,
                representations=preparation.embeddings.representations,
                source_locations=preparation.source_locations,
                conversation_context=tuple(
                    str(item["question"]) + "\n" + str(item["answer"])
                    for item in history[-4:]
                ),
                configuration=InferenceConfiguration(
                    retrieval=RetrievalConfiguration(
                        method=retrieval_method,
                        semantic_metric=semantic_metric,
                        top_k=top_k,
                        candidate_pool_size=candidate_pool_size,
                    ),
                    generation=generation_configuration,
                    assessment=assessment_configuration,
                    evaluation_mode=evaluation_mode,
                ),
            )
        )
        with self._lock:
            history.append(
                {"question": question, "answer": result.final_answer, "result": result}
            )
        self._persist_instance(instance_id)
        return result

    def _persist_instance(self, instance_id: str) -> None:
        directory = self.state.instance_directories.get(instance_id)
        if directory is None:
            return
        instance = self.instances.get_instance(instance_id)
        revisions = self.instances.list_revisions(instance_id)
        artifacts: dict[str, dict[str, object]] = {}
        for revision in revisions:
            revision_id = revision.revision_id
            preparation = self.state.preparation_by_revision.get(revision_id)
            artifacts[revision_id] = {
                "sources": self.state.source_definitions.get(revision_id, ()),
                "preparation": None if preparation is None else {
                    "acquisition": preparation.acquisition,
                    "processing": preparation.processing,
                    "embeddings": preparation.embeddings,
                    "source_locations": dict(preparation.source_locations),
                },
                "evaluation_authorized": (
                    instance_id, revision_id
                ) in self.state.evaluation_authorizations,
                "conversation": tuple(
                    self.state.conversations.get((instance_id, revision_id), ())
                ),
            }
        self.store.save(directory, instance, revisions, artifacts)

    def page(self, instance_id: str | None = None, revision_id: str | None = None) -> dict[str, object]:
        instances = self.instances.list_instances()
        if instance_id and revision_id:
            self.select(instance_id, revision_id)
        selected_instance = self.state.selected_instance_id
        selected_revision = self.state.selected_revision_id
        revisions = (
            self.instances.list_revisions(selected_instance)
            if selected_instance
            else ()
        )
        selected_revision_record = next(
            (
                revision for revision in revisions
                if revision.revision_id == selected_revision
            ),
            None,
        )
        preparation = (
            self.state.preparation_by_revision.get(selected_revision)
            if selected_revision
            else None
        )
        examinations = ()
        if preparation:
            examinations = tuple(
                self.embeddings.examine(item)
                for item in preparation.embeddings.representations[:10]
            )
        return {
            "instances": instances,
            "revisions": revisions,
            "selected_instance_id": selected_instance,
            "selected_revision_id": selected_revision,
            "selected_revision": selected_revision_record,
            "preparation": preparation,
            "evaluation_authorized": (
                selected_instance,
                selected_revision,
            ) in self.state.evaluation_authorizations,
            "conversation": tuple(
                self.state.conversations.get(
                    (selected_instance, selected_revision), []
                )
            ),
            "examinations": examinations,
            "provider_mode": self.provider_mode,
            "embedding_model": self.embedding_model,
            "generation_model": self.generation_model,
            "assessment_model": self.assessment_model,
            "maximum_sources": self.maximum_sources,
            "maximum_redirects": self.maximum_redirects,
            "maximum_discovered_sources": self.maximum_discovered_sources,
            "maximum_discovery_depth": self.maximum_discovery_depth,
            "selected_instance_directory": (
                self.state.instance_directories.get(selected_instance)
                if selected_instance else None
            ),
            "configured_sources": (
                self.state.source_definitions.get(selected_revision, ())
                if selected_revision else ()
            ),
            "source_configuration_read_only": bool(preparation),
            "filesystem_roots": self.filesystem.roots,
            "workflow_stage": self._workflow_stage(
                selected_instance, selected_revision, preparation
            ),
            "preparation_progress": (
                self.progress_for(selected_revision)
                if selected_revision
                else {"stage": "ready", "state": "idle"}
            ),
        }

    def _workflow_stage(
        self, instance_id: str | None, revision_id: str | None, preparation: object | None
    ) -> str:
        if instance_id is None:
            return "instance"
        if revision_id and not self.state.source_definitions.get(revision_id):
            return "sources"
        if preparation is None:
            return "preparation"
        if (instance_id, revision_id) not in self.state.evaluation_authorizations:
            return "evaluation"
        return "conversation"

    def progress_for(self, revision_id: str) -> dict[str, object]:
        return dict(self.state.progress.get(revision_id, {"stage": "ready", "state": "idle"}))

    def mark_preparation_queued(self, revision_id: str) -> None:
        self._progress(revision_id, "preparation", "queued")

    def _progress(self, revision_id: str, stage: str, state: str, **counts: object) -> None:
        with self._lock:
            self.state.progress[revision_id] = {"stage": stage, "state": state, **counts}
