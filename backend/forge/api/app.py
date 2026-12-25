"""FastAPI application serving PROJECT FORGE REST API and built React dashboard."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from forge import __app_name__, __version__
from forge.config import AnalysisConfig, AppSettings, ManualBaselineConfig
from forge.engine.orchestrator import ForgeOrchestrator
from forge.logging_config import configure_logging, get_logger
from forge.models import RunComparison, RunRecord, RunSummary
from forge.reporting.exporter import export_run_csv, export_run_json
from forge.storage.sqlite_store import ForgeStore

logger = get_logger("api")


class StartRunRequest(BaseModel):
    repo_path: str = Field(..., min_length=1, description="Absolute or user-relative path to local repository.")
    config: AnalysisConfig | None = None


class ExecuteTestsRequest(BaseModel):
    user_confirmed_test_execution: bool = Field(
        default=False,
        description="Must be explicitly set to true after acknowledging execution of repository code.",
    )
    selected_node_ids: list[str] = Field(default_factory=list)
    timeout_seconds: int | None = Field(default=None, ge=5, le=900)
    create_new_run: bool = False


class ReproduceRunRequest(BaseModel):
    override_confirm_tests: bool | None = None


class UpdateBaselineRequest(BaseModel):
    manual_baseline: ManualBaselineConfig
    save_as_default: bool = True


def _detect_preset_repositories() -> list[dict[str, str]]:
    """Detect local sample/self repositories if present on disk."""
    presets: list[dict[str, str]] = []
    # Project root is 3 levels above backend/forge/api/app.py
    forge_root = Path(__file__).resolve().parents[3]
    val_fixture = forge_root / "validation_fixture"
    if val_fixture.is_dir():
        presets.append(
            {
                "name": "Validation Fixture Repository",
                "path": str(val_fixture),
                "description": "Independent test fixture with planted syntax, import, duplication, security, and test cases.",
            }
        )
    if (forge_root / "backend" / "forge").is_dir():
        presets.append(
            {
                "name": "PROJECT FORGE (Self-Analysis)",
                "path": str(forge_root),
                "description": "Analyze PROJECT FORGE's own repository source code.",
            }
        )
    return presets


def create_app(
    settings: AppSettings | None = None,
    frontend_dist_dir: Path | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application."""
    cfg = settings or AppSettings()
    configure_logging(level=cfg.log_level)

    store = ForgeStore(cfg.resolved_db_path())
    orchestrator = ForgeOrchestrator(store)

    app = FastAPI(
        title=__app_name__,
        version=__version__,
        description="Local-first autonomous software engineering analysis, diagnostics, security, testing, and reproducibility platform.",
    )

    allowed_origins = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        f"http://localhost:{cfg.port}",
        f"http://127.0.0.1:{cfg.port}",
        "http://localhost:8765",
        "http://127.0.0.1:8765",
    ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    app.state.store = store
    app.state.orchestrator = orchestrator
    app.state.settings = cfg

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "app": __app_name__,
            "version": __version__,
            "db_path": str(store.db_path),
            "stats": store.get_aggregate_stats(),
            "presets": _detect_preset_repositories(),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    @app.get("/api/filesystem/browse")
    def browse_filesystem(
        path: str | None = Query(default=None, description="Directory path to list"),
    ) -> dict[str, Any]:
        target = Path(path).expanduser().resolve() if path else Path.home().resolve()
        if not target.exists():
            raise HTTPException(status_code=404, detail=f"Directory does not exist: {target}")
        if not target.is_dir():
            raise HTTPException(status_code=400, detail=f"Path is not a directory: {target}")

        entries: list[dict[str, Any]] = []
        try:
            for item in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
                if item.name.startswith(".") and item.name not in {".git"}:
                    continue
                if item.is_dir() and not item.is_symlink():
                    is_repo_hint = any(
                        (item / marker).exists()
                        for marker in (
                            ".git",
                            "pyproject.toml",
                            "package.json",
                            "requirements.txt",
                            "go.mod",
                            "Cargo.toml",
                        )
                    )
                    entries.append(
                        {
                            "name": item.name,
                            "path": str(item),
                            "is_dir": True,
                            "is_repo_hint": is_repo_hint,
                        }
                    )
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=f"Permission denied reading {target}") from exc

        parent = str(target.parent) if target.parent != target else None
        return {
            "current_path": str(target),
            "parent_path": parent,
            "directories": entries[:200],
        }

    @app.get("/api/settings/baseline", response_model=ManualBaselineConfig)
    def get_baseline() -> ManualBaselineConfig:
        return store.get_baseline_config()

    @app.put("/api/settings/baseline", response_model=ManualBaselineConfig)
    def save_baseline(baseline: ManualBaselineConfig) -> ManualBaselineConfig:
        store.save_baseline_config(baseline, datetime.now(timezone.utc).isoformat())
        return baseline

    @app.post("/api/runs", response_model=RunRecord)
    def start_run(request: StartRunRequest) -> RunRecord:
        try:
            run_config = request.config
            if run_config is None:
                run_config = AnalysisConfig(manual_baseline=store.get_baseline_config())
            return orchestrator.execute_analysis(request.repo_path, config=run_config)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except NotADirectoryError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            logger.exception("Analysis failed for %s", request.repo_path)
            raise HTTPException(status_code=500, detail=f"Analysis failed: {exc}") from exc

    @app.get("/api/runs", response_model=list[RunSummary])
    def list_runs(
        repo_path: str | None = Query(default=None),
        limit: int = Query(default=100, ge=1, le=500),
    ) -> list[RunSummary]:
        return store.list_runs(repo_path=repo_path, limit=limit)

    @app.get("/api/runs/{run_id}", response_model=RunRecord)
    def get_run(run_id: str) -> RunRecord:
        run = store.get_run(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")
        return run

    @app.delete("/api/runs/{run_id}")
    def delete_run(run_id: str) -> dict[str, Any]:
        deleted = store.delete_run(run_id)
        if not deleted:
            raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")
        return {"deleted": True, "run_id": run_id}

    @app.post("/api/runs/{run_id}/tests", response_model=RunRecord)
    def execute_run_tests(run_id: str, request: ExecuteTestsRequest) -> RunRecord:
        if not request.user_confirmed_test_execution:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Explicit user confirmation required: executing repository tests runs local repository code. "
                    "Set `user_confirmed_test_execution: true` to confirm execution."
                ),
            )
        try:
            return orchestrator.execute_tests_for_run(
                run_id,
                user_confirmed=request.user_confirmed_test_execution,
                selected_node_ids=request.selected_node_ids,
                timeout_seconds=request.timeout_seconds,
                create_new_run=request.create_new_run,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except Exception as exc:
            logger.exception("Test execution failed for run %s", run_id)
            raise HTTPException(status_code=500, detail=f"Test execution error: {exc}") from exc

    @app.post("/api/runs/{run_id}/reproduce", response_model=RunRecord)
    def reproduce_run(run_id: str, request: ReproduceRunRequest | None = None) -> RunRecord:
        try:
            override = request.override_confirm_tests if request else None
            return orchestrator.reproduce_run(run_id, override_confirm_tests=override)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except Exception as exc:
            logger.exception("Reproduce failed for run %s", run_id)
            raise HTTPException(status_code=500, detail=f"Reproduce error: {exc}") from exc

    @app.put("/api/runs/{run_id}/baseline", response_model=RunRecord)
    def update_run_baseline(run_id: str, request: UpdateBaselineRequest) -> RunRecord:
        try:
            return orchestrator.update_run_baseline(
                run_id,
                request.manual_baseline,
                save_as_default=request.save_as_default,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/runs/{run_id}/reports/{filename}")
    def get_report(
        run_id: str,
        filename: str,
        download: bool = Query(default=False),
    ) -> Response:
        run = store.get_run(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")
        report = run.reports.get(filename)
        if report is None:
            raise HTTPException(status_code=404, detail=f"Report not found: {filename}")
        headers = {}
        if download:
            headers["Content-Disposition"] = f'attachment; filename="{filename}"'
        return PlainTextResponse(content=report.content, media_type="text/markdown", headers=headers)

    @app.get("/api/runs/{run_id}/export/json")
    def export_json_endpoint(run_id: str) -> Response:
        run = store.get_run(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")
        payload = export_run_json(run)
        return Response(
            content=payload,
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{run_id}.json"'},
        )

    @app.get("/api/runs/{run_id}/export/sarif")
    def export_sarif_endpoint(run_id: str) -> Response:
        run = store.get_run(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")
        from forge.reporting.exporter import export_run_sarif

        payload = export_run_sarif(run)
        return Response(
            content=payload,
            media_type="application/sarif+json",
            headers={"Content-Disposition": f'attachment; filename="{run_id}.sarif"'},
        )

    @app.get("/api/runs/{run_id}/export/html")
    def export_html_endpoint(run_id: str, download: bool = Query(default=False)) -> Response:
        run = store.get_run(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")
        from forge.reporting.html_report import export_run_html

        html_doc = export_run_html(run)
        headers = (
            {"Content-Disposition": f'attachment; filename="{run_id}_report.html"'}
            if download
            else {}
        )
        return Response(content=html_doc, media_type="text/html; charset=utf-8", headers=headers)

    @app.get("/api/runs/{run_id}/export/csv")
    def export_csv_endpoint(
        run_id: str,
        dataset: str = Query(
            default="diagnostics",
            description="Dataset to export: diagnostics, security, tests, inventory, operations",
        ),
    ) -> Response:
        run = store.get_run(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")
        try:
            csv_text = export_run_csv(run, dataset=dataset)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return Response(
            content=csv_text,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{run_id}_{dataset}.csv"'},
        )

    @app.get("/api/runs/{run_id}/badge.svg")
    def run_badge_svg(run_id: str) -> Response:
        run = store.get_run(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")
        from forge.metrics.health_score import render_health_badge_svg

        svg = render_health_badge_svg(run.health_score)
        return Response(content=svg, media_type="image/svg+xml")

    @app.get("/api/compare", response_model=RunComparison)
    def compare_runs_endpoint(
        base_run_id: str = Query(..., min_length=1),
        target_run_id: str = Query(..., min_length=1),
    ) -> RunComparison:
        try:
            return orchestrator.compare_runs(base_run_id, target_run_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/compare/markdown")
    def compare_runs_markdown_endpoint(
        base_run_id: str = Query(..., min_length=1),
        target_run_id: str = Query(..., min_length=1),
    ) -> Response:
        from forge.reporting.exporter import format_comparison_markdown

        try:
            cmp = orchestrator.compare_runs(base_run_id, target_run_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return PlainTextResponse(content=format_comparison_markdown(cmp), media_type="text/markdown")

    @app.get("/api/advisories")
    def list_advisories_endpoint(ecosystem: str | None = Query(default=None)) -> dict[str, Any]:
        from forge.analyzers.security import LOCAL_VULN_ADVISORIES

        custom = store.list_advisories(ecosystem=ecosystem)
        builtin_count = sum(
            len(v) for (eco, _), v in LOCAL_VULN_ADVISORIES.items() if not ecosystem or eco == ecosystem.lower()
        )
        return {
            "builtin_count": builtin_count,
            "custom_count": len(custom),
            "custom_advisories": [a.model_dump(mode="json") for a in custom],
        }

    @app.post("/api/advisories/import")
    def import_advisories_endpoint(payload: dict[str, Any] | list[Any]) -> dict[str, Any]:
        from forge.analyzers.security import parse_osv_json_payload

        records = parse_osv_json_payload(payload)
        if not records:
            raise HTTPException(
                status_code=400,
                detail="No valid OSV advisory entries with fixed versions found in JSON payload.",
            )
        count = store.upsert_advisories(records, datetime.now(timezone.utc).isoformat())
        return {"imported": count, "advisories": [r.model_dump(mode="json") for r in records]}

    @app.delete("/api/advisories")
    def clear_advisories_endpoint() -> dict[str, Any]:
        deleted = store.clear_advisories()
        return {"deleted": deleted}

    # Serve built React SPA if present
    dist_dir = frontend_dist_dir or (Path(__file__).resolve().parents[3] / "frontend" / "dist")
    if dist_dir.is_dir() and (dist_dir / "index.html").is_file():
        assets_dir = dist_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}")
        def serve_spa(full_path: str) -> FileResponse:
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="API route not found")
            candidate = (dist_dir / full_path).resolve()
            if (
                full_path
                and candidate.is_file()
                and candidate.is_relative_to(dist_dir.resolve())
            ):
                return FileResponse(str(candidate))
            return FileResponse(str(dist_dir / "index.html"))

    return app
