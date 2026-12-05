"""add multimodal fusion fields and meeting_multimodal_insights table

Revision ID: j5e6f7a8b9c0
Revises: i4d5e6f7a8b9
Create Date: 2026-12-05 22:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'j5e6f7a8b9c0'
down_revision: Union[str, Sequence[str], None] = 'i4d5e6f7a8b9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add multimodal fusion tracking fields to meetings and create meeting_multimodal_insights."""
    op.add_column(
        'meetings',
        sa.Column('fusion_status', sa.String(length=32), server_default='not_started', nullable=False),
    )
    op.add_column(
        'meetings',
        sa.Column('fusion_error', sa.Text(), nullable=True),
    )
    op.add_column(
        'meetings',
        sa.Column('fusion_windows_total', sa.Integer(), server_default='0', nullable=False),
    )
    op.add_column(
        'meetings',
        sa.Column('fusion_windows_processed', sa.Integer(), server_default='0', nullable=False),
    )
    op.add_column(
        'meetings',
        sa.Column('fusion_completed_at', sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        'meeting_multimodal_insights',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('meeting_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('timestamp_start', sa.Float(), nullable=False),
        sa.Column('timestamp_end', sa.Float(), nullable=False),
        sa.Column('insight', sa.Text(), nullable=False),
        sa.Column('category', sa.String(length=50), nullable=False),
        sa.Column('audio_segment_ids', sa.JSON(), nullable=False),
        sa.Column('visual_observation_ids', sa.JSON(), nullable=False),
        sa.Column('evidence_summary', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('timestamp_end >= timestamp_start', name='ck_multimodal_insight_time_order'),
        sa.ForeignKeyConstraint(['meeting_id'], ['meetings.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_meeting_multimodal_insights_id'), 'meeting_multimodal_insights', ['id'], unique=False)
    op.create_index(op.f('ix_meeting_multimodal_insights_meeting_id'), 'meeting_multimodal_insights', ['meeting_id'], unique=False)
    op.create_index(op.f('ix_meeting_multimodal_insights_user_id'), 'meeting_multimodal_insights', ['user_id'], unique=False)
    op.create_index(op.f('ix_meeting_multimodal_insights_timestamp_start'), 'meeting_multimodal_insights', ['timestamp_start'], unique=False)
    op.create_index(op.f('ix_meeting_multimodal_insights_category'), 'meeting_multimodal_insights', ['category'], unique=False)


def downgrade() -> None:
    """Drop meeting_multimodal_insights table and remove multimodal fusion fields from meetings."""
    op.drop_index(op.f('ix_meeting_multimodal_insights_category'), table_name='meeting_multimodal_insights')
    op.drop_index(op.f('ix_meeting_multimodal_insights_timestamp_start'), table_name='meeting_multimodal_insights')
    op.drop_index(op.f('ix_meeting_multimodal_insights_user_id'), table_name='meeting_multimodal_insights')
    op.drop_index(op.f('ix_meeting_multimodal_insights_meeting_id'), table_name='meeting_multimodal_insights')
    op.drop_index(op.f('ix_meeting_multimodal_insights_id'), table_name='meeting_multimodal_insights')
    op.drop_table('meeting_multimodal_insights')

    op.drop_column('meetings', 'fusion_completed_at')
    op.drop_column('meetings', 'fusion_windows_processed')
    op.drop_column('meetings', 'fusion_windows_total')
    op.drop_column('meetings', 'fusion_error')
    op.drop_column('meetings', 'fusion_status')
