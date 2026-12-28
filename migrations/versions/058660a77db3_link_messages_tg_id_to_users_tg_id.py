"""Link Messages.tg_id to Users.tg_id

Revision ID: 058660a77db3
Revises: 0503c30f7532
Create Date: 2025-07-16 11:17:59.416108

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '058660a77db3'
down_revision = '0503c30f7532'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('messages', schema=None) as batch_op:
        batch_op.create_foreign_key(
            'fk_messages_tg_id_users_tg_id',  # constraint name
            'users',
            ['tg_id'],
            ['tg_id']
        )

def downgrade():
    with op.batch_alter_table('messages', schema=None) as batch_op:
        batch_op.drop_constraint(
            'fk_messages_tg_id_users_tg_id',  # same name here
            type_='foreignkey'
        )

