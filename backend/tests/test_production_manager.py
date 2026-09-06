import json

import httpx
import pytest

from app.domain.models import Project, SignSpecification
from app.services.production_manager import HttpProductionManager


@pytest.mark.parametrize("quantities", [(100, 20), (20, 100), (7,)])
def test_production_request_counts_every_sign_item(monkeypatch, quantities) -> None:
    items = [SignSpecification(quantity=quantity) for quantity in quantities]
    project = Project(
        name="Quantity regression", source_summary="Approved mixed sign schedule",
        specification=items[0], sign_items=items,
    )
    captured = []

    def respond(request):
        captured.append(json.loads(request.content))
        return httpx.Response(200, json={"accepted": True, "risk": "low"})

    client_class = httpx.Client
    monkeypatch.setattr(
        httpx, "Client",
        lambda **kwargs: client_class(transport=httpx.MockTransport(respond), **kwargs),
    )
    assessment = HttpProductionManager("http://production-manager:8080").assess(project)

    assert assessment.accepted
    assert len(captured) == 1
    assert captured[0]["quantity"] == sum(quantities)
    assert captured[0]["project_id"] == project.id


def test_legacy_single_specification_keeps_production_quantity(monkeypatch) -> None:
    project = Project(
        name="Legacy project", source_summary="Approved single sign schedule",
        specification=SignSpecification(quantity=12),
    )
    captured = []

    def respond(request):
        captured.append(json.loads(request.content))
        return httpx.Response(200, json={"accepted": True, "risk": "low"})

    client_class = httpx.Client
    monkeypatch.setattr(
        httpx, "Client",
        lambda **kwargs: client_class(transport=httpx.MockTransport(respond), **kwargs),
    )
    HttpProductionManager("http://production-manager:8080").assess(project)
    assert captured[0]["quantity"] == 12
