from pydantic import BaseModel, Field


class IntakeRequest(BaseModel):
    source_summary: str = Field(min_length=20, max_length=20_000)


class ClarificationRequest(BaseModel):
    clarification: str = Field(min_length=1, max_length=5_000)


class ActorRequest(BaseModel):
    actor_id: str = Field(default="demo-estimator", min_length=1, max_length=200)

