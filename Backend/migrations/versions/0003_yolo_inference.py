"""Track YOLO inference failures and register the checkpoint."""

import sqlalchemy as sa
from alembic import op

revision = '0003_yolo_inference'
down_revision = '0002_inspection_api'


def upgrade():
    op.add_column(
        'inspection',
        sa.Column('inference_failed', sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.execute("""
        INSERT INTO ml_model (name, valid_from, valid_to, dt_created, is_deleted)
        SELECT 'GC10 YOLO (best_yolo.pt)', timezone('UTC', now()), timestamp '0001-01-01',
               timezone('UTC', now()), false
        WHERE NOT EXISTS (
            SELECT 1 FROM ml_model WHERE name = 'GC10 YOLO (best_yolo.pt)'
        )
    """)


def downgrade():
    op.drop_column('inspection', 'inference_failed')
