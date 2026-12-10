"""Regenerate the handoff inventory of files eligible for Git."""

import hashlib
import json
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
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


def main() -> None:
    paths = (
        subprocess.check_output(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT)
        .decode()
        .split("\0")
    )
    files = []
    for name in sorted(set(paths) - {"", "FILE_MANIFEST.json"}):
        path = ROOT / name
        if path.is_file():
            files.append(
                {
                    "path": name,
                    "bytes": path.stat().st_size,
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest()[:16],
                    "role": ROLE.get(Path(name).parts[0], "root"),
                }
            )
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    manifest = {"project": "OmniTwin", "version": version, "n_files": len(files), "files": files}
    (ROOT / "FILE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(len(files), "files")


if __name__ == "__main__":
    main()
