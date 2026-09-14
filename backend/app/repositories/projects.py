import sqlite3
from pathlib import Path
from typing import Protocol

from app.domain.models import Project


class ProjectNotFound(KeyError):
    pass


class ConcurrentProjectUpdate(RuntimeError):
    pass


class ProjectRepository(Protocol):
    def save(self, project: Project) -> Project: ...

    def get(self, project_id: str) -> Project: ...

    def list(self) -> list[Project]: ...

    def delete(self, project_id: str, version: int) -> None: ...


class SQLiteProjectRepository:
    """Small local adapter with the same document boundary intended for DynamoDB."""

    def __init__(self, database_path: str) -> None:
        self.database_path = database_path
        Path(database_path).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY,
                    document TEXT NOT NULL,
                    status TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

    def save(self, project: Project) -> Project:
        document = project.model_dump_json()
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            if project.version > 1 and not connection.execute("SELECT 1 FROM projects WHERE id = ?", (project.id,)).fetchone():
                raise ConcurrentProjectUpdate(project.id)
            cursor = connection.execute(
                """
                INSERT INTO projects (id, document, status, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    document = excluded.document,
                    status = excluded.status,
                    updated_at = excluded.updated_at
                WHERE CAST(json_extract(projects.document, '$.version') AS INTEGER) = CAST(json_extract(excluded.document, '$.version') AS INTEGER) - 1
                """,
                (project.id, document, project.status.value, project.updated_at.isoformat()),
            )
            if cursor.rowcount != 1:
                raise ConcurrentProjectUpdate(project.id)
        return project

    def get(self, project_id: str) -> Project:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT document FROM projects WHERE id = ?", (project_id,)
            ).fetchone()
        if row is None:
            raise ProjectNotFound(project_id)
        return Project.model_validate_json(row["document"])

    def list(self) -> list[Project]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT document FROM projects ORDER BY updated_at DESC"
            ).fetchall()
        return [Project.model_validate_json(row["document"]) for row in rows]


    def delete(self, project_id: str, version: int) -> None:
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM projects WHERE id = ? AND CAST(json_extract(document, '$.version') AS INTEGER) = ?",
                (project_id, version),
            )
            if cursor.rowcount != 1:
                raise ConcurrentProjectUpdate(project_id)
