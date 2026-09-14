import logging
import os
from datetime import datetime, timezone
from time import perf_counter
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Header, HTTPException, Response, status
from fastapi.middleware.cors import CORSMiddleware

from app.agent.service import AgentCoreIntakeAnalyzer, IntakeUnavailable, LocalIntakeAnalyzer, StrandsIntakeAnalyzer
from app.api.schemas import ActorRequest, ClarificationRequest, IntakeRequest, SheetRequest, VersionRequest, DeleteProjectRequest
from app.domain.models import Project
from app.domain.state_machine import InvalidProjectTransition
from app.repositories.dynamodb import DynamoDBProjectRepository
from app.repositories.projects import (
    ConcurrentProjectUpdate,
    ProjectNotFound,
    ProjectRepository,
    SQLiteProjectRepository,
)
from app.services.planning import PlanningError
from app.services.projects import ProjectService
from app.services.production_manager import HttpProductionManager


def create_app(project_service: ProjectService | None = None) -> FastAPI:
    if project_service is None:
        runtime_arn = os.getenv("AGENT_RUNTIME_ARN")
        analyzer_mode = os.getenv(
            "ANALYZER_MODE", "local" if os.getenv("APP_ENV") == "local" else "aws"
        )
        if analyzer_mode == "local":
            analyzer = LocalIntakeAnalyzer()
        elif analyzer_mode == "bedrock":
            analyzer = StrandsIntakeAnalyzer()
        elif runtime_arn:
            analyzer = AgentCoreIntakeAnalyzer(runtime_arn, os.getenv("AWS_REGION"))
        else:
            analyzer = StrandsIntakeAnalyzer()
        repository: ProjectRepository
        if os.getenv("DATABASE_BACKEND", "sqlite") == "dynamodb":
            table_name = os.environ["DYNAMODB_TABLE"]
            repository = DynamoDBProjectRepository(table_name, os.getenv("AWS_REGION"))
        else:
            repository = SQLiteProjectRepository(os.getenv("SQLITE_PATH", "/data/signflow.db"))
        service = ProjectService(
            repository=repository,
            analyzer=analyzer,
            production_manager=HttpProductionManager(
                os.getenv("PRODUCTION_MANAGER_URL", "http://production-manager:8080")
            ),
        )
    else:
        service = project_service

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield

    api = FastAPI(title="SignFlow API", version="0.1.0", lifespan=lifespan)

    demo_cutoff = os.getenv("DEMO_EXPIRES_AT")
    demo_expiry = datetime.fromisoformat(demo_cutoff.replace("Z", "+00:00")) if demo_cutoff else None
    if demo_expiry is not None and demo_expiry.tzinfo is None:
        raise ValueError("DEMO_EXPIRES_AT must include a timezone")

    @api.middleware("http")
    async def enforce_demo_expiry(request, call_next):
        if (demo_expiry is not None and request.url.path != "/health"
                and datetime.now(timezone.utc) >= demo_expiry):
            return Response("This reviewer demo has expired.", status_code=410,
                            headers={"Cache-Control": "no-store"})
        response = await call_next(request)
        if demo_expiry is not None:
            response.headers["Cache-Control"] = "no-store"
        return response

    @api.middleware("http")
    async def log_request_duration(request, call_next):
        started = perf_counter()
        try:
            return await call_next(request)
        finally:
            if request.method == "POST":
                logging.getLogger("uvicorn.error").info(
                    "api_request method=%s path=%s elapsed_seconds=%.3f",
                    request.method, request.url.path, perf_counter() - started,
                )

    api.add_middleware(
        CORSMiddleware,
        allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000").split(","),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["*"],
    )

    def actor_id(header_value: str | None) -> str:
        return header_value or "demo-estimator"

    @api.exception_handler(ProjectNotFound)
    async def not_found_handler(_, exception: ProjectNotFound) -> Response:
        return Response(content=f"Project {exception.args[0]} not found", status_code=404)

    @api.exception_handler(InvalidProjectTransition)
    async def transition_handler(_, exception: InvalidProjectTransition) -> Response:
        return Response(content=str(exception), status_code=409)

    @api.exception_handler(ConcurrentProjectUpdate)
    async def concurrent_update_handler(_, exception: ConcurrentProjectUpdate) -> Response:
        return Response(
            content=f"Project {exception.args[0]} was updated by another request; reload and retry",
            status_code=409,
        )

    @api.exception_handler(IntakeUnavailable)
    async def intake_unavailable_handler(_, exception: IntakeUnavailable) -> Response:
        logging.getLogger(__name__).error("Intake inference failed", exc_info=exception)
        return Response(
            content="The AI service could not complete this request. Your saved project has not changed. Please retry.",
            status_code=503,
            media_type="text/plain",
        )

    @api.exception_handler(PlanningError)
    async def planning_handler(_, exception: PlanningError) -> Response:
        return Response(content=str(exception), status_code=422)

    @api.get("/health")
    def health() -> dict:
        return {"status": "ok", "service": "signflow-api"}

    @api.get("/projects", response_model=list[Project])
    def list_projects(include_archived: bool = False) -> list[Project]:
        return [p for p in service.repository.list() if include_archived or p.archived_at is None]

    @api.get("/projects/{project_id}", response_model=Project)
    def get_project(project_id: str) -> Project:
        project = service.repository.get(project_id)
        from app.services.gauging import normalize_rows, conflicts
        normalize_rows(project.sign_items)
        project.specification = project.sign_items[0]
        project.material_conflicts = conflicts(project.sign_items, project.material_approvals)
        return project

    @api.post("/projects/intake", response_model=Project, status_code=status.HTTP_201_CREATED)
    def create_project(
        request: IntakeRequest,
        x_actor_id: str | None = Header(default=None),
    ) -> Project:
        return service.create(source_summary=request.source_summary, actor_id=actor_id(x_actor_id))

    @api.post("/projects/{project_id}/clarifications", response_model=Project)
    def clarify_project(
        project_id: str,
        request: ClarificationRequest,
        x_actor_id: str | None = Header(default=None),
    ) -> Project:
        return service.clarify(
            project_id, clarification=request.clarification, actor_id=actor_id(x_actor_id)
        )

    @api.get("/materials")
    def material_options():
        from app.tools.catalog import load_catalog
        return load_catalog("materials.json")

    @api.patch("/projects/{project_id}/sheet", response_model=Project)
    def save_sheet(project_id: str, request: SheetRequest, x_actor_id: str | None = Header(default=None)):
        return service.update_sheet(project_id, **request.model_dump(exclude={"sign_items"}),
            sign_items=request.sign_items, actor_id=actor_id(x_actor_id))

    @api.post("/projects/{project_id}/gauge", response_model=Project)
    def gauge_sheet(project_id: str, request: VersionRequest, x_actor_id: str | None = Header(default=None)):
        return service.gauge_material(project_id, version=request.version, actor_id=actor_id(x_actor_id))

    @api.post("/projects/{project_id}/stock-research", response_model=Project)
    def research_stock(project_id: str, request: VersionRequest, x_actor_id: str | None = Header(default=None)):
        return service.research_stock(project_id, version=request.version, actor_id=actor_id(x_actor_id))

    @api.post("/projects/{project_id}/archive", response_model=Project)
    def archive_project(project_id: str, request: VersionRequest, x_actor_id: str | None = Header(default=None)):
        return service.set_archived(project_id, version=request.version, archived=True, actor_id=actor_id(x_actor_id))

    @api.post("/projects/{project_id}/restore", response_model=Project)
    def restore_project(project_id: str, request: VersionRequest, x_actor_id: str | None = Header(default=None)):
        return service.set_archived(project_id, version=request.version, archived=False, actor_id=actor_id(x_actor_id))

    @api.delete("/projects/{project_id}", status_code=204)
    def delete_project(project_id: str, request: DeleteProjectRequest):
        service.delete_project(project_id, **request.model_dump())
        return Response(status_code=204)

    @api.post("/projects/{project_id}/approve", response_model=Project)
    def approve_project(
        project_id: str,
        request: ActorRequest,
    ) -> Project:
        return service.approve(project_id, actor_id=request.actor_id)

    @api.post("/projects/{project_id}/release", response_model=Project)
    def release_project(project_id: str, request: ActorRequest) -> Project:
        return service.release(project_id, actor_id=request.actor_id)

    @api.post("/projects/{project_id}/production-check", response_model=Project)
    def production_check(project_id: str) -> Project:
        return service.production_check(project_id)

    return api


app = create_app()
