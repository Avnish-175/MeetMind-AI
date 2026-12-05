"""add visual analysis fields and meeting_visual_observations table

Revision ID: i4d5e6f7a8b9
Revises: h3c4d5e6f7a8
Create Date: 2026-12-05 22:21:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'i4d5e6f7a8b9'
down_revision: Union[str, Sequence[str], None] = 'h3c4d5e6f7a8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add visual analysis tracking fields to meetings and create meeting_visual_observations."""
    op.add_column(
        'meetings',
        sa.Column('visual_analysis_status', sa.String(length=32), server_default='not_started', nullable=False),
    )
    op.add_column(
        'meetings',
        sa.Column('visual_analysis_error', sa.Text(), nullable=True),
    )
    op.add_column(
        'meetings',
        sa.Column('visual_frames_total', sa.Integer(), server_default='0', nullable=False),
    )
    op.add_column(
        'meetings',
        sa.Column('visual_frames_processed', sa.Integer(), server_default='0', nullable=False),
    )
    op.add_column(
        'meetings',
        sa.Column('visual_analyzed_at', sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        'meeting_visual_observations',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('meeting_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('source_frame_id', sa.Integer(), nullable=False),
        sa.Column('timestamp_seconds', sa.Float(), nullable=False),
        sa.Column('observation', sa.Text(), nullable=False),
        sa.Column('visual_details', sa.JSON(), nullable=True),
        sa.Column('analysis_status', sa.String(length=32), server_default='completed', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['meeting_id'], ['meetings.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['source_frame_id'], ['meeting_video_frames.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('meeting_id', 'source_frame_id', name='uq_visual_obs_meeting_frame'),
    )
    op.create_index(op.f('ix_meeting_visual_observations_id'), 'meeting_visual_observations', ['id'], unique=False)
    op.create_index(op.f('ix_meeting_visual_observations_meeting_id'), 'meeting_visual_observations', ['meeting_id'], unique=False)
    op.create_index(op.f('ix_meeting_visual_observations_user_id'), 'meeting_visual_observations', ['user_id'], unique=False)
    op.create_index(op.f('ix_meeting_visual_observations_source_frame_id'), 'meeting_visual_observations', ['source_frame_id'], unique=False)
    op.create_index(op.f('ix_meeting_visual_observations_timestamp_seconds'), 'meeting_visual_observations', ['timestamp_seconds'], unique=False)
    op.create_index(op.f('ix_meeting_visual_observations_analysis_status'), 'meeting_visual_observations', ['analysis_status'], unique=False)


def downgrade() -> None:
    """Drop meeting_visual_observations table and remove visual analysis fields from meetings."""
    op.drop_index(op.f('ix_meeting_visual_observations_analysis_status'), table_name='meeting_visual_observations')
    op.drop_index(op.f('ix_meeting_visual_observations_timestamp_seconds'), table_name='meeting_visual_observations')
    op.drop_index(op.f('ix_meeting_visual_observations_source_frame_id'), table_name='meeting_visual_observations')
    op.drop_index(op.f('ix_meeting_visual_observations_user_id'), table_name='meeting_visual_observations')
    op.drop_index(op.f('ix_meeting_visual_observations_meeting_id'), table_name='meeting_visual_observations')
    op.drop_index(op.f('ix_meeting_visual_observations_id'), table_name='meeting_visual_observations')
    op.drop_table('meeting_visual_observations')

    op.drop_column('meetings', 'visual_analyzed_at')
    op.drop_column('meetings', 'visual_frames_processed')
    op.drop_column('meetings', 'visual_frames_total')
    op.drop_column('meetings', 'visual_analysis_error')
    op.drop_column('meetings', 'visual_analysis_status')
