"""Prompt store — versioned persistence for compiled DSPy prompts.

Traces to: R-NEW-7.5 (store and version compiled prompts)

GoT Trace:
  BRANCH — sqlite DB vs flat JSON vs versioned binary files
  SCORE  — versioned binary files 0.93 (simple, offline, zero extra deps)
  MERGE  — directory per signature, version number in filename: name_v{ver}.pkl
"""

from __future__ import annotations

import re
from pathlib import Path


class FilePromptStore:
    """File-based prompt store implementing IPromptStore protocol.

    Layout: base_dir/{signature_name}_v{version}.pkl
    Traces to: R-NEW-7.5 (version and persist compiled prompts).
    """

    def __init__(self, base_dir: Path) -> None:
        self._base_dir = base_dir
        self._base_dir.mkdir(parents=True, exist_ok=True)

    def save_compiled(
        self, signature_name: str, compiled: bytes, version: int
    ) -> None:
        """Persist a compiled prompt for the given signature.

        Traces to: R-NEW-7.5
        """
        path = self._base_dir / f"{signature_name}_v{version}.pkl"
        path.write_bytes(compiled)

    def load_compiled(
        self, signature_name: str
    ) -> tuple[bytes, int] | None:
        """Load the latest compiled prompt and its version, or None.

        Returns (bytes, version_number) for the highest version file.
        Traces to: R-NEW-7.5
        """
        versions = self.list_versions(signature_name)
        if not versions:
            return None
        latest = max(versions)
        path = self._base_dir / f"{signature_name}_v{latest}.pkl"
        return path.read_bytes(), latest

    def list_signatures(self) -> list[str]:
        """Return all signature names that have compiled prompts stored."""
        seen: set[str] = set()
        for f in self._base_dir.glob("*_v*.pkl"):
            m = re.match(r"^(.+)_v\d+\.pkl$", f.name)
            if m:
                seen.add(m.group(1))
        return sorted(seen)

    def list_versions(
        self, signature_name: str
    ) -> list[int]:
        """Return all stored version numbers for a signature (sorted ascending)."""
        versions: list[int] = []
        for f in self._base_dir.glob(f"{signature_name}_v*.pkl"):
            m = re.match(rf"^{re.escape(signature_name)}_v(\d+)\.pkl$", f.name)
            if m:
                versions.append(int(m.group(1)))
        return sorted(versions)

    # IPromptStore protocol compatibility methods
    def get(self, name: str, version: int | None = None) -> str:
        """Get a prompt string (latest or specific version).

        Returns empty string if not found.
        """
        if version is not None:
            path = self._base_dir / f"{name}_v{version}.pkl"
            if path.exists():
                return path.read_bytes().decode("utf-8", errors="replace")
            return ""
        result = self.load_compiled(name)
        if result is None:
            return ""
        data, _ = result
        return data.decode("utf-8", errors="replace")

    def save(self, name: str, content: str) -> None:
        """Save a new version of a prompt string."""
        versions = self.list_versions(name)
        next_ver = (max(versions) + 1) if versions else 1
        self.save_compiled(name, content.encode("utf-8"), next_ver)

