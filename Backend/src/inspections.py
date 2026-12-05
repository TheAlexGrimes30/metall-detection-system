import hashlib
import warnings
from datetime import UTC, datetime
from io import BytesIO
from time import perf_counter
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from PIL import Image as PillowImage
from PIL import ImageOps, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel
from sqlalchemy import select, update
from src.auth import SessionDependency, get_current_user
from src.db.models.defect import Defect
from src.db.models.defect_type import DefectType
from src.db.models.image import Image
from src.db.models.image_payload import ImagePayload
from src.db.models.inspection import Inspection
from src.db.models.ml_model import MLModel
from src.db.models.user import User
from starlette.concurrency import run_in_threadpool

router = APIRouter(prefix='/inspections', tags=['inspections'])
CurrentUser = Annotated[User, Depends(get_current_user)]
LINES = {'Линия 1', 'Линия 2', 'Линия 3'}
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_IMAGE_PIXELS = 25_000_000
DEMO_MODEL = 'NovoForge Demo v1'

DEMO_BOXES = (
    ('Трещина', 0.98, (3, 5, 27, 20)),
    ('Царапина', 0.94, (3, 28, 23, 20)),
    ('Включение', 0.91, (3, 51, 27, 20)),
    ('Трещина', 0.90, (53, 12, 21, 17)),
    ('Раковина', 0.86, (34, 30, 20, 25)),
    ('Пятно', 0.82, (70, 64, 18, 19)),
)


class DefectResponse(BaseModel):
    type: str
    confidence: float
    box: tuple[float, float, float, float]


class InspectionResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)

    id: str
    product: str
    line: str | None
    operator: str
    status: str
    created_at: datetime
    image_name: str | None
    image_id: UUID | None
    image_width: int | None
    image_height: int | None
    completed_at: datetime | None
    duration_seconds: float | None
    defects: list[DefectResponse] | None
    box_unit: str
    model_name: str | None
    simulated: bool


def image_info(data: bytes) -> tuple[str, int, int]:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', PillowImage.DecompressionBombWarning)
            with PillowImage.open(BytesIO(data), formats=('PNG', 'JPEG')) as image:
                if (
                    image.width * image.height > MAX_IMAGE_PIXELS
                    or getattr(image, 'n_frames', 1) != 1
                ):
                    raise ValueError('unsupported image dimensions or frames')
                media_type = PillowImage.MIME[image.format]
                image.verify()
            with PillowImage.open(BytesIO(data), formats=('PNG', 'JPEG')) as image:
                width, height = ImageOps.exif_transpose(image).size
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        SyntaxError,
        PillowImage.DecompressionBombError,
        PillowImage.DecompressionBombWarning,
    ):
        raise HTTPException(
            422, 'Выберите корректное изображение PNG или JPEG размером до 25 Мп.'
        ) from None
    return media_type, width, height


async def read_upload(file: UploadFile) -> ImagePayload:
    try:
        data = await file.read(MAX_IMAGE_BYTES + 1)
    finally:
        await file.close()
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(413, 'Размер изображения превышает 10 МиБ.')
    media_type, width, height = await run_in_threadpool(image_info, data)
    filename = (file.filename or 'image').replace('\\', '/').rsplit('/', 1)[-1][:255]
    return ImagePayload(
        image_id=uuid4(),
        filename=filename or 'image',
        media_type=media_type,
        width=width,
        height=height,
        data=data,
    )


async def owned_inspection(
    session: SessionDependency, user: CurrentUser, id: int, *, lock: bool = False
) -> Inspection:
    query = select(Inspection).where(
        Inspection.id == id,
        Inspection.owner_id == user.id,
        Inspection.is_deleted.is_(False),
    )
    item = await session.scalar(query.with_for_update() if lock else query)
    if item is None:
        raise HTTPException(404, 'Инспекция не найдена.')
    return item


async def responses(
    session: SessionDependency, user: CurrentUser, items: list[Inspection]
) -> list[InspectionResponse]:
    if not items:
        return []
    image_ids = {item.image_in_id for item in items if item.image_in_id}
    payloads = (
        {
            payload.image_id: payload
            for payload in await session.scalars(
                select(ImagePayload)
                .join(Image)
                .where(
                    ImagePayload.image_id.in_(image_ids),
                    Image.user_id == user.id,
                    Image.is_deleted.is_(False),
                ),
            )
        }
        if image_ids
        else {}
    )
    model_ids = {item.ml_model_id for item in items if item.ml_model_id}
    models = (
        {
            id: name
            for id, name in await session.execute(
                select(MLModel.id, MLModel.name).where(MLModel.id.in_(model_ids)),
            )
        }
        if model_ids
        else {}
    )
    completed_ids = [item.id for item in items if item.dt_finished]
    defects: dict[int, list[tuple[Defect, str]]] = {}
    if completed_ids:
        rows = await session.execute(
            select(Defect, DefectType.type)
            .join(DefectType)
            .where(
                Defect.inspection_id.in_(completed_ids),
                Defect.is_deleted.is_(False),
            )
            .order_by(Defect.id),
        )
        for defect, label in rows:
            defects.setdefault(defect.inspection_id, []).append((defect, label))

    result = []
    for item in items:
        payload = payloads.get(item.image_in_id)
        model_name = models.get(item.ml_model_id)
        scale_x = 100 / payload.width if payload else 1
        scale_y = 100 / payload.height if payload else 1
        result.append(
            InspectionResponse(
                id=f'S-{item.id:04d}',
                product=item.product or 'Изделие не указано',
                line=item.line,
                operator=user.name,
                status='Завершено'
                if item.dt_finished
                else 'В работе'
                if payload
                else 'Ожидание',
                created_at=item.dt_started.replace(tzinfo=UTC),
                image_name=payload.filename if payload else None,
                image_id=payload.image_id if payload else None,
                image_width=payload.width if payload else None,
                image_height=payload.height if payload else None,
                completed_at=item.dt_finished.replace(tzinfo=UTC)
                if item.dt_finished
                else None,
                duration_seconds=item.duration_seconds,
                defects=[
                    DefectResponse(
                        type=label,
                        confidence=defect.confidence,
                        box=(
                            defect.bbox_x * scale_x,
                            defect.bbox_y * scale_y,
                            defect.bbox_w * scale_x,
                            defect.bbox_h * scale_y,
                        ),
                    )
                    for defect, label in defects.get(item.id, [])
                ]
                if item.dt_finished
                else None,
                box_unit='%' if payload else 'px',
                model_name=model_name,
                simulated=model_name == DEMO_MODEL,
            )
        )
    return result


