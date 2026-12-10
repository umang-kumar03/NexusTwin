"""Regenerate FILE_MANIFEST.json (path, bytes, sha256, role) for the Codex handoff."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = {
    "artifacts",
    ".pytest_cache",
    "__pycache__",
    ".git",
    ".venv",
    ".ruff_cache",
    ".env",
    "FILE_MANIFEST.json",
    "junit.xml",
    "omnitwin.egg-info",
    "src/omnitwin.egg-info",
}
ROLE = {
    "src": "library",
    "api": "backend",
    "dashboard": "ui",
    "tests": "tests",
    "scripts": "scripts",
    "docs": "docs",
    "research": "research",
    "reports": "generated report",
    "data": "data",
    "database": "database",
    "configs": "config",
    ".github": "ci",
}
files = []
for p in sorted(ROOT.rglob("*")):
    rel = p.relative_to(ROOT)
    if p.is_dir() or any(part in SKIP or part.endswith(".egg-info") for part in rel.parts) or p.suffix == ".pyc":
        continue
    if (rel.parts[:2] in {("data", "raw"), ("data", "processed")} and p.name != ".gitkeep") or (
        p.name.startswith(".env.") and p.name != ".env.example"
    ):
        continue
    files.append(
        {
            "path": str(rel),
            "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()[:16],
            "role": ROLE.get(rel.parts[0], "root"),
        }
    )
(ROOT / "FILE_MANIFEST.json").write_text(
    json.dumps({"project": "NexusTwin", "version": "0.2.0", "n_files": len(files), "files": files}, indent=1)
)
print(len(files), "files")
