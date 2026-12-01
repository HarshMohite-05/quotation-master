from __future__ import annotations

from typing import Optional

from sqlalchemy import delete, insert, select, update

from database.connection import transaction
from database.tables import projects
from models.project import Project


def get_by_id(project_id: int) -> Optional[Project]:
    with transaction() as conn:
        row = conn.execute(select(projects).where(projects.c.id == project_id)).first()
    return Project.from_row(row) if row else None


def list_by_customer(customer_id: int) -> list[Project]:
    with transaction() as conn:
        rows = conn.execute(
            select(projects).where(projects.c.customer_id == customer_id).order_by(projects.c.name)
        ).all()
    return [Project.from_row(r) for r in rows]


def create(
    *,
    customer_id: int,
    name: str,
    site_location: Optional[str] = None,
    city: Optional[str] = None,
    description: Optional[str] = None,
) -> int:
    with transaction() as conn:
        res = conn.execute(
            insert(projects).values(
                customer_id=customer_id,
                name=name.strip(),
                site_location=site_location.strip() if site_location else None,
                city=city.strip() if city else None,
                description=description.strip() if description else None,
            )
        )
    return res.inserted_primary_key[0]


def update_project(project_id: int, **values) -> None:
    with transaction() as conn:
        conn.execute(update(projects).where(projects.c.id == project_id).values(**values))


def delete_project(project_id: int) -> None:
    with transaction() as conn:
        conn.execute(delete(projects).where(projects.c.id == project_id))
