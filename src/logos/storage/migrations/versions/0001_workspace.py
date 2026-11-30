"""Initial mathematical workspace schema."""

import sqlalchemy as sa
from alembic import op

revision = '0001_workspace'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():

    op.create_table(
        'projects',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('name', sa.String(120), nullable=False),
        sa.Column('created_at', sa.String(40), nullable=False),
    )

    op.create_table(
        'theorem_snapshots',

        sa.Column('id', sa.String(32), primary_key=True),

        sa.Column(
            'project_id',
            sa.String(32),
            sa.ForeignKey('projects.id', ondelete='CASCADE'),
            nullable=False
        ),

        sa.Column('title', sa.String(160), nullable=False),
        sa.Column('notes', sa.Text(), nullable=False),
        sa.Column('problem', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.String(40), nullable=False),
    )

    op.create_index(
        'ix_theorem_snapshots_project_id',
        'theorem_snapshots',
        ['project_id']
    )


def downgrade():

    op.drop_index(
        'ix_theorem_snapshots_project_id',
        table_name='theorem_snapshots'
    )

    op.drop_table('theorem_snapshots')
    op.drop_table('projects')
