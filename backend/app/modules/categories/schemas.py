import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

CategoryKind = Literal["income", "expense"]
CategoryName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Icon = Annotated[str, StringConstraints(strip_whitespace=True, max_length=16)]
Color = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]


class CategoryIn(BaseModel):
    kind: CategoryKind
    name: CategoryName
    icon: Icon | None = None
    color: Color | None = None


class CategoryUpdate(BaseModel):
    name: CategoryName | None = None
    icon: Icon | None = None
    color: Color | None = None


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: CategoryKind
    name: str
    icon: str | None
    color: str | None
    is_system: bool
