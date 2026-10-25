"""controle operacional das automações

Acrescenta as tabelas automacao (ativa ou pausada) e execucao_automacao (cada execução: situação, resultado,
erro e tentativa). Só acrescenta; a volta (downgrade) remove as duas tabelas.

Revision ID: 8e1f4b6c2a90
Revises: 5c2d9e7a41b3
Create Date: 2026-10-25 12:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = '8e1f4b6c2a90'
down_revision = '5c2d9e7a41b3'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'automacao',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('codigo', sa.String(length=40), nullable=False),
        sa.Column('ativa', sa.Boolean(), nullable=False),
        sa.Column('motivo_pausa', sa.String(length=160), nullable=False),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('codigo'),
    )
    op.create_table(
        'execucao_automacao',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('codigo', sa.String(length=40), nullable=False),
        sa.Column('chave', sa.String(length=10), nullable=False),
        sa.Column('origem', sa.String(length=12), nullable=False),
        sa.Column('status', sa.String(length=14), nullable=False),
        sa.Column('inicio', sa.DateTime(timezone=True), nullable=False),
        sa.Column('fim', sa.DateTime(timezone=True), nullable=True),
        sa.Column('tentativa', sa.Integer(), nullable=False),
        sa.Column('resultado', sa.String(length=200), nullable=False),
        sa.Column('erro', sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_execucao_automacao_codigo'), 'execucao_automacao', ['codigo'], unique=False)
    op.create_index(op.f('ix_execucao_automacao_chave'), 'execucao_automacao', ['chave'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_execucao_automacao_chave'), table_name='execucao_automacao')
    op.drop_index(op.f('ix_execucao_automacao_codigo'), table_name='execucao_automacao')
    op.drop_table('execucao_automacao')
    op.drop_table('automacao')
