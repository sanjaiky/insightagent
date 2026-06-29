"""add_personalization_tables

Revision ID: add_personalization_001
Revises: 6775b223ed10
Create Date: 2025-01-08 14:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'add_personalization_001'
down_revision: Union[str, None] = '6775b223ed10'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create guest_preferences table
    op.create_table(
        'guest_preferences',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('guest_id', sa.String(100), nullable=False),
        sa.Column('preferences', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('dietary_restrictions', postgresql.JSONB, nullable=True),
        sa.Column('preferred_categories', postgresql.JSONB, nullable=True),
        sa.Column('preferred_price_range', sa.String(20), nullable=True),
        sa.Column('preferred_times', postgresql.JSONB, nullable=True),
        sa.Column('special_occasions', postgresql.JSONB, nullable=True),
        sa.Column('allergies', postgresql.JSONB, nullable=True),
        sa.Column('room_preferences', postgresql.JSONB, nullable=True),
        sa.Column('loyalty_tier', sa.String(50), nullable=True, server_default='regular'),
        sa.Column('lifetime_value', sa.Numeric(10, 2), nullable=True, server_default='0'),
        sa.Column('created_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP'))
    )
    op.create_index('guest_preferences_guest_id_idx', 'guest_preferences', ['guest_id'])
    
    # Create guest_activities table
    op.create_table(
        'guest_activities',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('guest_id', sa.String(100), nullable=False),
        sa.Column('activity_type', sa.String(50), nullable=False),
        sa.Column('service_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('activity_metadata', postgresql.JSONB, nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.ForeignKeyConstraint(['service_id'], ['services.id'], ondelete='SET NULL')
    )
    op.create_index('guest_activities_guest_id_idx', 'guest_activities', ['guest_id'])
    op.create_index('guest_activities_created_at_idx', 'guest_activities', ['created_at'])
    op.create_index('guest_activities_service_id_idx', 'guest_activities', ['service_id'])
    op.create_index('guest_activities_activity_type_idx', 'guest_activities', ['activity_type'])
    
    # Create recommendation_conversions table
    op.create_table(
        'recommendation_conversions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('guest_id', sa.String(100), nullable=False),
        sa.Column('recommended_service_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('source_service_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('recommendation_method', sa.String(50), nullable=False),
        sa.Column('shown_at', sa.DateTime, nullable=False),
        sa.Column('booked_at', sa.DateTime, nullable=True),
        sa.Column('booking_id', sa.String(100), nullable=True),
        sa.Column('conversion_time_hours', sa.Numeric(6, 2), nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.ForeignKeyConstraint(['recommended_service_id'], ['services.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['source_service_id'], ['services.id'], ondelete='SET NULL')
    )
    op.create_index('recommendation_conversions_guest_id_idx', 'recommendation_conversions', ['guest_id'])
    op.create_index('recommendation_conversions_shown_at_idx', 'recommendation_conversions', ['shown_at'])
    op.create_index('recommendation_conversions_booked_at_idx', 'recommendation_conversions', ['booked_at'])
    op.create_index('recommendation_conversions_recommended_service_id_idx', 'recommendation_conversions', ['recommended_service_id'])
    op.create_index('recommendation_conversions_source_service_id_idx', 'recommendation_conversions', ['source_service_id'])


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_table('recommendation_conversions')
    op.drop_table('guest_activities')
    op.drop_table('guest_preferences')
