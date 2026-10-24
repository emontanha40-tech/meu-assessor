"""registro: cliente -> categoria (foco em finanças pessoais)

Revision ID: a7c1e9d24b60
Revises: f0135d33790a
Create Date: 2026-10-24 01:20:00
"""
from alembic import op
import sqlalchemy as sa


revision = 'a7c1e9d24b60'
down_revision = 'f0135d33790a'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column('registro', 'cliente', new_column_name='categoria',
                    existing_type=sa.String(length=160), type_=sa.String(length=40), existing_nullable=False)


def downgrade() -> None:
    op.alter_column('registro', 'categoria', new_column_name='cliente',
                    existing_type=sa.String(length=40), type_=sa.String(length=160), existing_nullable=False)
