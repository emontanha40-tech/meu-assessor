"""contribuição mensal por membro (dízimo e oferta), com o valor cifrado

Acrescenta contribuicao_mensal: mês, tipo e o valor CIFRADO (nunca em texto aberto no banco). Pedido do pastor
(28/10/2026): ver mês e valor de uma pessoa quando ele pedir. Só acrescenta; a volta remove a tabela.

Revision ID: e7c2a4f9d318
Revises: d5a9c3e7b120
Create Date: 2026-10-28 12:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = 'e7c2a4f9d318'
down_revision = 'd5a9c3e7b120'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'contribuicao_mensal',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('membro_id', sa.Integer(), nullable=False),
        sa.Column('periodo', sa.String(length=7), nullable=False),
        sa.Column('tipo', sa.String(length=10), nullable=False),
        sa.Column('valor_cifrado', sa.Text(), nullable=False),
        sa.Column('lote_id', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['membro_id'], ['membro.id']),
        sa.ForeignKeyConstraint(['lote_id'], ['lote_importacao.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('membro_id', 'periodo', 'tipo', name='uq_contribuicao_mensal'),
    )
    op.create_index('ix_contribuicao_mensal_membro_id', 'contribuicao_mensal', ['membro_id'])


def downgrade() -> None:
    op.drop_index('ix_contribuicao_mensal_membro_id', table_name='contribuicao_mensal')
    op.drop_table('contribuicao_mensal')
