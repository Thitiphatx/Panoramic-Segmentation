from typing import Any

from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Column, Field, SQLModel


class Sequence(SQLModel, table=True):
    id: str = Field(primary_key=True)
    status: str = Field(default="Not Segmented", nullable=False)
    preview: str = Field(default="", nullable=False)
    csv: str | None = Field(default=None)
    info: dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column("info", JSONB, nullable=False),
    )
