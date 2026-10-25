"""indicador ligado à igreja do cadastro

Acrescenta indicador_valor.igreja_id e preenche os números já gravados ligando o nome que veio do Power BI à
igreja do cadastro (sem diferença de acento ou maiúscula). Só acrescenta: o nome continua guardado e a volta
(downgrade) apenas remove a coluna nova.

Revision ID: 5c2d9e7a41b3
Revises: 1ffa4821cce9
Create Date: 2026-10-25 10:00:00
"""
import re
import unicodedata

from alembic import op
import sqlalchemy as sa


revision = '5c2d9e7a41b3'
down_revision = '1ffa4821cce9'
branch_labels = None
depends_on = None


def _normalizar(t: str) -> str:
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def upgrade() -> None:
    with op.batch_alter_table('indicador_valor') as batch:
        batch.add_column(sa.Column('igreja_id', sa.Integer(), nullable=True))
        batch.create_index(batch.f('ix_indicador_valor_igreja_id'), ['igreja_id'], unique=False)
        batch.create_foreign_key('fk_indicador_valor_igreja_id_igreja', 'igreja', ['igreja_id'], ['id'])

    con = op.get_bind()
    por_nome: dict[str, list[int]] = {}
    for id_, nome in con.execute(sa.text("SELECT id, nome FROM igreja")):
        por_nome.setdefault(_normalizar(nome), []).append(id_)
    for nome, in con.execute(sa.text("SELECT DISTINCT igreja FROM indicador_valor WHERE escopo = 'igreja'")).all():
        ids = por_nome.get(_normalizar(nome or ""), [])
        if len(ids) == 1:  # nome ambíguo ou sem par fica sem ligação (não adivinha)
            con.execute(sa.text("UPDATE indicador_valor SET igreja_id = :i WHERE escopo = 'igreja' AND igreja = :n"),
                        {"i": ids[0], "n": nome})


def downgrade() -> None:
    with op.batch_alter_table('indicador_valor') as batch:
        batch.drop_constraint('fk_indicador_valor_igreja_id_igreja', type_='foreignkey')
        batch.drop_index(batch.f('ix_indicador_valor_igreja_id'))
        batch.drop_column('igreja_id')
