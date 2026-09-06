from pydantic import BaseModel, Field, model_validator

from app.domain.models import ProvenanceRecord, SignSpecification


class IntakeExtraction(BaseModel):
    project_name: str = Field(description="Short project name grounded in the supplied brief")
    customer: str | None = None
    specification: SignSpecification | None = None
    sign_items: list[SignSpecification] = Field(
        default_factory=list,
        description="One structured row for every distinct sign type or finished size in the brief",
    )
    provenance: list[ProvenanceRecord] = Field(default_factory=list)
    summary: str = Field(description="Concise description of what the estimator asked the shop to make")

    @model_validator(mode="after")
    def normalize_items(self) -> "IntakeExtraction":
        if not self.sign_items and self.specification is not None:
            self.sign_items = [self.specification]
        if self.specification is None and self.sign_items:
            self.specification = self.sign_items[0]
        if not self.sign_items or self.specification is None:
            raise ValueError("At least one sign item is required")
        return self
