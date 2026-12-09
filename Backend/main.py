from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI

from src.db.db_session import close_db, database_url_from_env, global_init
from src.db.models.user import User
from src.features.auth.route import auth_router
from src.features.auth.service import AuthService
from src.features.image.route import image_router
from src.features.inspection.route import inspection_router
from src.shared.dependency.settings.getters import get_settings

# from src.inspections import router as inspections_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_settings()  # Ensure that all required settings are present

    await global_init(database_url_from_env())

    try:
        yield
    finally:
        await close_db()


app = FastAPI(lifespan=lifespan)
app.include_router(auth_router)
app.include_router(image_router)
app.include_router(inspection_router)
# app.include_router(inspections_router)


@app.post('/initialize')
async def initialize(user: Annotated[User, Depends(AuthService.get_current_user)]):
    return {'message': 'Initialized'}
