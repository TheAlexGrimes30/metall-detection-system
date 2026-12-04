"""Freeze the original schema for fresh installs and adopt complete existing databases."""

from alembic import op
from sqlalchemy import inspect

revision = '0001_baseline'
down_revision = None

TABLES = ('defect_type', 'ml_model', 'user', 'image', 'ml_metrics', 'inspection', 'defect', 'log')
DDL = (
    """CREATE TABLE defect_type (
    id SERIAL NOT NULL,
    type VARCHAR NOT NULL,
    dt_created TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    is_deleted BOOLEAN NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (type)
)""",
    """CREATE TABLE ml_model (
    id SERIAL NOT NULL,
    name VARCHAR,
    valid_from TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    valid_to TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    dt_created TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    is_deleted BOOLEAN NOT NULL,
    PRIMARY KEY (id)
)""",
    """CREATE TABLE "user" (
    id SERIAL NOT NULL,
    name VARCHAR NOT NULL,
    password_hash VARCHAR NOT NULL,
    dt_created TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    is_deleted BOOLEAN NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (name)
)""",
    """CREATE TABLE image (
    id UUID NOT NULL,
    user_id INTEGER NOT NULL,
    type imagetype NOT NULL,
    original_image_id UUID NOT NULL,
    metadata_ VARCHAR,
    dt_uploaded TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    is_deleted BOOLEAN NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(user_id) REFERENCES "user" (id),
    FOREIGN KEY(original_image_id) REFERENCES image (id)
)""",
    """CREATE TABLE ml_metrics (
    id SERIAL NOT NULL,
    ml_model_id INTEGER NOT NULL,
    iou FLOAT NOT NULL,
    precision FLOAT NOT NULL,
    recall FLOAT NOT NULL,
    dt_created TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    is_deleted BOOLEAN NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(ml_model_id) REFERENCES ml_model (id)
)""",
    """CREATE TABLE inspection (
    id SERIAL NOT NULL,
    image_in_id UUID NOT NULL,
    image_out_id UUID,
    ml_model_id INTEGER NOT NULL,
    dt_started TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    dt_finished TIMESTAMP WITHOUT TIME ZONE,
    is_deleted BOOLEAN NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(image_in_id) REFERENCES image (id),
    FOREIGN KEY(image_out_id) REFERENCES image (id),
    FOREIGN KEY(ml_model_id) REFERENCES ml_model (id)
)""",
    """CREATE TABLE defect (
    id SERIAL NOT NULL,
    type_id INTEGER NOT NULL,
    inspection_id INTEGER NOT NULL,
    bbox_x INTEGER NOT NULL,
    bbox_y INTEGER NOT NULL,
    bbox_w INTEGER NOT NULL,
    bbox_h INTEGER NOT NULL,
    confidence FLOAT NOT NULL,
    is_deleted BOOLEAN NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(type_id) REFERENCES defect_type (id),
    FOREIGN KEY(inspection_id) REFERENCES inspection (id)
)""",
    """CREATE TABLE log (
    id SERIAL NOT NULL,
    user_id INTEGER NOT NULL,
    inspection_id INTEGER NOT NULL,
    ml_model_id INTEGER NOT NULL,
    event VARCHAR NOT NULL,
    dt TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(user_id) REFERENCES "user" (id),
    FOREIGN KEY(inspection_id) REFERENCES inspection (id),
    FOREIGN KEY(ml_model_id) REFERENCES ml_model (id)
)""",
)


def upgrade():
    existing = set(inspect(op.get_bind()).get_table_names()).intersection(TABLES)
    if existing:
        if existing != set(TABLES):
            raise RuntimeError('The original database schema is incomplete')
        return
    op.execute("CREATE TYPE imagetype AS ENUM ('ORIGINAL', 'PREPROCESSED', 'RESULT')")
    for statement in DDL:
        op.execute(statement)


def downgrade():
    raise RuntimeError('The baseline contains application data and cannot be dropped by Alembic')
