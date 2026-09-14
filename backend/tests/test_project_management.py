import pytest
from botocore.exceptions import ClientError
from fastapi.testclient import TestClient
from app.agent.service import LocalIntakeAnalyzer
from app.main import create_app
from app.services.projects import ProjectService
from app.repositories.projects import SQLiteProjectRepository, ConcurrentProjectUpdate, ProjectNotFound
from app.repositories.dynamodb import DynamoDBProjectRepository


@pytest.fixture
def setup(tmp_path):
    repo = SQLiteProjectRepository(str(tmp_path / "management.db"))
    client = TestClient(create_app(ProjectService(repo, LocalIntakeAnalyzer())))
    p = client.post("/projects/intake", json={"source_summary": "Project: Management test\n2 room identification signs, 8 x 10 inches, non-glare acrylic."}).json()
    return client, repo, p


def test_archive_restore_preserves_data_and_excludes_default_list(setup):
    client, repo, p = setup
    archived = client.post(f"/projects/{p['id']}/archive", json={"version":p["version"]})
    assert archived.status_code == 200
    a = archived.json()
    assert a["archived_at"] and a["status"] == p["status"]
    assert a["sign_items"] == p["sign_items"] and a["plan"] == p["plan"]
    assert client.get("/projects").json() == []
    assert len(client.get("/projects?include_archived=true").json()) == 1
    assert client.get(f"/projects/{p['id']}").status_code == 200
    restored = client.post(f"/projects/{p['id']}/restore", json={"version":a["version"]}).json()
    assert restored["archived_at"] is None
    assert restored["status"] == p["status"]
    assert len(client.get("/projects").json()) == 1
    assert [e["event"] for e in restored["audit_events"]][-2:] == ["project_archived", "project_restored"]


def test_archived_project_is_read_only(setup):
    client, repo, p = setup
    a = client.post(f"/projects/{p['id']}/archive", json={"version":p["version"]}).json()
    for action, body in [("gauge", {"version":a["version"]}), ("clarifications", {"clarification":"Use painted drywall"}), ("approve", {}), ("release", {}), ("production-check", {})]:
        response = client.post(f"/projects/{p['id']}/{action}", json=body)
        assert response.status_code == 409, (action, response.text)
        assert "Restore" in response.text
    assert client.patch(f"/projects/{p['id']}/sheet", json={"version":a["version"],"sign_items":a["sign_items"]}).status_code == 409
    assert repo.get(p["id"]).version == a["version"]


def test_delete_requires_name_and_current_version_and_removes_document(setup):
    client, repo, p = setup
    path = f"/projects/{p['id']}"
    assert client.request("DELETE", path, json={"version":p["version"], "confirmation_name":"wrong"}).status_code == 422
    assert repo.get(p["id"])
    a = client.post(path + "/archive", json={"version":p["version"]}).json()
    assert client.request("DELETE", path, json={"version":p["version"], "confirmation_name":p["name"]}).status_code == 409
    assert client.request("DELETE", path, json={"version":a["version"], "confirmation_name":p["name"]}).status_code == 204
    assert client.get(path).status_code == 404
    assert client.get("/projects?include_archived=true").json() == []


def test_stale_archive_and_restore_rejected(setup):
    client, repo, p = setup
    client.post(f"/projects/{p['id']}/archive", json={"version":p["version"]})
    for action in ("archive", "restore"):
        assert client.post(f"/projects/{p['id']}/{action}", json={"version":p["version"]}).status_code == 409


def test_sqlite_delete_cannot_be_undone_by_inflight_save(setup):
    _, repo, p = setup
    stale = repo.get(p["id"])
    with pytest.raises(ConcurrentProjectUpdate): repo.delete(stale.id, stale.version+1)
    repo.delete(stale.id, stale.version)
    stale.version += 1
    with pytest.raises(ConcurrentProjectUpdate): repo.save(stale)
    with pytest.raises(ProjectNotFound): repo.get(stale.id)


def test_dynamodb_delete_is_conditional_and_update_cannot_recreate(setup):
    _, local, p = setup
    calls = []
    class Table:
        def put_item(self, **kwargs): calls.append(kwargs)
        def delete_item(self, **kwargs):
            calls.append(kwargs)
            raise ClientError({"Error":{"Code":"ConditionalCheckFailedException"}}, "DeleteItem")
    class Dynamo:
        def Table(self, name): return Table()
    repo = DynamoDBProjectRepository("test", dynamodb_resource=Dynamo())
    record = local.get(p["id"])
    repo.save(record)
    assert calls[-1]["ConditionExpression"] == "attribute_not_exists(project_id)"
    record.version += 1
    repo.save(record)
    assert calls[-1]["ConditionExpression"] == "#version = :previous_version"
    with pytest.raises(ConcurrentProjectUpdate): repo.delete(record.id, record.version)
    assert calls[-1]["ExpressionAttributeValues"] == {":version": record.version}
