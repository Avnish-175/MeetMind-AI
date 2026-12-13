"""add pgvector extension and meeting_chunks table

Revision ID: k6f7a8b9c0d1
Revises: j5e6f7a8b9c0
Create Date: 2026-12-13 15:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
from pgvector.sqlalchemy import Vector
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'k6f7a8b9c0d1'
down_revision: Union[str, Sequence[str], None] = 'j5e6f7a8b9c0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Enable pgvector extension and create meeting_chunks table with HNSW index."""
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        'meeting_chunks',
        sa.Column('id', sa.String(length=128), nullable=False),
        sa.Column('meeting_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('chunk_index', sa.Integer(), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('embedding', Vector(384), nullable=False),
        sa.Column(
            'metadata',
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(['meeting_id'], ['meetings.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint(
            'meeting_id',
            'user_id',
            'chunk_index',
            name='uq_meeting_chunks_meeting_user_chunk_index',
        ),
    )
    op.create_index(op.f('ix_meeting_chunks_meeting_id'), 'meeting_chunks', ['meeting_id'], unique=False)
    op.create_index(op.f('ix_meeting_chunks_user_id'), 'meeting_chunks', ['user_id'], unique=False)
    op.create_index(
        'ix_meeting_chunks_embedding_hnsw',
        'meeting_chunks',
        ['embedding'],
        unique=False,
        postgresql_using='hnsw',
        postgresql_with={'m': 16, 'ef_construction': 64},
        postgresql_ops={'embedding': 'vector_cosine_ops'},
    )


def downgrade() -> None:
    """Drop HNSW index and meeting_chunks table without dropping the vector extension."""
    op.drop_index('ix_meeting_chunks_embedding_hnsw', table_name='meeting_chunks')
    op.drop_index(op.f('ix_meeting_chunks_user_id'), table_name='meeting_chunks')
    op.drop_index(op.f('ix_meeting_chunks_meeting_id'), table_name='meeting_chunks')
    op.drop_table('meeting_chunks')