async def response_for(
    session: SessionDependency, user: CurrentUser, item: Inspection
) -> InspectionResponse:
    return (await responses(session, user, [item]))[0]


async def commit_inspection(
    session: SessionDependency, user: CurrentUser, item: Inspection
) -> InspectionResponse:
    await session.flush()
    result = await response_for(session, user, item)
    await session.commit()
    return result


async def attach_image(
    session: SessionDependency, item: Inspection, payload: ImagePayload
) -> None:
    session.add(
        Image(
            id=payload.image_id,
            user_id=item.owner_id,
            original_image_id=payload.image_id,
        )
    )
    await session.flush()
    session.add(payload)
    item.image_in_id = payload.image_id


@router.get('', response_model=list[InspectionResponse])
async def list_inspections(session: SessionDependency, user: CurrentUser):
    items = await session.scalars(
        select(Inspection)
        .where(
            Inspection.owner_id == user.id,
            Inspection.is_deleted.is_(False),
        )
        .order_by(Inspection.dt_started.desc(), Inspection.id.desc())
    )
    return await responses(session, user, list(items))


@router.get('/{id}', response_model=InspectionResponse)
async def get_inspection(id: int, session: SessionDependency, user: CurrentUser):
    return await response_for(session, user, await owned_inspection(session, user, id))


@router.post('', status_code=201, response_model=InspectionResponse)
async def create_inspection(
    session: SessionDependency,
    user: CurrentUser,
    product: Annotated[str, Form(max_length=255)],
    line: Annotated[str, Form()],
    file: Annotated[UploadFile | None, File()] = None,
):
    if not product.strip() or line not in LINES:
        raise HTTPException(422, 'Укажите изделие и выберите производственную линию.')
    item = Inspection(owner_id=user.id, product=product.strip(), line=line)
    if file:
        await attach_image(session, item, await read_upload(file))
    session.add(item)
    return await commit_inspection(session, user, item)


@router.put('/{id}/image', response_model=InspectionResponse)
async def replace_image(
    id: int,
    session: SessionDependency,
    user: CurrentUser,
    file: Annotated[UploadFile, File()],
):
    item = await owned_inspection(session, user, id, lock=True)
    await attach_image(session, item, await read_upload(file))
    item.dt_finished = None
    item.duration_seconds = None
    item.ml_model_id = None
    item.image_out_id = None
    await session.execute(
        update(Defect).where(Defect.inspection_id == id).values(is_deleted=True)
    )
    return await commit_inspection(session, user, item)


@router.get('/{id}/image', response_class=Response)
async def get_image(id: int, session: SessionDependency, user: CurrentUser):
    item = await owned_inspection(session, user, id)
    row = (
        await session.execute(
            select(ImagePayload.data, ImagePayload.media_type)
            .join(Image)
            .where(
                ImagePayload.image_id == item.image_in_id,
                Image.user_id == user.id,
                Image.is_deleted.is_(False),
            )
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(404, 'Изображение недоступно.')
    return Response(
        row.data,
        media_type=row.media_type,
        headers={
            'Cache-Control': 'private, no-store',
            'X-Content-Type-Options': 'nosniff',
        },
    )


@router.post('/{id}/analyze', response_model=InspectionResponse)
async def analyze(id: int, session: SessionDependency, user: CurrentUser):
    item = await owned_inspection(session, user, id, lock=True)
    if item.dt_finished:
        return await response_for(session, user, item)
    row = (
        await session.execute(
            select(ImagePayload.data, ImagePayload.width, ImagePayload.height)
            .join(Image)
            .where(
                ImagePayload.image_id == item.image_in_id,
                Image.user_id == user.id,
                Image.is_deleted.is_(False),
            )
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(409, 'Сначала загрузите изображение.')
    started = perf_counter()
    model_id = await session.scalar(
        select(MLModel.id)
        .where(MLModel.name == DEMO_MODEL)
        .order_by(MLModel.id.desc())
        .limit(1)
    )
    type_ids = {
        name: id
        for name, id in await session.execute(select(DefectType.type, DefectType.id))
    }
    variant = hashlib.sha256(row.data).digest()[0] % 4
    for label, confidence, (x, y, width, height) in DEMO_BOXES[: (6, 3, 2, 0)[variant]]:
        left, top = x * row.width // 100, y * row.height // 100
        session.add(
            Defect(
                type_id=type_ids[label],
                inspection_id=id,
                confidence=confidence,
                bbox_x=left,
                bbox_y=top,
                bbox_w=max(1, (x + width) * row.width // 100 - left),
                bbox_h=max(1, (y + height) * row.height // 100 - top),
            )
        )
    item.ml_model_id = model_id
    item.dt_finished = datetime.now(UTC).replace(tzinfo=None)
    item.duration_seconds = perf_counter() - started
    return await commit_inspection(session, user, item)
