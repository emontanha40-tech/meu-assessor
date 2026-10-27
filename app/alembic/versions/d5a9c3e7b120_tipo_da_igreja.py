"""tipo da igreja (igreja organizada ou grupo), lido do ACMS

Acrescenta igreja.tipo ("igreja" | "grupo" | "" quando ainda não lido). No grupo, quem dirige é o Diretor(a) —
cargo certo; na igreja organizada, o ancião (regra do pastor, 28/10/2026). Só acrescenta; a volta remove a coluna.

Revision ID: d5a9c3e7b120
Revises: c4e8f2a6b915
Create Date: 2026-10-28 09:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = 'd5a9c3e7b120'
down_revision = 'c4e8f2a6b915'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('igreja', sa.Column('tipo', sa.String(length=20), nullable=False, server_default=''))


def downgrade() -> None:
    op.drop_column('igreja', 'tipo')
