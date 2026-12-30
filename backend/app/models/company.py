from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.employee import Employee
    from app.models.project import Project


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, unique=True)
    brand_color: Mapped[str | None] = mapped_column(String(7), nullable=True)
    logo_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    logo_content_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    employees: Mapped[list["Employee"]] = relationship(back_populates="company")
    projects: Mapped[list["Project"]] = relationship(back_populates="company")

    @property
    def has_logo(self) -> bool:
        return bool(self.logo_key)
