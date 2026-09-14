from pydantic import BaseModel, Field, model_validator, field_validator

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


class ExtractedSignItem(SignSpecification):
    lighting_system: str | None = Field(default=None, description="For an illuminated sign: explicitly named lighting hardware including voltage, e.g. stated LED modules. Otherwise null.")
    depth_in: float | None = Field(default=None, gt=0, description="Explicit box or formed-face depth in inches. Third dimension of a three-dimensional sign-box size, or a separately stated formed depth. Not panel thickness.")
    letter_count: int | None = Field(default=None,  gt=0, description="For acrylic_letters: explicit total number of individual letters to cut, not number of sign sets. Preserve the stated count exactly; otherwise null.")
    max_letter_width_in: float | None = Field(default=None,  gt=0, description="For acrylic_letters: first dimension of the explicitly stated maximum envelope per letter in inches. Do not rotate or swap dimensions during extraction.")
    max_letter_height_in: float | None = Field(default=None,  gt=0, description="For acrylic_letters: second dimension of the explicitly stated maximum envelope per letter in inches; otherwise null.")
    quantity: int | None = Field(default=None, gt=0, description="Count for this row only: e.g. 200 room identification signs means quantity 200")
    width_in: float | None = Field(default=None, gt=0, description="Explicit finished width in inches")
    height_in: float | None = Field(default=None, gt=0, description="Explicit finished height in inches")
    description: str = Field(description="Short sign type only, e.g. room identification signs or wayfinding signs. No dimensions, quantities or fabrication paragraph.")
    requested_material: str | None = Field(default=None, description="Material explicitly requested for this row, even when absent from the catalog, e.g. aluminum")
    panel_material_id: str | None = Field(default=None, description="Exact matching panel catalog ID, or JSON null for an unlisted material. Never substitute acrylic for aluminum.")
    thickness_in: float | None = Field(default=None, gt=0, description="Explicit panel thickness in inches; 1/8 inch = 0.125")
    finish: str | None = Field(default=None, description="Surface finish, e.g. painted when the source says painted black")
    graphics_method: str | None = Field(default=None, description="Graphics only: raised acrylic letters or printed graphics. Put Braille separately in braille_method.")
    braille_method: str | None = Field(default=None, description="Braille method: raster if raster Braille is stated, otherwise null when absent")
    paint_color: str | None = Field(default=None, description="Explicit paint color, e.g. black")
    paint_code: str | None = Field(default=None, description="Explicit approved paint code, otherwise null")
    mounting_surface: str | None = Field(default=None, description="Explicit mounting substrate, e.g. painted drywall; otherwise null")

    @model_validator(mode="after")
    def align_explicit_thickness(self):
        # These represent the same source fact at extraction time. The project
        # service preserves requested thickness separately before later edits.
        if self.thickness_in is None and self.requested_thickness_in is not None:
            self.thickness_in = self.requested_thickness_in
        return self

    @field_validator("*", mode="before")
    @classmethod
    def normalize_null_literal(cls, value):
        # Some tool-calling models serialize nullable scalar fields as a string.
        return None if isinstance(value, str) and value.strip().lower() == "null" else value


class ModelExtraction(BaseModel):
    """Compact model response; the legacy single-item field is added by the server."""

    project_name: str
    customer: str | None = None
    sign_items: list[ExtractedSignItem] = Field(min_length=1, description="One row per distinct source item; preserve each item's own quantity, material and dimensions")
    provenance: list[ProvenanceRecord] = Field(default_factory=list)
    summary: str
