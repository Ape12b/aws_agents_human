from __future__ import annotations

from dataclasses import dataclass

from app.domain.models import ProjectStatus


class InvalidProjectTransition(ValueError):
    """Raised when an actor attempts a forbidden lifecycle transition."""


@dataclass(frozen=True)
class TransitionRule:
    target: ProjectStatus
    allowed_actors: frozenset[str]


TRANSITIONS: dict[ProjectStatus, tuple[TransitionRule, ...]] = {
    ProjectStatus.DRAFT: (
        TransitionRule(ProjectStatus.NEEDS_INFORMATION, frozenset({"agent", "system"})),
        TransitionRule(ProjectStatus.READY_FOR_REVIEW, frozenset({"agent", "system"})),
    ),
    ProjectStatus.NEEDS_INFORMATION: (
        TransitionRule(ProjectStatus.NEEDS_INFORMATION, frozenset({"agent", "system"})),
        TransitionRule(ProjectStatus.READY_FOR_REVIEW, frozenset({"agent", "system"})),
    ),
    ProjectStatus.READY_FOR_REVIEW: (
        TransitionRule(ProjectStatus.NEEDS_INFORMATION, frozenset({"agent", "system"})),
        TransitionRule(ProjectStatus.READY_FOR_REVIEW, frozenset({"agent", "system"})),
        TransitionRule(ProjectStatus.APPROVED, frozenset({"human"})),
    ),
    ProjectStatus.APPROVED: (
        TransitionRule(ProjectStatus.RELEASED, frozenset({"human"})),
    ),
    ProjectStatus.RELEASED: (
        TransitionRule(ProjectStatus.IN_PRODUCTION, frozenset({"system"})),
        TransitionRule(ProjectStatus.BLOCKED, frozenset({"system"})),
    ),
    ProjectStatus.BLOCKED: (
        TransitionRule(ProjectStatus.IN_PRODUCTION, frozenset({"human", "system"})),
    ),
    ProjectStatus.IN_PRODUCTION: (
        TransitionRule(ProjectStatus.BLOCKED, frozenset({"system"})),
        TransitionRule(ProjectStatus.COMPLETE, frozenset({"human", "system"})),
    ),
    ProjectStatus.COMPLETE: (),
}


def assert_transition(current: ProjectStatus, target: ProjectStatus, actor_type: str) -> None:
    for rule in TRANSITIONS[current]:
        if rule.target == target and actor_type in rule.allowed_actors:
            return
    raise InvalidProjectTransition(
        f"{actor_type!r} cannot transition a project from {current.value!r} to {target.value!r}"
    )

