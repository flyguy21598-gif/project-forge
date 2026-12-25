"""MODULE A — Repository Intelligence Analyzer.

Recursively inspects local repositories to build a complete project inventory:
languages, frameworks, structure, dependencies, configs, entry points, missing docs,
suspicious/unused files, duplicated code blocks, and a deterministic SHA-256 fingerprint.
"""

from __future__ import annotations

import ast
import fnmatch
import hashlib
import json
import os
import re
import tomllib
from collections import defaultdict
from pathlib import Path
from typing import Any

from forge.config import AnalysisConfig
from forge.logging_config import get_logger
from forge.models import (
    DependencyRecord,
    DuplicateBlock,
    DuplicateOccurrence,
    EntryPoint,
    FileRecord,
    FrameworkDetection,
    LanguageStat,
    MissingDocItem,
    RepositoryInventory,
    SuspiciousFile,
)

logger = get_logger("analyzers.repository")

EXTENSION_LANGUAGE_MAP: dict[str, str] = {
    ".py": "Python",
    ".pyi": "Python",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".json": "JSON",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".toml": "TOML",
    ".ini": "INI",
    ".cfg": "INI",
    ".md": "Markdown",
    ".rst": "reStructuredText",
    ".html": "HTML",
    ".htm": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".sql": "SQL",
    ".sh": "Shell",
    ".bash": "Shell",
    ".zsh": "Shell",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".kt": "Kotlin",
    ".c": "C",
    ".h": "C/C++ Header",
    ".cpp": "C++",
    ".hpp": "C++",
    ".rb": "Ruby",
    ".php": "PHP",
    ".xml": "XML",
    ".txt": "Text",
    ".env": "Environment",
}

FILENAME_LANGUAGE_MAP: dict[str, str] = {
    "Dockerfile": "Dockerfile",
    "Makefile": "Makefile",
    "Jenkinsfile": "Groovy",
    "Procfile": "Config",
    ".gitignore": "Git",
    ".dockerignore": "Docker",
    ".env": "Environment",
    ".env.example": "Environment",
    ".env.local": "Environment",
}

SOURCE_CODE_LANGUAGES: set[str] = {
    "Python",
    "TypeScript",
    "JavaScript",
    "Go",
    "Rust",
    "Java",
    "Kotlin",
    "C",
    "C++",
    "Ruby",
    "PHP",
    "Shell",
    "SQL",
    "HTML",
    "CSS",
    "SCSS",
}

DUPLICATE_SCAN_LANGUAGES: set[str] = {
    "Python",
    "TypeScript",
    "JavaScript",
    "Go",
    "Rust",
    "Java",
    "C",
    "C++",
}

CONFIG_FILENAMES: set[str] = {
    "pyproject.toml",
    "setup.py",
    "setup.cfg",
    "requirements.txt",
    "requirements-dev.txt",
    "Pipfile",
    "poetry.lock",
    "package.json",
    "package-lock.json",
    "tsconfig.json",
    "vite.config.ts",
    "vite.config.js",
    "jest.config.js",
    "jest.config.ts",
    "vitest.config.ts",
    "pytest.ini",
    "tox.ini",
    "ruff.toml",
    ".flake8",
    ".eslintrc",
    ".eslintrc.json",
    ".prettierrc",
    "Dockerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
    "Makefile",
    "go.mod",
    "Cargo.toml",
    ".env",
    ".env.example",
}

SUSPICIOUS_EXTENSIONS: set[str] = {
    ".bak",
    ".orig",
    ".tmp",
    ".swp",
    ".swo",
    ".log",
    ".pyc",
    ".pyo",
}

SENSITIVE_FILENAMES: set[str] = {
    ".env",
    ".env.local",
    ".env.production",
    "id_rsa",
    "id_ed25519",
}


def _should_ignore_dir(dirname: str, ignore_patterns: list[str]) -> bool:
    for pattern in ignore_patterns:
        if fnmatch.fnmatch(dirname, pattern):
            return True
    return False


