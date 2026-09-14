from datetime import datetime, timezone

from app.agent.service import IntakeAnalyzer
from app.domain.models import AuditEvent, Project, ProjectStatus, ProductionPlan
from app.domain.state_machine import assert_transition
from app.repositories.projects import ProjectRepository, ConcurrentProjectUpdate
from app.services.planning import build_canonical_plan, _scoped_missing, PlanningError
from app.services.gauging import normalize_rows, conflicts, material_signature, gauge, materials
from app.agent.stock_research import StockResearchAgent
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
        normalize_rows(extraction.sign_items)
        for item in extraction.sign_items:
            item.requested_thickness_in = item.thickness_in
            item.custom_stock_width_in = item.custom_stock_height_in = item.custom_stock_source = None
        status, missing_fields, plan = ProjectStatus.DRAFT, _scoped_missing(extraction.sign_items), ProductionPlan()
        project = Project(
            name=extraction.project_name,
            customer=extraction.customer,
            source_summary=source_summary,
            specification=extraction.sign_items[0],
            sign_items=extraction.sign_items,
            provenance=extraction.provenance,
            material_conflicts=conflicts(extraction.sign_items, {}),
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
        normalize_rows(project.sign_items)
        self._editable(project)
        extraction = self.analyzer.analyze(
            source_summary=project.source_summary,
            current_specifications=project.sign_items,
            clarification=clarification,
        )
        if len(extraction.sign_items) != len(project.sign_items):
            raise PlanningError("The clarification changed the number of rows. Use the editable sheet to preserve the saved schedule.")
        for item, previous_item in zip(extraction.sign_items, project.sign_items):
            item.line_item_id = previous_item.line_item_id
        normalize_rows(extraction.sign_items)
        previous = {item.line_item_id: item for item in project.sign_items}
        for item in extraction.sign_items:
            if item.line_item_id in previous:
                original = previous[item.line_item_id]
                item.requested_material = original.requested_material
                item.requested_thickness_in = original.requested_thickness_in
                for field in ("custom_stock_width_in", "custom_stock_height_in", "custom_stock_source"):
                    setattr(item, field, getattr(original, field) if item.panel_material_id == original.panel_material_id else None)
        status, missing_fields, plan = ProjectStatus.DRAFT, _scoped_missing(extraction.sign_items), ProductionPlan()
        project.workflow_stage = "sheet"
        project.gauging_issues = {}
        project.stock_research = {}
        project.material_conflicts = conflicts(extraction.sign_items, project.material_approvals)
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

    @staticmethod
    def _active(project):
        if project.archived_at is not None:
            from app.domain.state_machine import InvalidProjectTransition
            raise InvalidProjectTransition("Restore the archived project before making changes")

    @staticmethod
    def _editable(project):
        ProjectService._active(project)
        if project.status not in {ProjectStatus.DRAFT, ProjectStatus.NEEDS_INFORMATION, ProjectStatus.READY_FOR_REVIEW}:
            from app.domain.state_machine import InvalidProjectTransition
            raise InvalidProjectTransition("Approved or released projects cannot be edited")

    def update_sheet(self, project_id, *, version, sign_items, approve_material_changes, actor_id):
        project = self.repository.get(project_id)
        normalize_rows(project.sign_items)
        self._editable(project)
        if version != project.version:
            raise ConcurrentProjectUpdate(project_id)
        try:
            normalize_rows(sign_items)
        except ValueError as error:
            raise PlanningError(str(error)) from error
        previous = {item.line_item_id: item for item in project.sign_items}
        if set(previous) != {item.line_item_id for item in sign_items}:
            raise PlanningError("Keep existing item IDs when editing the schedule")
        for item in sign_items:
            # The source request is immutable. A selected replacement requires explicit approval.
            original = previous[item.line_item_id]
            item.requested_material = original.requested_material
            item.requested_thickness_in = original.requested_thickness_in
            if item.panel_material_id != original.panel_material_id:
                item.custom_stock_width_in = item.custom_stock_height_in = item.custom_stock_source = None
        pending = conflicts(sign_items, project.material_approvals)
        for item in sign_items:
            if item.line_item_id in approve_material_changes and item.line_item_id in pending:
                item.thickness_in = materials()[item.panel_material_id]["thickness_in"]
                project.material_approvals[item.line_item_id] = material_signature(item)
                project.audit_events.append(AuditEvent(event="material_change_approved", actor_type="human", actor_id=actor_id,
                    details={"item": item.line_item_id, "requested": item.requested_material, "selected": item.panel_material_id, "thickness_in": item.thickness_in}))
        project.sign_items = sign_items
        project.specification = sign_items[0]
        project.material_conflicts = conflicts(sign_items, project.material_approvals)
        project.missing_fields = _scoped_missing(sign_items)
        project.plan = ProductionPlan()
        project.workflow_stage = "sheet"
        project.gauging_issues = {}
        project.stock_research = {}
        project.status = ProjectStatus.DRAFT
        project.audit_events.append(AuditEvent(event="sheet_saved", actor_type="human", actor_id=actor_id, details={"changes": {item.line_item_id: {key: {"from": getattr(previous[item.line_item_id], key), "to": value} for key, value in item.model_dump().items() if getattr(previous[item.line_item_id], key) != value} for item in sign_items}}))
        return self._touch_and_save(project)

    def gauge_material(self, project_id, *, version, actor_id):
        project = self.repository.get(project_id)
        normalize_rows(project.sign_items)
        self._editable(project)
        if version != project.version:
            raise ConcurrentProjectUpdate(project_id)
        normalize_rows(project.sign_items)
        project.material_conflicts = conflicts(project.sign_items, project.material_approvals)
        plan, issues, oversized = gauge(project.sign_items, project.material_conflicts)
        project.plan = plan
        project.gauging_issues = issues
        project.workflow_stage = "gauged"
        project.missing_fields = _scoped_missing(project.sign_items)
        project.status = ProjectStatus.NEEDS_INFORMATION
        # Full production readiness is separate from panel material gauging.
        if not issues and not any(field.severity == "required" for field in project.missing_fields):
            from app.agent.schemas import IntakeExtraction
            extraction = IntakeExtraction(project_name=project.name, sign_items=project.sign_items, summary=project.source_summary)
            try:
                project.status, project.missing_fields, project.plan = build_canonical_plan(extraction, panel_plan=plan)
            except PlanningError as error:
                project.gauging_issues["production"] = str(error)
        project.audit_events.append(AuditEvent(event="material_gauged", actor_type="human", actor_id=actor_id,
            details={"failed_items": list(issues), "larger_stock_needed": [item.line_item_id for item in oversized]}))
        return self._touch_and_save(project)

    def research_stock(self, project_id, *, version, actor_id):
        project = self.repository.get(project_id)
        normalize_rows(project.sign_items)
        self._editable(project)
        if version != project.version:
            raise ConcurrentProjectUpdate(project_id)
        _, _, oversized = gauge(project.sign_items, conflicts(project.sign_items, project.material_approvals))
        if not oversized:
            raise PlanningError("Larger-stock research is allowed only for items that cannot fit either standard sheet size")
        catalog = materials()
        for item in oversized:
            try:
                leads = StockResearchAgent().search(material=catalog[item.panel_material_id]["material"],
                    thickness=catalog[item.panel_material_id]["thickness_in"], width=item.width_in, height=item.height_in, allow_rotation=item.allow_rotation)
                project.stock_research[item.line_item_id] = leads or [{"title": "No supplier leads found", "status": "Confirm larger stock manually; no stock has been approved"}]
            except Exception:
                project.stock_research[item.line_item_id] = [{"title": "Supplier search unavailable", "status": "Try again or enter supplier-confirmed stock dimensions. Your sheet is unchanged."}]
        project.audit_events.append(AuditEvent(event="larger_stock_researched", actor_type="agent", actor_id="larger_stock_research",
            details={"items": [item.line_item_id for item in oversized]}))
        return self._touch_and_save(project)

    def approve(self, project_id: str, *, actor_id: str) -> Project:
        project = self.repository.get(project_id)
        self._active(project)
        assert_transition(project.status, ProjectStatus.APPROVED, "human")
        project.audit_events.append(AuditEvent(
            event="project_approved", actor_type="human", actor_id=actor_id,
            details={"approved_version": project.version},
        ))
        project.status = ProjectStatus.APPROVED
        return self._touch_and_save(project)

    def release(self, project_id: str, *, actor_id: str) -> Project:
        project = self.repository.get(project_id)
        self._active(project)
        assert_transition(project.status, ProjectStatus.RELEASED, "human")
        project.status = ProjectStatus.RELEASED
        project.audit_events.append(AuditEvent(
            event="project_released", actor_type="human", actor_id=actor_id
        ))
        return self._touch_and_save(project)

    def production_check(self, project_id: str) -> Project:
        project = self.repository.get(project_id)
        self._active(project)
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

    def set_archived(self, project_id, *, version, archived, actor_id):
        project = self.repository.get(project_id)
        if project.version != version:
            raise ConcurrentProjectUpdate(project_id)
        if bool(project.archived_at) == archived:
            return project
        project.archived_at = datetime.now(timezone.utc) if archived else None
        project.audit_events.append(AuditEvent(event="project_archived" if archived else "project_restored",
            actor_type="human", actor_id=actor_id))
        return self._touch_and_save(project)

    def delete_project(self, project_id, *, version, confirmation_name):
        project = self.repository.get(project_id)
        if project.version != version:
            raise ConcurrentProjectUpdate(project_id)
        if confirmation_name != project.name:
            raise PlanningError("Enter the exact project name to confirm permanent deletion")
        self.repository.delete(project_id, version)

    def _touch_and_save(self, project: Project) -> Project:
        project.specification = project.sign_items[0]
        project.version += 1
        project.updated_at = datetime.now(timezone.utc)
        return self.repository.save(project)
