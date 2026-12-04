import asyncio
import hashlib
import os
from importlib import import_module
from io import BytesIO
from uuid import uuid4

import httpx
import pytest
from PIL import Image
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from main import app
from src.auth import create_access_token
from src.db.db_session import get_database_url, get_session
from src.db.migrate import upgrade_database
from src.db.models.user import User

pytestmark = pytest.mark.anyio


@pytest.fixture
async def isolated_postgres():
    url = os.getenv('NOVOFORGE_TEST_DATABASE_URL')
    if not url:
        pytest.skip('Set NOVOFORGE_TEST_DATABASE_URL for PostgreSQL integration tests')
    schema = 'test_inspections_' + uuid4().hex
    admin = create_async_engine(get_database_url(url))
    engine = create_async_engine(get_database_url(url), connect_args={'server_settings': {'search_path': schema}})
    async with admin.begin() as connection:
        await connection.execute(text(f'CREATE SCHEMA {schema}'))
    try:
        yield engine
    finally:
        await engine.dispose()
        async with admin.begin() as connection:
            await connection.execute(text(f'DROP SCHEMA {schema} CASCADE'))
        await admin.dispose()


def image_bytes():
    for shade in range(10):
        image = BytesIO()
        Image.new('RGB', (120, 80), (shade, shade, shade)).save(image, 'PNG')
        data = image.getvalue()
        if hashlib.sha256(data).digest()[0] % 4 != 3:
            return data
    pytest.fail('A fixture with detections is required')


async def test_inspection_lifecycle_and_user_isolation(isolated_postgres):
    async with isolated_postgres.begin() as connection:
        await connection.run_sync(upgrade_database)
    factory = async_sessionmaker(isolated_postgres, expire_on_commit=False)
    async with factory() as session:
        alice = User(name='alice', password_hash='unused')
        bob = User(name='bob', password_hash='unused')
        session.add_all([alice, bob])
        await session.commit()

    async def session_override():
        async with factory() as session:
            yield session

    app.dependency_overrides[get_session] = session_override
    headers = {'Authorization': 'Bearer ' + create_access_token(alice.id)}
    other = {'Authorization': 'Bearer ' + create_access_token(bob.id)}
    data = {'product': 'Лист стали', 'line': 'Линия 2'}
    source = image_bytes()
    files = {'file': ('steel.png', source, 'image/png')}
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
            assert (await client.get('/inspections')).status_code == 401
            rejected = await client.post('/inspections', data=data, files={'file': ('invalid.png', b'bad', 'image/png')}, headers=headers)
            assert rejected.status_code == 422
            assert (await client.get('/inspections', headers=headers)).json() == []
            draft = await client.post('/inspections', data=data, headers=headers)
            assert draft.status_code == 201
            path = '/inspections/' + draft.json()['id'][2:]
            assert draft.json()['status'] == 'Ожидание'
            assert (await client.post(path + '/analyze', headers=headers)).status_code == 409
            upload = await client.put(path + '/image', files=files, headers=headers)
            assert upload.status_code == 200
            assert upload.json()['imageWidth'] == 120
            assert upload.json()['status'] == 'В работе'
            restored = await client.get(path + '/image', headers=headers)
            assert restored.content == source
            assert restored.headers['content-type'] == 'image/png'
            oversized = await client.put(path + '/image', files={'file': ('large.png', bytes(10 * 1024 * 1024 + 1), 'image/png')}, headers=headers)
            assert oversized.status_code == 413
            assert (await client.get(path + '/image', headers=headers)).content == source
            results = await asyncio.gather(*(client.post(path + '/analyze', headers=headers) for _ in range(2)))
            assert [response.status_code for response in results] == [200, 200]
            completed = results[0].json()
            assert completed['status'] == 'Завершено'
            assert completed['simulated'] is True
            assert completed['defects']
            assert results[1].json() == completed
            assert (await client.get(path, headers=headers)).json() == completed
            assert (await client.get('/inspections', headers=other)).json() == []
            for method, suffix in [('GET', ''), ('GET', '/image'), ('PUT', '/image'), ('POST', '/analyze')]:
                response = await client.request(method, path + suffix, headers=other, files=files if method == 'PUT' else None)
                assert response.status_code == 404
            replacement = (await client.put(path + '/image', files=files, headers=headers)).json()
            assert replacement['imageId'] != upload.json()['imageId']
            assert replacement['completedAt'] is None
            assert replacement['defects'] is None
            quick = await client.post('/inspections', data=data, files=files, headers=headers)
            assert quick.status_code == 201
            assert quick.json()['imageName'] == 'steel.png'
    finally:
        app.dependency_overrides.pop(get_session, None)


async def test_migration_adopts_original_schema_and_existing_inspection(isolated_postgres):
    baseline = import_module('migrations.versions.0001_baseline')
    async with isolated_postgres.begin() as connection:
        await connection.execute(text("CREATE TYPE imagetype AS ENUM ('ORIGINAL', 'PREPROCESSED', 'RESULT')"))
        for ddl in baseline.DDL:
            await connection.execute(text(ddl))
        await connection.execute(text("""INSERT INTO "user" (id, name, password_hash, dt_created, is_deleted)
            VALUES (17, 'legacy', 'unused', now(), false)"""))
        await connection.execute(text("""INSERT INTO ml_model (id, name, valid_from, valid_to, dt_created, is_deleted)
            VALUES (17, 'Legacy model', now(), '0001-01-01', now(), false)"""))
        image_id = uuid4()
        await connection.execute(text("""INSERT INTO image (id, user_id, type, original_image_id, dt_uploaded, is_deleted)
            VALUES (:id, 17, 'ORIGINAL', :id, now(), false)"""), {'id': image_id})
        await connection.execute(text("""INSERT INTO inspection (id, image_in_id, ml_model_id, dt_started, dt_finished, is_deleted)
            VALUES (17, :image_id, 17, now(), now(), false)"""), {'image_id': image_id})
        await connection.run_sync(upgrade_database)
        row = (await connection.execute(text('SELECT owner_id, image_in_id, ml_model_id FROM inspection WHERE id = 17'))).one()
        assert row == (17, image_id, 17)
        await connection.run_sync(upgrade_database)
