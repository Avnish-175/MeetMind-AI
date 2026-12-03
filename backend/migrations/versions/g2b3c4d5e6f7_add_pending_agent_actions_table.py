"""add pending_agent_actions table

Revision ID: g2b3c4d5e6f7
Revises: f1a2b3c4d5e6
Create Date: 2026-12-04 00:13:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'g2b3c4d5e6f7'
down_revision: Union[str, Sequence[str], None] = 'f1a2b3c4d5e6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create pending_agent_actions table for approval-gated agent writes."""
    op.create_table(
        'pending_agent_actions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('conversation_id', sa.Integer(), nullable=True),
        sa.Column('tool_name', sa.String(length=80), nullable=False),
        sa.Column('action_summary', sa.String(length=500), nullable=False),
        sa.Column('arguments', sa.JSON(), nullable=False),
        sa.Column('approval_status', sa.String(length=20), server_default='pending', nullable=False),
        sa.Column('execution_status', sa.String(length=20), server_default='not_executed', nullable=False),
        sa.Column('execution_result', sa.JSON(), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('executed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['conversation_id'], ['conversations.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_pending_agent_actions_id'), 'pending_agent_actions', ['id'], unique=False)
    op.create_index(op.f('ix_pending_agent_actions_user_id'), 'pending_agent_actions', ['user_id'], unique=False)
    op.create_index(op.f('ix_pending_agent_actions_conversation_id'), 'pending_agent_actions', ['conversation_id'], unique=False)
    op.create_index(op.f('ix_pending_agent_actions_tool_name'), 'pending_agent_actions', ['tool_name'], unique=False)
    op.create_index(op.f('ix_pending_agent_actions_approval_status'), 'pending_agent_actions', ['approval_status'], unique=False)
    op.create_index(op.f('ix_pending_agent_actions_execution_status'), 'pending_agent_actions', ['execution_status'], unique=False)
    op.create_index(op.f('ix_pending_agent_actions_expires_at'), 'pending_agent_actions', ['expires_at'], unique=False)


def downgrade() -> None:
    """Drop pending_agent_actions table."""
    op.drop_index(op.f('ix_pending_agent_actions_expires_at'), table_name='pending_agent_actions')
    op.drop_index(op.f('ix_pending_agent_actions_execution_status'), table_name='pending_agent_actions')
    op.drop_index(op.f('ix_pending_agent_actions_approval_status'), table_name='pending_agent_actions')
    op.drop_index(op.f('ix_pending_agent_actions_tool_name'), table_name='pending_agent_actions')
    op.drop_index(op.f('ix_pending_agent_actions_conversation_id'), table_name='pending_agent_actions')
    op.drop_index(op.f('ix_pending_agent_actions_user_id'), table_name='pending_agent_actions')
    op.drop_index(op.f('ix_pending_agent_actions_id'), table_name='pending_agent_actions')
    op.drop_table('pending_agent_actions')
