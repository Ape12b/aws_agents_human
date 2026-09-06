import os
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Header, HTTPException, Response, status
from fastapi.middleware.cors import CORSMiddleware

from app.agent.service import AgentCoreIntakeAnalyzer, LocalIntakeAnalyzer, StrandsIntakeAnalyzer
from app.api.schemas import ActorRequest, ClarificationRequest, IntakeRequest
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
    api.add_middleware(
        CORSMiddleware,
        allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000").split(","),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH"],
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

    @api.exception_handler(PlanningError)
    async def planning_handler(_, exception: PlanningError) -> Response:
        return Response(content=str(exception), status_code=422)

    @api.get("/health")
    def health() -> dict:
        return {"status": "ok", "service": "signflow-api"}

    @api.get("/projects", response_model=list[Project])
    def list_projects() -> list[Project]:
        return service.repository.list()

    @api.get("/projects/{project_id}", response_model=Project)
    def get_project(project_id: str) -> Project:
        return service.repository.get(project_id)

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
