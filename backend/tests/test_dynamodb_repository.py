from datetime import datetime, timezone

from app.domain.models import Project, SignSpecification
from app.repositories.dynamodb import DynamoDBProjectRepository


class FakeTable:
    def __init__(self) -> None:
        self.items: dict[str, dict] = {}

    def put_item(self, *, Item, **_) -> None:
        self.items[Item["project_id"]] = Item

    def get_item(self, *, Key, **_) -> dict:
        item = self.items.get(Key["project_id"])
        return {"Item": item} if item else {}

    def scan(self, **_) -> dict:
        return {"Items": list(self.items.values())}


class FakeDynamoDB:
    def __init__(self) -> None:
        self.table = FakeTable()

    def Table(self, _) -> FakeTable:
        return self.table


def project(name: str, updated_at: datetime) -> Project:
    return Project(
        name=name,
        source_summary="Estimator approved summary with enough detail for storage.",
        specification=SignSpecification(),
        updated_at=updated_at,
    )


def test_dynamodb_repository_round_trip_and_ordering() -> None:
    dynamodb = FakeDynamoDB()
    repository = DynamoDBProjectRepository("projects", dynamodb_resource=dynamodb)
    older = project("Older", datetime(2026, 1, 1, tzinfo=timezone.utc))
    newer = project("Newer", datetime(2026, 2, 1, tzinfo=timezone.utc))

    repository.save(older)
    repository.save(newer)

    assert repository.get(older.id).name == "Older"
    assert [item.name for item in repository.list()] == ["Newer", "Older"]
