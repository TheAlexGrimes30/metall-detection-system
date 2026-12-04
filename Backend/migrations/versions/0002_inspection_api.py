"""Persist inspection drafts and their uploaded originals."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0002_inspection_api'
down_revision = '0001_baseline'


def upgrade():
    op.add_column('inspection', sa.Column('owner_id', sa.Integer()))
    op.add_column('inspection', sa.Column('product', sa.String(255)))
    op.add_column('inspection', sa.Column('line', sa.String(30)))
    op.add_column('inspection', sa.Column('duration_seconds', sa.Float()))
    op.execute('UPDATE inspection SET owner_id = image.user_id FROM image WHERE image.id = inspection.image_in_id')
    op.alter_column('inspection', 'owner_id', nullable=False)
    op.create_foreign_key('fk_inspection_owner', 'inspection', 'user', ['owner_id'], ['id'])
    op.create_index('ix_inspection_owner_id', 'inspection', ['owner_id'])
    op.alter_column('inspection', 'image_in_id', nullable=True)
    op.alter_column('inspection', 'ml_model_id', nullable=True)
    op.create_table(
        'image_payload',
        sa.Column('image_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('image.id'), primary_key=True),
        sa.Column('filename', sa.String(255), nullable=False),
        sa.Column('media_type', sa.String(30), nullable=False),
        sa.Column('width', sa.Integer(), nullable=False),
        sa.Column('height', sa.Integer(), nullable=False),
        sa.Column('data', sa.LargeBinary(), nullable=False),
    )
    op.execute("""
        INSERT INTO ml_model (name, valid_from, valid_to, dt_created, is_deleted)
        VALUES ('NovoForge Demo v1', timezone('UTC', now()), '0001-01-01', timezone('UTC', now()), false)
    """)
    op.execute("""
        INSERT INTO defect_type (type, dt_created, is_deleted)
        SELECT name, timezone('UTC', now()), false
        FROM unnest(ARRAY['Трещина', 'Царапина', 'Раковина', 'Включение', 'Пятно']) AS name
        ON CONFLICT (type) DO NOTHING
    """)


def downgrade():
    raise RuntimeError('Downgrading would discard stored inspection data')
