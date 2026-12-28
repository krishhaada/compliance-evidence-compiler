from pydantic import BaseModel, Field
from typing import Literal
class Source(BaseModel):
    page: int = Field(ge=1)
    quote: str = Field(min_length=1,max_length=1000)
class Element(BaseModel):
    text: str
    source: Source
class Control(BaseModel):
    control_id: str
    title: str
    domain: str
    required_elements: list[Element]
    source: Source
    max_age_days: int = Field(ge=1,le=3650)
    approval_required: bool
    owner_required: bool = True
    validity_basis: Literal["stated","inferred"] = "inferred"
    severity: Literal["low","medium","high","critical"] = "medium"
class FrameworkExtract(BaseModel):
    controls: list[Control]
    uncertainties: list[str] = []
class Citation(BaseModel):
    evidence_id: str
    chunk_id: str
    passage: str
class Mapping(BaseModel):
    element: str
    citations: list[Citation] = []
class ModelFinding(BaseModel):
    mappings: list[Mapping]
    conflicts: list[str] = []
class Classification(BaseModel):
    quarantined: bool
    reasons: list[str] = []

class ValidationFinding(BaseModel):
    """Indices of existing citations that the validator considers affirmative support."""
    accepted_indices: list[int] = Field(default_factory=list)

class ConnectionProbe(BaseModel):
    ready: bool
