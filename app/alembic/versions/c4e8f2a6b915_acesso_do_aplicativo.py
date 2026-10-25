"""acesso do aplicativo (usuário e sessões)

Acrescenta usuario_app (senha só como hash; segredo do código de 6 dígitos cifrado) e sessao_app (só o hash do
token). Só acrescenta; a volta (downgrade) remove as duas tabelas.

Revision ID: c4e8f2a6b915
Revises: b3a7d1e5f204
Create Date: 2026-10-25 18:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = 'c4e8f2a6b915'
down_revision = 'b3a7d1e5f204'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'usuario_app',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('nome', sa.String(length=80), nullable=False),
        sa.Column('senha_hash', sa.String(length=200), nullable=False),
        sa.Column('totp_cifrado', sa.Text(), nullable=False),
        sa.Column('ultimo_passo_totp', sa.Integer(), nullable=False),
        sa.Column('ativo', sa.Boolean(), nullable=False),
        sa.Column('falhas', sa.Integer(), nullable=False),
        sa.Column('bloqueado_ate', sa.DateTime(timezone=True), nullable=True),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('nome'),
    )
    op.create_table(
        'sessao_app',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('usuario_id', sa.Integer(), nullable=False),
        sa.Column('token_hash', sa.String(length=64), nullable=False),
        sa.Column('criada_em', sa.DateTime(timezone=True), nullable=False),
        sa.Column('ultimo_uso', sa.DateTime(timezone=True), nullable=False),
        sa.Column('confirmado_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('encerrada', sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(['usuario_id'], ['usuario_app.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('token_hash'),
    )
    op.create_index(op.f('ix_sessao_app_usuario_id'), 'sessao_app', ['usuario_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_sessao_app_usuario_id'), table_name='sessao_app')
    op.drop_table('sessao_app')
    op.drop_table('usuario_app')
