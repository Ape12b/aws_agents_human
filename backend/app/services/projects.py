from datetime import datetime, timezone

from app.agent.service import IntakeAnalyzer
from app.domain.models import AuditEvent, Project, ProjectStatus
from app.domain.state_machine import assert_transition
from app.repositories.projects import ProjectRepository
from app.services.planning import build_canonical_plan
from app.services.production_manager import LocalProductionManager, ProductionManager


class ProjectService:
    def __init__(
        self,
        repository: ProjectRepository,
        analyzer: IntakeAnalyzer,
        production_manager: ProductionManager | None = None,
    ) -> None:
        self.repository = repository
        self.analyzer = analyzer
        self.production_manager = production_manager or LocalProductionManager()

    def create(self, *, source_summary: str, actor_id: str) -> Project:
        extraction = self.analyzer.analyze(source_summary=source_summary)
        status, missing_fields, plan = build_canonical_plan(extraction)
        project = Project(
            name=extraction.project_name,
            customer=extraction.customer,
            source_summary=source_summary,
            specification=extraction.sign_items[0],
            sign_items=extraction.sign_items,
            provenance=extraction.provenance,
            missing_fields=missing_fields,
            plan=plan,
            status=status,
            audit_events=[
                AuditEvent(
                    event="project_draft_created",
                    actor_type="human",
                    actor_id=actor_id,
                ),
                AuditEvent(
                    event="project_analyzed",
                    actor_type="agent",
                    actor_id="signflow_intake",
                    details={"resulting_status": status.value},
                ),
            ],
        )
        return self.repository.save(project)

    def clarify(self, project_id: str, *, clarification: str, actor_id: str) -> Project:
        project = self.repository.get(project_id)
        extraction = self.analyzer.analyze(
            source_summary=project.source_summary,
            current_specifications=project.sign_items,
            clarification=clarification,
        )
        status, missing_fields, plan = build_canonical_plan(extraction)
        assert_transition(project.status, status, "agent")
        project.name = extraction.project_name
        project.customer = extraction.customer
        project.specification = extraction.sign_items[0]
        project.sign_items = extraction.sign_items
        project.provenance = extraction.provenance
        project.missing_fields = missing_fields
        project.plan = plan
        project.status = status
        project.audit_events.extend([
            AuditEvent(
                event="clarification_received",
                actor_type="human",
                actor_id=actor_id,
                details={"clarification": clarification},
            ),
            AuditEvent(
                event="project_reanalyzed",
                actor_type="agent",
                actor_id="signflow_intake",
                details={"resulting_status": status.value},
            ),
        ])
        return self._touch_and_save(project)

    def approve(self, project_id: str, *, actor_id: str) -> Project:
        project = self.repository.get(project_id)
        assert_transition(project.status, ProjectStatus.APPROVED, "human")
        project.audit_events.append(AuditEvent(
            event="project_approved", actor_type="human", actor_id=actor_id,
            details={"approved_version": project.version},
        ))
        project.status = ProjectStatus.APPROVED
        return self._touch_and_save(project)

    def release(self, project_id: str, *, actor_id: str) -> Project:
        project = self.repository.get(project_id)
        assert_transition(project.status, ProjectStatus.RELEASED, "human")
        project.status = ProjectStatus.RELEASED
        project.audit_events.append(AuditEvent(
            event="project_released", actor_type="human", actor_id=actor_id
        ))
        return self._touch_and_save(project)

    def production_check(self, project_id: str) -> Project:
        project = self.repository.get(project_id)
        assessment = self.production_manager.assess(project)
        project.plan.production_assessment = assessment
        target = ProjectStatus.IN_PRODUCTION if assessment.accepted else ProjectStatus.BLOCKED
        assert_transition(project.status, target, "system")
        project.status = target
        project.audit_events.append(AuditEvent(
            event="production_check_completed",
            actor_type="system",
            actor_id="production_manager",
            details={
                "resulting_status": target.value,
                "inventory_issue_count": len(project.plan.inventory_issues),
                "risk": assessment.risk,
                "method": assessment.method,
            },
        ))
        return self._touch_and_save(project)

    def _touch_and_save(self, project: Project) -> Project:
        project.version += 1
        project.updated_at = datetime.now(timezone.utc)
        return self.repository.save(project)
