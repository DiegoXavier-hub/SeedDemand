from __future__ import annotations
import hashlib
import json
import platform
from dataclasses import dataclass, field
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path
from typing import Any

TRACKED_PACKAGES: tuple[str, ...] = (
    "pandas",
    "numpy",
    "scipy",
    "statsmodels",
    "prophet",
    "torch",
    "pulp",
    "plotly",
)
_HASH_CHUNK_BYTES = 1 << 20


def file_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(_HASH_CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def package_versions(packages: tuple[str, ...] = TRACKED_PACKAGES) -> dict[str, str]:
    versions = {}
    for name in packages:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = "ausente"
    return versions


@dataclass(frozen=True)
class InputFingerprint:
    name: str
    sha256: str
    bytes: int
    rows: int | None = None
    period: str | None = None

    @classmethod
    def of(cls, path: Path, rows: int | None = None, period: str | None = None) -> InputFingerprint:
        return cls(
            name=path.name,
            sha256=file_digest(path),
            bytes=path.stat().st_size,
            rows=rows,
            period=period,
        )


@dataclass
class RunManifest:
    started_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds"))
    finished_at: str | None = None
    python: str = field(default_factory=platform.python_version)
    platform_name: str = field(default_factory=platform.platform)
    packages: dict[str, str] = field(default_factory=package_versions)
    settings: dict[str, Any] = field(default_factory=dict)
    inputs: list[dict[str, Any]] = field(default_factory=list)
    steps: list[dict[str, Any]] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    def add_input(self, fingerprint: InputFingerprint) -> None:
        self.inputs.append(
            {
                "name": fingerprint.name,
                "sha256": fingerprint.sha256,
                "bytes": fingerprint.bytes,
                "rows": fingerprint.rows,
                "period": fingerprint.period,
            }
        )

    def add_step(self, name: str, seconds: float, outputs: list[str]) -> None:
        self.steps.append({"step": name, "seconds": round(seconds, 2), "outputs": outputs})

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    def write(self, path: Path) -> Path:
        self.finished_at = datetime.now(UTC).isoformat(timespec="seconds")
        payload = {
            "run": {
                "started_at": self.started_at,
                "finished_at": self.finished_at,
                "python": self.python,
                "platform": self.platform_name,
            },
            "packages": self.packages,
            "settings": self.settings,
            "inputs": self.inputs,
            "steps": self.steps,
            "metrics": self.metrics,
            "warnings": self.warnings,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return path