def _detect_language(path: Path) -> str:
    if path.name in FILENAME_LANGUAGE_MAP:
        return FILENAME_LANGUAGE_MAP[path.name]
    if path.name.startswith("Dockerfile"):
        return "Dockerfile"
    if path.name.startswith(".env"):
        return "Environment"
    return EXTENSION_LANGUAGE_MAP.get(path.suffix.lower(), "Other")


def _is_test_file(rel_path: str) -> bool:
    norm = rel_path.replace("\\", "/")
    parts = norm.split("/")
    name = parts[-1]
    if any(p in {"tests", "test", "__tests__", "spec"} for p in parts[:-1]):
        if name.endswith((".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".go", ".rs")):
            if name != "__init__.py" and name != "conftest.py":
                return True
    if re.match(r"^test_.*\.py$", name) or re.match(r"^.*_test\.py$", name):
        return True
    if re.search(r"\.(test|spec)\.(ts|tsx|js|jsx|mjs|cjs)$", name):
        return True
    if name.endswith("_test.go"):
        return True
    return False


def _is_config_file(rel_path: str) -> bool:
    norm = rel_path.replace("\\", "/")
    name = Path(norm).name
    if name in CONFIG_FILENAMES:
        return True
    if name.startswith("requirements") and name.endswith(".txt"):
        return True
    if name.startswith(".env"):
        return True
    if "config" in norm.lower() and Path(norm).suffix.lower() in {
        ".json",
        ".yaml",
        ".yml",
        ".toml",
        ".ini",
        ".cfg",
    }:
        return True
    if norm.startswith(".github/workflows/") and name.endswith((".yml", ".yaml")):
        return True
    return False


def _is_binary_bytes(data: bytes) -> bool:
    sample = data[:8192]
    return b"\x00" in sample


def _parse_requirements_txt(path: Path, rel_path: str) -> list[DependencyRecord]:
    deps: list[DependencyRecord] = []
    is_dev = "dev" in path.name.lower() or "test" in path.name.lower()
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return deps
    for raw_line in content.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or line.startswith(("-", "--", "git+", "http://", "https://")):
            continue
        # Handle extras like uvicorn[standard]==0.34.0
        match = re.match(r"^([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?\s*(.*)$", line)
        if match:
            name = match.group(1).strip()
            spec = match.group(2).strip() or "*"
            deps.append(
                DependencyRecord(
                    ecosystem="python",
                    name=name,
                    version_spec=spec,
                    source_file=rel_path,
                    is_dev=is_dev,
                )
            )
    return deps


def _parse_pyproject_toml(
    path: Path, rel_path: str
) -> tuple[list[DependencyRecord], list[EntryPoint]]:
    deps: list[DependencyRecord] = []
    entry_points: list[EntryPoint] = []
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return deps, entry_points

    project = data.get("project", {})
    for dep_str in project.get("dependencies", []) or []:
        if isinstance(dep_str, str):
            match = re.match(r"^([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?\s*(.*)$", dep_str.strip())
            if match:
                deps.append(
                    DependencyRecord(
                        ecosystem="python",
                        name=match.group(1),
                        version_spec=match.group(2).strip() or "*",
                        source_file=rel_path,
                        is_dev=False,
                    )
                )

    opt_deps = project.get("optional-dependencies", {}) or {}
    for group_name, group_list in opt_deps.items():
        if not isinstance(group_list, list):
            continue
        for dep_str in group_list:
            if isinstance(dep_str, str):
                match = re.match(r"^([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?\s*(.*)$", dep_str.strip())
                if match:
                    deps.append(
                        DependencyRecord(
                            ecosystem="python",
                            name=match.group(1),
                            version_spec=match.group(2).strip() or "*",
                            source_file=rel_path,
                            is_dev=group_name in {"dev", "test", "testing", "lint"},
                        )
                    )

    # Poetry dependencies
    poetry_deps = data.get("tool", {}).get("poetry", {}).get("dependencies", {}) or {}
    for name, spec in poetry_deps.items():
        if name.lower() == "python":
            continue
        spec_str = spec if isinstance(spec, str) else str(spec.get("version", "*")) if isinstance(spec, dict) else "*"
        deps.append(
            DependencyRecord(
                ecosystem="python",
                name=name,
                version_spec=spec_str,
                source_file=rel_path,
                is_dev=False,
            )
        )

    scripts = project.get("scripts", {}) or {}
    for script_name, target in scripts.items():
        entry_points.append(
            EntryPoint(
                path=rel_path,
                kind="cli_script",
                description=f"Python CLI entry point `{script_name}` -> `{target}`",
            )
        )

    return deps, entry_points


def _parse_package_json(
    path: Path, rel_path: str
) -> tuple[list[DependencyRecord], list[EntryPoint]]:
    deps: list[DependencyRecord] = []
    entry_points: list[EntryPoint] = []
    try:
        data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return deps, entry_points

    for section, is_dev in (("dependencies", False), ("devDependencies", True)):
        section_map = data.get(section, {})
        if isinstance(section_map, dict):
            for name, ver in section_map.items():
                deps.append(
                    DependencyRecord(
                        ecosystem="npm",
                        name=str(name),
                        version_spec=str(ver),
                        source_file=rel_path,
                        is_dev=is_dev,
                    )
                )

    scripts = data.get("scripts", {})
    if isinstance(scripts, dict):
        for script_name in ("start", "dev", "build", "test", "preview"):
            if script_name in scripts:
                entry_points.append(
                    EntryPoint(
                        path=rel_path,
                        kind="npm_script",
                        description=f"npm script `{script_name}`: `{scripts[script_name]}`",
                    )
                )
    if isinstance(data.get("main"), str):
        entry_points.append(
            EntryPoint(
                path=data["main"],
                kind="package_main",
                description=f"Node package main module declared in {rel_path}",
            )
        )
    return deps, entry_points


def _parse_go_mod(path: Path, rel_path: str) -> list[DependencyRecord]:
    deps: list[DependencyRecord] = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return deps
    in_require = False
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("require ("):
            in_require = True
            continue
        if in_require and line == ")":
            in_require = False
            continue
        if in_require or line.startswith("require "):
            body = line.replace("require ", "", 1).strip()
            parts = body.split()
            if len(parts) >= 2 and not parts[0].startswith("//"):
                deps.append(
                    DependencyRecord(
                        ecosystem="go",
                        name=parts[0],
                        version_spec=parts[1],
                        source_file=rel_path,
                        is_dev=False,
                    )
                )
    return deps


def _parse_cargo_toml(path: Path, rel_path: str) -> list[DependencyRecord]:
    """Parse Rust dependencies from Cargo.toml using stdlib tomllib."""
    deps: list[DependencyRecord] = []
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return deps

    for section, is_dev in (
        ("dependencies", False),
        ("dev-dependencies", True),
        ("build-dependencies", True),
    ):
        sec_map = data.get(section, {})
        if not isinstance(sec_map, dict):
            continue
        for name, spec in sec_map.items():
            if isinstance(spec, str):
                ver = spec.strip()
            elif isinstance(spec, dict):
                ver = str(spec.get("version", "*")).strip()
            else:
                ver = "*"
            deps.append(
                DependencyRecord(
                    ecosystem="rust",
                    name=str(name),
                    version_spec=ver or "*",
                    source_file=rel_path,
                    is_dev=is_dev,
                )
            )
    return deps


def _detect_frameworks(
    deps: list[DependencyRecord],
    files: list[FileRecord],
    text_cache: dict[str, str],
) -> list[FrameworkDetection]:
    detections: list[FrameworkDetection] = []
    dep_by_lower: dict[str, list[str]] = defaultdict(list)
    for d in deps:
        dep_by_lower[d.name.lower()].append(d.source_file)

    file_paths = {f.path for f in files}

    framework_rules: list[tuple[str, str, list[str]]] = [
        ("FastAPI", "Backend Web Framework", ["fastapi"]),
        ("Flask", "Backend Web Framework", ["flask"]),
        ("Django", "Backend Web Framework", ["django"]),
        ("Pydantic", "Data Validation", ["pydantic"]),
        ("SQLAlchemy", "ORM / Database", ["sqlalchemy"]),
        ("Pytest", "Testing Framework", ["pytest"]),
        ("React", "Frontend UI Library", ["react", "react-dom"]),
        ("Vite", "Frontend Build Tool", ["vite"]),
        ("Next.js", "Full-Stack React Framework", ["next"]),
        ("Express", "Node.js Web Framework", ["express"]),
        ("Vitest", "JS/TS Testing Framework", ["vitest"]),
        ("Jest", "JS/TS Testing Framework", ["jest"]),
        ("TypeScript", "Typed JavaScript", ["typescript"]),
        ("Tailwind CSS", "CSS Framework", ["tailwindcss"]),
    ]

    for fw_name, category, pkg_keys in framework_rules:
        evidence: set[str] = set()
        for key in pkg_keys:
            if key in dep_by_lower:
                evidence.update(dep_by_lower[key])
        if evidence:
            detections.append(
                FrameworkDetection(
                    name=fw_name,
                    category=category,
                    evidence_files=sorted(evidence),
                    confidence="high",
                )
            )

    # Check source-code imports if dependencies weren't declared (e.g. FastAPI or pytest in tests)
    detected_names = {d.name for d in detections}
    if "FastAPI" not in detected_names:
        fastapi_files = [
            p for p, content in text_cache.items()
            if p.endswith(".py") and re.search(r"\bfrom\s+fastapi\b|\bimport\s+fastapi\b", content)
        ]
        if fastapi_files:
            detections.append(
                FrameworkDetection(
                    name="FastAPI",
                    category="Backend Web Framework",
                    evidence_files=sorted(fastapi_files)[:5],
                    confidence="medium",
                )
            )
    if "Pytest" not in detected_names:
        pytest_files = [
            p for p, content in text_cache.items()
            if p.endswith(".py") and ("import pytest" in content or "from pytest" in content)
        ]
        if pytest_files or "pytest.ini" in file_paths:
            detections.append(
                FrameworkDetection(
                    name="Pytest",
                    category="Testing Framework",
                    evidence_files=sorted(pytest_files or ["pytest.ini"])[:5],
                    confidence="medium",
                )
            )

    # Docker / CI detections
    docker_files = [p for p in file_paths if Path(p).name.startswith(("Dockerfile", "docker-compose"))]
    if docker_files:
        detections.append(
            FrameworkDetection(
                name="Docker",
                category="Containerization",
                evidence_files=sorted(docker_files),
                confidence="high",
            )
        )
    gh_workflows = [p for p in file_paths if p.startswith(".github/workflows/")]
    if gh_workflows:
        detections.append(
            FrameworkDetection(
                name="GitHub Actions",
                category="CI/CD",
                evidence_files=sorted(gh_workflows),
                confidence="high",
            )
        )

    return detections


def _detect_entry_points(
    files: list[FileRecord],
    text_cache: dict[str, str],
    existing: list[EntryPoint],
) -> list[EntryPoint]:
    entry_points = list(existing)
    seen: set[tuple[str, str]] = {(e.path, e.kind) for e in entry_points}

    for f in files:
        name = Path(f.path).name
        content = text_cache.get(f.path, "")
        if f.language == "Python":
            if name == "__main__.py":
                key = (f.path, "python_module_main")
                if key not in seen:
                    seen.add(key)
                    entry_points.append(
                        EntryPoint(
                            path=f.path,
                            kind="python_module_main",
                            description="Python package runnable via `python -m <package>`",
                        )
                    )
            elif re.search(r"""if\s+__name__\s*==\s*['"]__main__['"]\s*:""", content):
                key = (f.path, "python_script_main")
                if key not in seen:
                    seen.add(key)
                    entry_points.append(
                        EntryPoint(
                            path=f.path,
                            kind="python_script_main",
                            description="Executable Python script with `__main__` guard",
                        )
                    )
            if re.search(r"\bFastAPI\s*\(", content) or re.search(r"\bFlask\s*\(", content):
                key = (f.path, "web_app_factory")
                if key not in seen:
                    seen.add(key)
                    entry_points.append(
                        EntryPoint(
                            path=f.path,
                            kind="web_app_factory",
                            description="Python WSGI/ASGI web application entry module",
                        )
                    )
        elif name == "Dockerfile":
            entry_points.append(
                EntryPoint(
                    path=f.path,
                    kind="container_build",
                    description="Docker container build specification",
                )
            )
        elif name == "Makefile":
            entry_points.append(
                EntryPoint(
                    path=f.path,
                    kind="build_script",
                    description="Makefile automation entry point",
                )
            )
        elif f.language == "Shell" and "/" not in f.path:
            entry_points.append(
                EntryPoint(
                    path=f.path,
                    kind="shell_script",
                    description=f"Top-level shell automation script ({name})",
                )
            )

    return entry_points


def _detect_missing_documentation(
    repo_root: Path, files: list[FileRecord], text_cache: dict[str, str]
) -> list[MissingDocItem]:
    missing: list[MissingDocItem] = []
    lower_paths = {f.path.lower(): f.path for f in files}
    root_lower = {f.path.lower() for f in files if "/" not in f.path}

    readme_key = next((k for k in root_lower if k.startswith("readme")), None)
    if not readme_key:
        missing.append(
            MissingDocItem(
                name="README.md",
                expected_path="README.md",
                importance="high",
                rationale="Repository has no root README documenting purpose, installation, and usage.",
            )
        )
    else:
        readme_path = lower_paths[readme_key]
        readme_text = text_cache.get(readme_path, "").strip()
        if len(readme_text) < 120:
            missing.append(
                MissingDocItem(
                    name="README.md (incomplete)",
                    expected_path=readme_path,
                    importance="medium",
                    rationale=f"{readme_path} is very short ({len(readme_text)} chars) and likely lacks setup/usage instructions.",
                )
            )

    if not any(k.startswith("license") for k in root_lower):
        missing.append(
            MissingDocItem(
                name="LICENSE",
                expected_path="LICENSE",
                importance="medium",
                rationale="No license file detected at repository root; usage rights are ambiguous.",
            )
        )

    if ".gitignore" not in root_lower:
        missing.append(
            MissingDocItem(
                name=".gitignore",
                expected_path=".gitignore",
                importance="low",
                rationale="No .gitignore file found at repository root to prevent committing build/env artifacts.",
            )
        )

    if not any(k.startswith(("changelog", "release_notes", "history")) for k in root_lower):
        missing.append(
            MissingDocItem(
                name="CHANGELOG.md / RELEASE_NOTES.md",
                expected_path="CHANGELOG.md",
                importance="low",
                rationale="No release history or changelog document found.",
            )
        )

    source_count = sum(1 for f in files if f.language in SOURCE_CODE_LANGUAGES and not f.is_test)
    has_docs = any(
        f.path.lower().startswith("docs/") or "architecture" in f.path.lower()
        for f in files
    )
    if source_count >= 5 and not has_docs:
        missing.append(
            MissingDocItem(
                name="Architecture Documentation",
                expected_path="docs/ARCHITECTURE.md",
                importance="medium",
                rationale=f"Repository contains {source_count} non-test source files but no dedicated docs/ or architecture guide.",
            )
        )

    return missing


def _detect_suspicious_and_unused_files(
    files: list[FileRecord],
    text_cache: dict[str, str],
    entry_points: list[EntryPoint],
) -> list[SuspiciousFile]:
    suspicious: list[SuspiciousFile] = []
    entry_paths = {e.path for e in entry_points}

    # Gather all imported Python module stems across repo
    imported_names: set[str] = set()
    for f in files:
        if f.language != "Python":
            continue
        content = text_cache.get(f.path, "")
        try:
            tree = ast.parse(content, filename=f.path)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        for part in alias.name.split("."):
                            imported_names.add(part)
                elif isinstance(node, ast.ImportFrom):
                    if node.module:
                        for part in node.module.split("."):
                            imported_names.add(part)
                    for alias in node.names:
                        imported_names.add(alias.name)
        except SyntaxError:
            # Fallback regex extraction if file has syntax errors
            for m in re.finditer(r"^\s*(?:from|import)\s+([A-Za-z0-9_.]+)", content, re.M):
                for part in m.group(1).split("."):
                    imported_names.add(part)

    for f in files:
        p = Path(f.path)
        if f.size_bytes == 0 and p.name not in {"__init__.py", ".gitkeep", "py.typed"}:
            suspicious.append(
                SuspiciousFile(
                    path=f.path,
                    reason="Empty file (0 bytes) — potentially leftover placeholder or unused artifact.",
                    size_bytes=f.size_bytes,
                )
            )
            continue

        if p.suffix.lower() in SUSPICIOUS_EXTENSIONS or p.name.endswith("~") or p.name == ".DS_Store":
            suspicious.append(
                SuspiciousFile(
                    path=f.path,
                    reason=f"Temporary, backup, or OS-generated artifact (`{p.name}`).",
                    size_bytes=f.size_bytes,
                )
            )
            continue

        if p.name in SENSITIVE_FILENAMES or p.suffix.lower() in {".pem", ".key", ".p12"}:
            suspicious.append(
                SuspiciousFile(
                    path=f.path,
                    reason=f"Potentially sensitive environment or key file (`{p.name}`) present in repository tree.",
                    size_bytes=f.size_bytes,
                )
            )
            continue

        # Detect potentially unreferenced Python modules (non-test, non-entry, non-__init__, non-conftest)
        if (
            f.language == "Python"
            and not f.is_test
            and f.path not in entry_paths
            and p.name not in {"__init__.py", "__main__.py", "conftest.py", "setup.py"}
        ):
            stem = p.stem
            if stem not in imported_names:
                suspicious.append(
                    SuspiciousFile(
                        path=f.path,
                        reason=(
                            f"Python module `{stem}` is not referenced by any `import` statement "
                            "and is not a detected entry point or test module (potential orphan/unused file)."
                        ),
                        size_bytes=f.size_bytes,
                    )
                )

    return suspicious


def _normalize_code_line(line: str, language: str) -> str:
    stripped = line.strip()
    if not stripped:
        return ""
    if language == "Python" and stripped.startswith("#"):
        return ""
    if language in {"TypeScript", "JavaScript", "Go", "Rust", "Java", "C", "C++"} and stripped.startswith("//"):
        return ""
    # Collapse internal whitespace
    return re.sub(r"\s+", " ", stripped)


def _detect_duplicated_blocks(
    files: list[FileRecord],
    text_cache: dict[str, str],
    min_lines: int = 6,
) -> list[DuplicateBlock]:
    """Detect non-trivial duplicated code blocks across and within source files."""
    # Store normalized lines with original 1-indexed line numbers per file
    file_norm_lines: dict[str, list[tuple[int, str, str]]] = {}
    for f in files:
        if f.language not in DUPLICATE_SCAN_LANGUAGES or f.is_binary:
            continue
        raw_lines = text_cache.get(f.path, "").splitlines()
        entries: list[tuple[int, str, str]] = []
        for idx, raw in enumerate(raw_lines, start=1):
            norm = _normalize_code_line(raw, f.language)
            if norm and len(norm) >= 3 and norm not in {"{", "}", "};", "pass", "return", "else:", ");"}:
                entries.append((idx, norm, raw))
        if len(entries) >= min_lines:
            file_norm_lines[f.path] = entries

    # Hash sliding windows of length `min_lines`
    window_map: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for rel_path, entries in file_norm_lines.items():
        for i in range(len(entries) - min_lines + 1):
            window_text = "\n".join(e[1] for e in entries[i : i + min_lines])
            # Skip import-only blocks or trivial repetitive closing lines
            if all(
                e[1].startswith(("import ", "from ", "export ", "#include"))
                for e in entries[i : i + min_lines]
            ):
                continue
            digest = hashlib.sha256(window_text.encode("utf-8")).hexdigest()[:16]
            window_map[digest].append((rel_path, i))

    # Expand matched windows into maximal non-overlapping duplicate blocks
    visited_starts: set[tuple[str, int]] = set()
    blocks: list[DuplicateBlock] = []
    seen_block_keys: set[tuple[tuple[str, int, int], ...]] = set()

    for digest, hits in window_map.items():
        if len(hits) < 2:
            continue
        # Ensure we don't match identical overlapping window in the same file within min_lines distance
        filtered_hits: list[tuple[str, int]] = []
        for fp, idx in hits:
            if not any(fp == ef and abs(idx - ei) < min_lines for ef, ei in filtered_hits):
                filtered_hits.append((fp, idx))
        if len(filtered_hits) < 2:
            continue
        if all((fp, idx) in visited_starts for fp, idx in filtered_hits):
            continue

        # Extend block forward while all occurrences match
        length = min_lines
        while True:
            next_norms: set[str] = set()
            can_extend = True
            for fp, idx in filtered_hits:
                entries = file_norm_lines[fp]
                if idx + length >= len(entries):
                    can_extend = False
                    break
                next_norms.add(entries[idx + length][1])
            if not can_extend or len(next_norms) != 1:
                break
            length += 1

        occurrences: list[DuplicateOccurrence] = []
        for fp, idx in filtered_hits:
            entries = file_norm_lines[fp]
            for offset in range(length):
                visited_starts.add((fp, idx + offset))
            occurrences.append(
                DuplicateOccurrence(
                    file_path=fp,
                    start_line=entries[idx][0],
                    end_line=entries[idx + length - 1][0],
                )
            )

        key = tuple(sorted((o.file_path, o.start_line, o.end_line) for o in occurrences))
        if key in seen_block_keys:
            continue
        seen_block_keys.add(key)

        first_fp, first_idx = filtered_hits[0]
        snippet_lines = [
            file_norm_lines[first_fp][first_idx + k][2]
            for k in range(min(length, 10))
        ]
        block_digest = hashlib.sha256(
            "\n".join(
                file_norm_lines[first_fp][first_idx + k][1] for k in range(length)
            ).encode("utf-8")
        ).hexdigest()[:16]

        blocks.append(
            DuplicateBlock(
                fingerprint=block_digest,
                line_count=length,
                occurrences=occurrences,
                snippet="\n".join(snippet_lines),
            )
        )

    blocks.sort(key=lambda b: (-b.line_count, -len(b.occurrences)))
    return blocks[:50]


def _build_directory_tree(files: list[FileRecord], max_entries: int = 200) -> list[str]:
    paths = sorted(f.path for f in files)
    if len(paths) <= max_entries:
        return paths
    return paths[:max_entries] + [f"... ({len(paths) - max_entries} additional files omitted)"]


def analyze_repository(
    repo_path: str | Path, config: AnalysisConfig
) -> tuple[RepositoryInventory, dict[str, str]]:
    """Run MODULE A Repository Intelligence on a local directory.

    Returns (RepositoryInventory, text_cache) where text_cache maps relative file paths
    to decoded text contents for downstream analyzers (avoiding duplicate disk reads).
    """
    root = Path(repo_path).expanduser().resolve()
    if not root.exists():
        raise FileNotFoundError(f"Repository path does not exist: {root}")
    if not root.is_dir():
        raise NotADirectoryError(f"Repository path is not a directory: {root}")

    files: list[FileRecord] = []
    text_cache: dict[str, str] = {}
    dependencies: list[DependencyRecord] = []
    parsed_entry_points: list[EntryPoint] = []
    config_files: list[str] = []

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames if not _should_ignore_dir(d, config.ignore_dirs)
        )
        for filename in sorted(filenames):
            abs_path = Path(dirpath) / filename
            if abs_path.is_symlink():
                continue
            rel_path = abs_path.relative_to(root).as_posix()
            try:
                size_bytes = abs_path.stat().st_size
            except OSError:
                continue

            language = _detect_language(abs_path)
            is_test = _is_test_file(rel_path)
            is_cfg = _is_config_file(rel_path)

            if is_cfg:
                config_files.append(rel_path)

            if size_bytes > config.max_file_size_bytes:
                sha = hashlib.sha256(f"OVERSIZED:{rel_path}:{size_bytes}".encode()).hexdigest()
                files.append(
                    FileRecord(
                        path=rel_path,
                        language=language,
                        lines=0,
                        size_bytes=size_bytes,
                        sha256=sha,
                        is_test=is_test,
                        is_config=is_cfg,
                        is_binary=True,
                    )
                )
                continue

            try:
                raw_bytes = abs_path.read_bytes()
            except OSError:
                continue

            sha = hashlib.sha256(raw_bytes).hexdigest()
            is_bin = _is_binary_bytes(raw_bytes)
            line_count = 0
            if not is_bin:
                text = raw_bytes.decode("utf-8", errors="replace")
                text_cache[rel_path] = text
                line_count = text.count("\n") + (1 if text and not text.endswith("\n") else 0)

                # Dependency & build manifest parsing
                if filename == "pyproject.toml":
                    d_list, ep_list = _parse_pyproject_toml(abs_path, rel_path)
                    dependencies.extend(d_list)
                    parsed_entry_points.extend(ep_list)
                elif filename == "package.json":
                    d_list, ep_list = _parse_package_json(abs_path, rel_path)
                    dependencies.extend(d_list)
                    parsed_entry_points.extend(ep_list)
                elif filename.startswith("requirements") and filename.endswith(".txt"):
                    dependencies.extend(_parse_requirements_txt(abs_path, rel_path))
                elif filename == "go.mod":
                    dependencies.extend(_parse_go_mod(abs_path, rel_path))
                elif filename == "Cargo.toml":
                    dependencies.extend(_parse_cargo_toml(abs_path, rel_path))

            files.append(
                FileRecord(
                    path=rel_path,
                    language=language,
                    lines=line_count,
                    size_bytes=size_bytes,
                    sha256=sha,
                    is_test=is_test,
                    is_config=is_cfg,
                    is_binary=is_bin,
                )
            )

    # Deterministic project fingerprint across all inspected files
    fp_hasher = hashlib.sha256()
    for f in sorted(files, key=lambda x: x.path):
        fp_hasher.update(f"{f.path}|{f.size_bytes}|{f.sha256}\n".encode("utf-8"))
    project_fingerprint = fp_hasher.hexdigest()

    # Language breakdown
    lang_agg: dict[str, dict[str, int]] = defaultdict(
        lambda: {"files": 0, "lines": 0, "bytes": 0}
    )
    total_lines = 0
    total_bytes = 0
    total_source_files = 0
    for f in files:
        total_lines += f.lines
        total_bytes += f.size_bytes
        if f.language in SOURCE_CODE_LANGUAGES:
            total_source_files += 1
        lang_agg[f.language]["files"] += 1
        lang_agg[f.language]["lines"] += f.lines
        lang_agg[f.language]["bytes"] += f.size_bytes

    languages = [
        LanguageStat(
            language=lang,
            file_count=stats["files"],
            line_count=stats["lines"],
            byte_count=stats["bytes"],
            percentage=round((stats["lines"] / total_lines * 100.0), 2) if total_lines > 0 else 0.0,
        )
        for lang, stats in sorted(lang_agg.items(), key=lambda kv: (-kv[1]["lines"], kv[0]))
    ]

    frameworks = _detect_frameworks(dependencies, files, text_cache)
    entry_points = _detect_entry_points(files, text_cache, parsed_entry_points)
    missing_docs = _detect_missing_documentation(root, files, text_cache)
    suspicious_files = _detect_suspicious_and_unused_files(files, text_cache, entry_points)
    duplicated_blocks = _detect_duplicated_blocks(
        files, text_cache, min_lines=config.min_duplicate_lines
    )

    inventory = RepositoryInventory(
        repo_path=str(root),
        repo_name=root.name,
        project_fingerprint=project_fingerprint,
        total_files=len(files),
        total_source_files=total_source_files,
        total_lines=total_lines,
        total_bytes=total_bytes,
        languages=languages,
        frameworks=frameworks,
        dependencies=dependencies,
        config_files=sorted(set(config_files)),
        entry_points=entry_points,
        missing_documentation=missing_docs,
        suspicious_or_unused_files=suspicious_files,
        duplicated_blocks=duplicated_blocks,
        directory_tree=_build_directory_tree(files),
        files=files,
    )
    logger.info(
        "Repository inventory complete: %s (%d files, %d lines, fingerprint=%s)",
        root.name,
        len(files),
        total_lines,
        project_fingerprint[:12],
    )
    return inventory, text_cache
