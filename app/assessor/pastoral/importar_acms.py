"""Importação do cadastro do ACMS (contatos-acms.csv: separador ';', UTF-8) para o banco do assessor.

Uso (dentro do container):
    python -m assessor.pastoral.importar_acms /app/dados/acms/contatos-acms.csv            # só mostra os totais
    python -m assessor.pastoral.importar_acms /app/dados/acms/contatos-acms.csv --gravar   # grava
    ... --gravar --referencia=2026-11-02   # dia em que o CSV foi exportado do ACMS (padrão: hoje)

Regras:
- Pessoa = nome normalizado + data de nascimento. Reimportar atualiza, nunca duplica.
- Quem saiu do arquivo NÃO é apagado; só aparece em "não estão no arquivo".
- Os cargos de cada pessoa vindos do ACMS são substituídos pelos do arquivo; cargos manuais ficam.
- Nada é enviado a ninguém: isto só lê o arquivo e grava no banco local.
"""
import csv
import re
import sys
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor.anp.extracao import normalizar_titulo
from assessor.models import Igreja, Lider, LoteImportacao, Membro, MembroHistorico

ORIGEM = "acms"
SEM_IGREJA = {"Distrito"}  # vínculo distrital, não é igreja
CAMPOS = ("nome", "igreja_id", "data_nascimento", "data_batismo", "celular", "outros_telefones", "email",
          "whatsapp", "classificacao", "sexo", "estado_civil", "profissao", "e_membro")


@dataclass(frozen=True)
class CargoLido:
    cargo: str
    departamento: str
    igreja: str


@dataclass
class PessoaLida:
    igreja: str
    nome: str
    nascimento: date | None
    batismo: date | None
    celular: str
    outros_telefones: str
    email: str
    whatsapp: str
    classificacao: str
    sexo: str
    estado_civil: str
    profissao: str
    e_membro: bool
    cargos: list[CargoLido] = field(default_factory=list)

    @property
    def chave(self) -> str:
        return f"{normalizar_titulo(self.nome)}|{self.nascimento.isoformat() if self.nascimento else ''}"


@dataclass
class Resultado:
    igrejas_novas: list[str] = field(default_factory=list)
    novos: int = 0
    atualizados: int = 0
    iguais: int = 0
    campos_alterados: dict[str, int] = field(default_factory=dict)
    cargos: int = 0
    pessoas_com_cargos_alterados: int = 0
    ausentes: list[str] = field(default_factory=list)
    por_igreja: dict[str, int] = field(default_factory=dict)
    sem_celular: int = 0
    gravado: bool = False


def _data(v: str) -> date | None:
    try:
        return datetime.strptime(v.strip(), "%d/%m/%Y").date()
    except ValueError:
        return None


def separar_cargo(texto: str, igreja_da_pessoa: str, igrejas: set[str]) -> CargoLido:
    """'Ancião(a) - Ancionato/Diretoria (Uraí)' → cargo, departamento e igreja.
    O parêntese final só é igreja se for uma igreja conhecida (ex.: '(ASA)' é departamento)."""
    texto = texto.strip()
    igreja = igreja_da_pessoa
    m = re.search(r"\s*\(([^)]+)\)\s*$", texto)
    if m and m.group(1).strip() in igrejas:
        igreja, texto = m.group(1).strip(), texto[:m.start()].strip()
    cargo, _, depto = texto.partition(" - ")
    return CargoLido(cargo.strip()[:120], depto.strip()[:120], igreja)


def ler_csv(caminho: str | Path) -> list[PessoaLida]:
    with open(caminho, encoding="utf-8-sig", newline="") as f:
        linhas = list(csv.DictReader(f, delimiter=";"))
    igrejas = {l["igreja"].strip() for l in linhas} - SEM_IGREJA
    pessoas = []
    for l in linhas:
        igreja = l["igreja"].strip()
        p = PessoaLida(
            igreja=igreja, nome=l["nome"].strip(), nascimento=_data(l.get("nascimento", "")),
            batismo=_data(l.get("batismo", "")), celular=l.get("celular", "").strip(),
            outros_telefones=l.get("outros_telefones", "").strip(), email=l.get("email", "").strip().lower(),
            whatsapp=l.get("whatsapp", "").strip(), classificacao=l.get("classificacao", "").strip(),
            sexo=l.get("sexo", "").strip()[:1], estado_civil=l.get("estado_civil", "").strip(),
            profissao=l.get("profissao", "").strip(),
            e_membro=l.get("so_oficial", "").strip().lower() != "sim" and igreja not in SEM_IGREJA,
        )
        p.cargos = sorted({separar_cargo(c, igreja, igrejas) for c in l.get("cargos", "").split(";") if c.strip()},
                          key=lambda c: (c.igreja, c.departamento, c.cargo))
        pessoas.append(p)
    return pessoas


def _txt(v) -> str:
    return v.isoformat() if isinstance(v, date) else "" if v is None else str(v)


