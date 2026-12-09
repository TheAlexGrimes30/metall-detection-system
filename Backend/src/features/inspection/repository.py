from uuid import UUID

from sqlalchemy import select

from ...db.models.defect import Defect
from ...db.models.defect_type import DefectType
from ...db.models.inspection import Inspection
from ...shared.dependency.session import SessionDependency
from ...shared.meta.repository import Repository


class InspectionRepository(Repository):
    def __init__(self, session: SessionDependency):
        super().__init__(session)

    async def initiate(self, image_id: UUID, owner_id: int) -> int:
        inspection = Inspection(image_in_id=image_id, owner_id=owner_id)
        self._session.add(inspection)
        await self._session.flush()
        inspection_id = inspection.id
        await self._session.commit()
        return inspection_id

    async def get_owned(self, inspection_id: int, owner_id: int) -> Inspection | None:
        return await self._session.scalar(
            select(Inspection).where(
                Inspection.id == inspection_id,
                Inspection.owner_id == owner_id,
                Inspection.is_deleted.is_(False),
            )
        )

    async def get_defects(self, inspection_id: int) -> list[tuple[Defect, str]]:
        rows = await self._session.execute(
            select(Defect, DefectType.type)
            .join(DefectType)
            .where(Defect.inspection_id == inspection_id, Defect.is_deleted.is_(False))
            .order_by(Defect.id)
        )
        return list(rows.tuples())
