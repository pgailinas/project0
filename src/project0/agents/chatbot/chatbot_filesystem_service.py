"""Authorized server-side filesystem browsing for Chatbot Dashboard inputs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ChatbotFilesystemEntry:
    name: str
    path: str
    is_directory: bool


class ChatbotFilesystemService:
    """List and validate paths beneath explicitly configured roots."""

    def __init__(self, authorized_roots: tuple[str, ...]) -> None:
        roots = tuple(
            Path(value).expanduser().resolve()
            for value in authorized_roots if value.strip()
        )
        if len(roots) != len(set(roots)):
            roots = tuple(dict.fromkeys(roots))
        self._roots = roots

    @property
    def roots(self) -> tuple[str, ...]:
        return tuple(str(root) for root in self._roots)

    def validate(self, value: str, *, require_directory: bool) -> Path:
        candidate = Path(value).expanduser()
        absolute = candidate.absolute()
        if any(part.is_symlink() for part in (absolute, *absolute.parents)):
            raise ValueError("Symbolic-link filesystem selections are not allowed.")
        resolved = candidate.resolve()
        if not any(_is_within(resolved, root) for root in self._roots):
            raise ValueError("The selected path is outside authorized filesystem roots.")
        if require_directory and not resolved.is_dir():
            raise ValueError("The selected path must be an existing directory.")
        if not require_directory and not resolved.is_file():
            raise ValueError("The selected path must be an existing file.")
        return resolved

    def browse(
        self, value: str | None, *, include_files: bool
    ) -> tuple[str | None, tuple[ChatbotFilesystemEntry, ...]]:
        if not self._roots:
            return None, ()
        requested = value or str(self._roots[0])
        requested_path = Path(requested).expanduser()
        if include_files and requested_path.is_file():
            current = self.validate(requested, require_directory=False).parent
        else:
            current = self.validate(requested, require_directory=True)
        entries = []
        for child in sorted(current.iterdir(), key=lambda item: (not item.is_dir(), item.name.casefold())):
            if child.is_symlink() or (not child.is_dir() and not include_files):
                continue
            if not child.is_dir() and not child.is_file():
                continue
            entries.append(ChatbotFilesystemEntry(child.name, str(child), child.is_dir()))
        parent = current.parent if any(
            current != root and _is_within(current.parent, root) for root in self._roots
        ) else None
        return (str(parent) if parent else None), tuple(entries)


def _is_within(candidate: Path, root: Path) -> bool:
    try:
        candidate.relative_to(root)
    except ValueError:
        return False
    return True
