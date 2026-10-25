"""uso da IA (custo)

Acrescenta a tabela uso_ia: cada chamada à IA externa com modelo, tokens, segundos de áudio e custo estimado.
Só números, nunca o conteúdo. Só acrescenta; a volta (downgrade) remove a tabela.

Revision ID: b3a7d1e5f204
Revises: 8e1f4b6c2a90
Create Date: 2026-10-25 14:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = 'b3a7d1e5f204'
down_revision = '8e1f4b6c2a90'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'uso_ia',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('quando', sa.DateTime(timezone=True), nullable=False),
        sa.Column('modelo', sa.String(length=40), nullable=False),
        sa.Column('operacao', sa.String(length=20), nullable=False),
        sa.Column('tokens_entrada', sa.Integer(), nullable=False),
        sa.Column('tokens_saida', sa.Integer(), nullable=False),
        sa.Column('segundos_audio', sa.Float(), nullable=False),
        sa.Column('custo_usd', sa.Numeric(precision=12, scale=6), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_uso_ia_quando'), 'uso_ia', ['quando'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_uso_ia_quando'), table_name='uso_ia')
    op.drop_table('uso_ia')
