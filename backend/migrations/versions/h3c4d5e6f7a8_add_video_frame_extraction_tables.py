"""add video frame extraction fields and meeting_video_frames table

Revision ID: h3c4d5e6f7a8
Revises: g2b3c4d5e6f7
Create Date: 2026-12-04 02:33:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'h3c4d5e6f7a8'
down_revision: Union[str, Sequence[str], None] = 'g2b3c4d5e6f7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add video processing fields to meetings and create meeting_video_frames table."""
    op.add_column(
        'meetings',
        sa.Column('video_processing_status', sa.String(length=32), server_default='not_started', nullable=False),
    )
    op.add_column(
        'meetings',
        sa.Column('video_processing_error', sa.Text(), nullable=True),
    )
    op.add_column(
        'meetings',
        sa.Column('frames_extracted_at', sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        'meeting_video_frames',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('meeting_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('frame_index', sa.Integer(), nullable=False),
        sa.Column('timestamp_seconds', sa.Float(), nullable=False),
        sa.Column('image_path', sa.String(length=512), nullable=False),
        sa.Column('extraction_status', sa.String(length=32), server_default='extracted', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['meeting_id'], ['meetings.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('meeting_id', 'frame_index', name='uq_meeting_video_frames_meeting_index'),
    )
    op.create_index(op.f('ix_meeting_video_frames_id'), 'meeting_video_frames', ['id'], unique=False)
    op.create_index(op.f('ix_meeting_video_frames_meeting_id'), 'meeting_video_frames', ['meeting_id'], unique=False)
    op.create_index(op.f('ix_meeting_video_frames_user_id'), 'meeting_video_frames', ['user_id'], unique=False)


def downgrade() -> None:
    """Drop meeting_video_frames table and remove video processing fields from meetings."""
    op.drop_index(op.f('ix_meeting_video_frames_user_id'), table_name='meeting_video_frames')
    op.drop_index(op.f('ix_meeting_video_frames_meeting_id'), table_name='meeting_video_frames')
    op.drop_index(op.f('ix_meeting_video_frames_id'), table_name='meeting_video_frames')
    op.drop_table('meeting_video_frames')

    op.drop_column('meetings', 'frames_extracted_at')
    op.drop_column('meetings', 'video_processing_error')
    op.drop_column('meetings', 'video_processing_status')
