"""Portable, manifest-driven persistence for user-managed chatbot instances."""

from __future__ import annotations

import base64
from dataclasses import fields, is_dataclass
from datetime import datetime
from enum import Enum
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
from typing import Any

from project0.models import chatbot_models
from project0.models.chatbot_models import ChatbotInstance, ChatbotRevision


FORMAT_NAME = "project0-chatbot-instance"
FORMAT_VERSION = 2


class ChatbotInstanceStoreError(ValueError):
    """A safe persistent-instance validation or write failure."""

    def __init__(self, message: str, code: str = "invalid_instance") -> None:
        super().__init__(message)
        self.code = code


class ChatbotInstanceStore:
    """Persist independent instances using relative references and checksums."""

    def create(self, directory: str | Path, instance: ChatbotInstance) -> Path:
        root = Path(directory).expanduser().resolve()
        try:
            root.mkdir(parents=True, exist_ok=False)
        except FileExistsError as error:
            raise ChatbotInstanceStoreError(
                "The destination directory already exists; it was not overwritten."
            ) from error
        for child in ("revisions", "conversations", "diagnostics"):
            (root / child).mkdir()
        manifest = {
            "format": FORMAT_NAME,
            "format_version": FORMAT_VERSION,
            "generation": 0,
            "instance": _encode(instance),
            "revisions": [],
            "artifacts": {},
        }
        self._atomic_write(root / "instance.json", _json_bytes(manifest))
        return root

    def open(
        self, directory: str | Path
    ) -> tuple[ChatbotInstance, tuple[ChatbotRevision, ...], dict[str, dict[str, Any]]]:
        root = Path(directory).expanduser().resolve()
        manifest = self._read_manifest(root)
        instance = _decode(manifest["instance"])
        revisions = tuple(_decode(value) for value in manifest["revisions"])
        if not isinstance(instance, ChatbotInstance) or not all(
            isinstance(value, ChatbotRevision) for value in revisions
        ):
            raise ChatbotInstanceStoreError("Instance manifest records are incompatible.")
        artifacts: dict[str, dict[str, Any]] = {}
        for revision_id, entry in manifest.get("artifacts", {}).items():
            relative = self._safe_relative(entry["path"])
            path = root / relative
            try:
                payload = path.read_bytes()
            except OSError as error:
                raise ChatbotInstanceStoreError(
                    f"Revision artifact is missing or inaccessible: {revision_id}."
                ) from error
            if sha256(payload).hexdigest() != entry["sha256"]:
                raise ChatbotInstanceStoreError(
                    f"Revision artifact integrity check failed: {revision_id}."
                )
            artifacts[revision_id] = _decode(json.loads(payload))
        return instance, revisions, artifacts

    def inspect(self, directory: str | Path) -> ChatbotInstance:
        """Validate and return instance identity without loading artifacts."""

        root = Path(directory).expanduser()
        if root.is_symlink():
            raise ChatbotInstanceStoreError(
                "Symbolic-link instance directories are not allowed.",
                "unsafe_instance_path",
            )
        manifest = self._read_manifest(root.resolve())
        instance = _decode(manifest["instance"])
        if not isinstance(instance, ChatbotInstance):
            raise ChatbotInstanceStoreError(
                "Instance manifest identity is incompatible.", "incompatible_instance"
            )
        return instance

    def delete(self, directory: str | Path, confirmation_name: str) -> ChatbotInstance:
        """Permanently remove exactly one validated, unlocked instance directory."""

        root = Path(directory).expanduser()
        instance = self.inspect(root)
        resolved = root.resolve()
        if confirmation_name != instance.name:
            raise ChatbotInstanceStoreError(
                "Instance name confirmation does not match.", "confirmation_mismatch"
            )
        if (resolved / ".instance.lock").exists():
            raise ChatbotInstanceStoreError(
                "The instance is locked by an active operation.", "instance_locked"
            )
        shutil.rmtree(resolved)
        return instance

    def save(
        self,
        directory: str | Path,
        instance: ChatbotInstance,
        revisions: tuple[ChatbotRevision, ...],
        revision_artifacts: dict[str, dict[str, Any]],
    ) -> None:
        root = Path(directory).expanduser().resolve()
        lock = self._lock(root)
        try:
            manifest = self._read_manifest(root)
            generation = int(manifest["generation"])
            artifact_entries = dict(manifest.get("artifacts", {}))
            for revision_id, value in revision_artifacts.items():
                revision_root = root / "revisions" / revision_id
                for child in ("sources", "documents", "embeddings", "indexes", "evaluations"):
                    (revision_root / child).mkdir(parents=True, exist_ok=True)
                relative = (
                    Path("revisions") / revision_id /
                    f"artifacts-{generation + 1}.json"
                )
                payload = _json_bytes(_encode(value))
                self._atomic_write(root / relative, payload)
                artifact_entries[revision_id] = {
                    "path": relative.as_posix(),
                    "sha256": sha256(payload).hexdigest(),
                }
            updated = {
                **manifest,
                "generation": generation + 1,
                "instance": _encode(instance),
                "revisions": [_encode(value) for value in revisions],
                "artifacts": artifact_entries,
            }
            current = self._read_manifest(root)
            if int(current["generation"]) != generation:
                raise ChatbotInstanceStoreError("The instance changed during this write.")
            self._atomic_write(root / "instance.json", _json_bytes(updated))
        finally:
            lock.unlink(missing_ok=True)

    def _read_manifest(self, root: Path) -> dict[str, Any]:
        try:
            value = json.loads((root / "instance.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ChatbotInstanceStoreError("Instance manifest is missing or corrupted.") from error
        if value.get("format") != FORMAT_NAME or value.get("format_version") != FORMAT_VERSION:
            raise ChatbotInstanceStoreError("Instance format is incompatible with this Project0 version.")
        return value

    def _lock(self, root: Path) -> Path:
        lock = root / ".instance.lock"
        try:
            descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError as error:
            raise ChatbotInstanceStoreError("Another process is writing this instance.") from error
        os.close(descriptor)
        return lock

    @staticmethod
    def _atomic_write(path: Path, payload: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(f".{path.name}.tmp-{os.getpid()}")
        try:
            with temporary.open("xb") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)

    @staticmethod
    def _safe_relative(value: str) -> Path:
        path = Path(value)
        if path.is_absolute() or ".." in path.parts:
            raise ChatbotInstanceStoreError("Instance contains an unsafe artifact reference.")
        return path


def _json_bytes(value: Any) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def _encode(value: Any) -> Any:
    if is_dataclass(value) and not isinstance(value, type):
        return {
            "$type": type(value).__name__,
            "fields": {field.name: _encode(getattr(value, field.name)) for field in fields(value)},
        }
    if isinstance(value, Enum):
        return {"$enum": type(value).__name__, "value": value.value}
    if isinstance(value, datetime):
        return {"$datetime": value.isoformat()}
    if isinstance(value, bytes):
        return {"$bytes": base64.b64encode(value).decode("ascii")}
    if isinstance(value, tuple):
        return {"$tuple": [_encode(item) for item in value]}
    if isinstance(value, dict) or hasattr(value, "items"):
        return {str(key): _encode(item) for key, item in value.items()}
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise ChatbotInstanceStoreError(f"Unsupported persistent value: {type(value).__name__}.")


def _decode(value: Any) -> Any:
    if isinstance(value, list):
        return [_decode(item) for item in value]
    if not isinstance(value, dict):
        return value
    if "$datetime" in value:
        return datetime.fromisoformat(value["$datetime"])
    if "$bytes" in value:
        return base64.b64decode(value["$bytes"], validate=True)
    if "$tuple" in value:
        return tuple(_decode(item) for item in value["$tuple"])
    if "$enum" in value:
        enum_type = getattr(chatbot_models, value["$enum"], None)
        if not isinstance(enum_type, type) or not issubclass(enum_type, Enum):
            raise ChatbotInstanceStoreError("Instance contains an unknown enum type.")
        return enum_type(value["value"])
    if "$type" in value:
        record_type = getattr(chatbot_models, value["$type"], None)
        if not isinstance(record_type, type) or not is_dataclass(record_type):
            raise ChatbotInstanceStoreError("Instance contains an unknown record type.")
        return record_type(**{key: _decode(item) for key, item in value["fields"].items()})
    return {key: _decode(item) for key, item in value.items()}
