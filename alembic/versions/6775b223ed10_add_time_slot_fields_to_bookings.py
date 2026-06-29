"""add_time_slot_fields_to_bookings

Revision ID: 6775b223ed10
Revises: 
Create Date: 2026-01-08 13:07:25.567968

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '6775b223ed10'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add new columns to bookings table
    op.add_column('bookings', sa.Column('start_time', sa.DateTime(), nullable=True))
    op.add_column('bookings', sa.Column('end_time', sa.DateTime(), nullable=True))
    op.add_column('bookings', sa.Column('number_of_guests', sa.Integer(), nullable=True))
    op.add_column('bookings', sa.Column('status', sa.String(length=20), nullable=True))
    
    # Set default values for existing records
    op.execute("UPDATE bookings SET number_of_guests = 1 WHERE number_of_guests IS NULL")
    op.execute("UPDATE bookings SET status = 'confirmed' WHERE status IS NULL")
    
    # For backward compatibility: populate start_time and end_time from service_date if available
    op.execute("""
        UPDATE bookings 
        SET start_time = service_date,
            end_time = service_date + INTERVAL '1 hour'
        WHERE start_time IS NULL 
          AND service_date IS NOT NULL
    """)
    
    # Create indexes for performance
    op.create_index('bookings_start_time_idx', 'bookings', ['start_time'])
    op.create_index('bookings_end_time_idx', 'bookings', ['end_time'])
    # Create partial index for active bookings only
    op.execute("""
        CREATE INDEX bookings_service_time_idx 
        ON bookings(service_id, start_time, end_time) 
        WHERE status != 'cancelled'
    """)


def downgrade() -> None:
    # Drop indexes
    op.drop_index('bookings_service_time_idx', table_name='bookings')
    op.drop_index('bookings_end_time_idx', table_name='bookings')
    op.drop_index('bookings_start_time_idx', table_name='bookings')
    
    # Drop columns
    op.drop_column('bookings', 'status')
    op.drop_column('bookings', 'number_of_guests')
    op.drop_column('bookings', 'end_time')
    op.drop_column('bookings', 'start_time')
