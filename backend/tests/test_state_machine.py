import pytest

from app.domain.models import ProjectStatus
from app.domain.state_machine import InvalidProjectTransition, assert_transition


def test_agent_can_prepare_project_for_review() -> None:
    assert_transition(ProjectStatus.DRAFT, ProjectStatus.READY_FOR_REVIEW, "agent")


def test_agent_cannot_approve_project() -> None:
    with pytest.raises(InvalidProjectTransition):
        assert_transition(ProjectStatus.READY_FOR_REVIEW, ProjectStatus.APPROVED, "agent")


def test_human_must_approve_and_release() -> None:
    assert_transition(ProjectStatus.READY_FOR_REVIEW, ProjectStatus.APPROVED, "human")
    assert_transition(ProjectStatus.APPROVED, ProjectStatus.RELEASED, "human")

