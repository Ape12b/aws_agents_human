from pydantic import BaseModel, Field


class IntakeRequest(BaseModel):
    source_summary: str = Field(min_length=20, max_length=20_000)


class ClarificationRequest(BaseModel):
    clarification: str = Field(min_length=1, max_length=5_000)


class ActorRequest(BaseModel):
    actor_id: str = Field(default="demo-estimator", min_length=1, max_length=200)



from app.domain.models import SignSpecification


class SheetRequest(BaseModel):
    version: int = Field(ge=1)
    sign_items: list[SignSpecification] = Field(min_length=1, max_length=200)
    approve_material_changes: list[str] = Field(default_factory=list)


class VersionRequest(BaseModel):
    version: int = Field(ge=1)


class DeleteProjectRequest(VersionRequest):
    confirmation_name: str = Field(min_length=1)