def importar(s: Session, pessoas: list[PessoaLida], gravar: bool = False, referencia: date | None = None,
             arquivo: str = "") -> Resultado:
    """Aplica tudo numa transação; sem `gravar`, desfaz no fim (a prévia é exatamente o que seria gravado).

    Cada importação vira um lote com a data de referência (dia da exportação do ACMS) e cada diferença
    em relação ao banco fica em `membro_historico` — reimportar nunca apaga o que era antes.
    """
    res = Resultado()
    try:
        lote = LoteImportacao(fonte="acms", referencia=referencia or date.today(), arquivo=str(arquivo)[:255])
        s.add(lote)
        s.flush()
        igrejas = {i.nome: i for i in s.scalars(select(Igreja))}
        for nome in sorted({p.igreja for p in pessoas} | {c.igreja for p in pessoas for c in p.cargos}):
            if nome not in SEM_IGREJA and nome not in igrejas:
                igrejas[nome] = Igreja(nome=nome, origem=ORIGEM)
                s.add(igrejas[nome])
                res.igrejas_novas.append(nome)
        s.flush()

        existentes = {m.chave: m for m in s.scalars(select(Membro).where(Membro.chave.is_not(None)))}
        vistos = set()
        for p in pessoas:
            vistos.add(p.chave)
            novos_valores = {
                "nome": p.nome, "igreja_id": igrejas[p.igreja].id if p.igreja in igrejas else None,
                "data_nascimento": p.nascimento, "data_batismo": p.batismo, "celular": p.celular,
                "outros_telefones": p.outros_telefones, "email": p.email, "whatsapp": p.whatsapp,
                "classificacao": p.classificacao, "sexo": p.sexo, "estado_civil": p.estado_civil,
                "profissao": p.profissao, "e_membro": p.e_membro,
            }
            m = existentes.get(p.chave)
            if m is None:
                m = Membro(chave=p.chave, origem=ORIGEM, **novos_valores)
                s.add(m)
                s.flush()
                s.add(MembroHistorico(membro_id=m.id, lote_id=lote.id, evento="novo"))
                res.novos += 1
            else:
                mudou = [c for c in CAMPOS if getattr(m, c) != novos_valores[c]]
                for c in mudou:
                    s.add(MembroHistorico(membro_id=m.id, lote_id=lote.id, evento="alterado", campo=c,
                                          valor_antigo=_txt(getattr(m, c)), valor_novo=_txt(novos_valores[c])))
                    setattr(m, c, novos_valores[c])
                    res.campos_alterados[c] = res.campos_alterados.get(c, 0) + 1
                if mudou:
                    res.atualizados += 1
                else:
                    res.iguais += 1

            atuais = list(s.scalars(select(Lider).where(Lider.membro_id == m.id, Lider.origem == ORIGEM)))
            atuais_set = {(l.cargo, l.departamento, l.igreja_id) for l in atuais}
            do_arquivo = {(c.cargo, c.departamento, igrejas[c.igreja].id if c.igreja in igrejas else None)
                          for c in p.cargos}
            if atuais_set != do_arquivo:
                for l in atuais:
                    s.delete(l)
                for cargo, depto, igreja_id in sorted(do_arquivo, key=str):
                    s.add(Lider(membro_id=m.id, nome=p.nome, igreja_id=igreja_id, cargo=cargo, departamento=depto,
                                origem=ORIGEM))
                if atuais:
                    res.pessoas_com_cargos_alterados += 1
            res.cargos += len(do_arquivo)
            res.por_igreja[p.igreja] = res.por_igreja.get(p.igreja, 0) + 1
            res.sem_celular += not p.celular

        sairam = [m for k, m in existentes.items() if k not in vistos and m.origem == ORIGEM]
        res.ausentes = sorted(m.nome for m in sairam)
        for m in sairam:  # não apaga: só registra que não veio nesta exportação
            s.add(MembroHistorico(membro_id=m.id, lote_id=lote.id, evento="ausente"))
        lote.resumo = (f"{len(pessoas)} pessoas: {res.novos} novas, {res.atualizados} atualizadas, "
                       f"{res.iguais} iguais, {len(sairam)} fora do arquivo")
        if gravar:
            s.commit()
            res.gravado = True
        else:
            s.rollback()
    except Exception:
        s.rollback()
        raise
    return res


def texto_totais(r: Resultado) -> str:
    linhas = [("GRAVADO" if r.gravado else "PRÉVIA (nada foi gravado)"),
              f"Pessoas novas: {r.novos} | atualizadas: {r.atualizados} | sem mudança: {r.iguais}",
              f"Cargos no arquivo: {r.cargos} | pessoas com cargos alterados: {r.pessoas_com_cargos_alterados}",
              f"Igrejas novas: {', '.join(r.igrejas_novas) or 'nenhuma'}",
              "Por igreja: " + ", ".join(f"{k} {v}" for k, v in sorted(r.por_igreja.items(), key=lambda kv: -kv[1])),
              f"Sem celular: {r.sem_celular}"]
    if r.campos_alterados:
        linhas.append("Campos alterados: " + ", ".join(f"{k} {v}" for k, v in sorted(r.campos_alterados.items())))
    if r.ausentes:
        linhas.append(f"No banco mas não no arquivo (NÃO apagados): {len(r.ausentes)}")
    return "\n".join(linhas)


if __name__ == "__main__":
    from assessor.db import SessionLocal

    if len(sys.argv) < 2:
        sys.exit(__doc__)
    ref = next((date.fromisoformat(a.split("=", 1)[1]) for a in sys.argv if a.startswith("--referencia=")), None)
    with SessionLocal() as sessao:
        print(texto_totais(importar(sessao, ler_csv(sys.argv[1]), gravar="--gravar" in sys.argv, referencia=ref,
                                    arquivo=sys.argv[1])))
