"""Exhaustive role and lifecycle contract for material planning."""
import itertools
import unittest

from app.domain.models import ProjectStatus
from app.domain.state_machine import InvalidProjectTransition, assert_transition


class TransitionContractTests(unittest.TestCase):
    def test_transition_matrix(self):
        # Explicit business rule oracle, independent of the implementation mapping.
        allowed = {
            ("draft", "needs_information"): {"agent", "system"},
            ("draft", "ready_for_review"): {"agent", "system"},
            ("needs_information", "needs_information"): {"agent", "system"},
            ("needs_information", "ready_for_review"): {"agent", "system"},
            ("ready_for_review", "needs_information"): {"agent", "system"},
            ("ready_for_review", "ready_for_review"): {"agent", "system"},
            ("ready_for_review", "approved"): {"human"},
            ("approved", "released"): {"human"},
            ("released", "in_production"): {"system"},
            ("released", "blocked"): {"system"},
            ("blocked", "in_production"): {"human", "system"},
            ("in_production", "blocked"): {"system"},
            ("in_production", "complete"): {"human", "system"},
        }
        for current, target, actor in itertools.product(
            ProjectStatus, ProjectStatus, ("human", "agent", "system", "unknown")
        ):
            with self.subTest(current=current, target=target, actor=actor):
                if actor in allowed.get((current.value, target.value), set()):
                    assert_transition(current, target, actor)
                else:
                    with self.assertRaises(InvalidProjectTransition):
                        assert_transition(current, target, actor)
