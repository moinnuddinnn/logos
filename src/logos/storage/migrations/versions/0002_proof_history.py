"""Persistent mathematical proof attempts."""

import sqlalchemy as sa
from alembic import op

revision = '0002_proof_history'
down_revision = '0001_workspace'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'proof_attempts',
        sa.Column(
            'snapshot_id',
            sa.String(32),
            sa.ForeignKey(
                'theorem_snapshots.id',
                ondelete='CASCADE'
            ),
            primary_key=True
        ),
        sa.Column(
            'job_id',
            sa.String(32),
            primary_key=True
        ),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('historical_verified', sa.Boolean(), nullable=False),
        sa.Column('lean', sa.String(20), nullable=False),
        sa.Column('duration_ms', sa.Integer(), nullable=False),
        sa.Column('artifact_sha256', sa.String(64), nullable=True),
        sa.Column('engine_version', sa.String(40), nullable=False),
        sa.Column('created_at', sa.String(40), nullable=False),
        sa.Column('result', sa.JSON(), nullable=False),
    )


def downgrade():
    op.drop_table('proof_attempts')
