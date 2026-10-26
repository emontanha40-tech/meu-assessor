"""Liga cada pessoa do cadastro ao WhatsApp certo.

1) Variações dos telefones do ACMS (com/sem o 9, 9 acrescentado em número antigo de 8 dígitos,
   DDD 43 quando faltar) — fica a primeira que o WhatsApp reconhece.
2) Para quem continuar sem WhatsApp: contatos salvos no WhatsApp do pastor com nome parecido.
   Um único contato claramente igual → liga sozinho. Qualquer dúvida → vira sugestão, e o pastor
   escolhe no dia do aniversário ('usar 2b'). O telefone do ACMS nunca é apagado.
3) Regra do pastor (26/10/2026): o contato salvo no WhatsApp dele costuma estar mais certo que o ACMS. Quando há
   UM contato dele claramente com o mesmo nome e número DIFERENTE do que o assessor usaria, nada sai sozinho: no dia,
   a lista mostra "a) seu contato (recomendado)" e "b) número do cadastro do ACMS", e ele escolhe ('usar 1a').

Uso (dentro do container):
    python -m assessor.pastoral.contatos            # prévia
    python -m assessor.pastoral.contatos --gravar   # grava
"""
import re
import sys
from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor.anp.extracao import normalizar_titulo
from assessor.canais.base import Canal
from assessor.models import Igreja, Membro, SugestaoContato

DDD_PADRAO = "43"
LOTE = 50
PONTUACAO_MINIMA = 60
PONTUACAO_FORTE = 90
MAX_SUGESTOES = 4
LIGACOES = {"da", "de", "do", "das", "dos", "e"}
TITULOS = {"irmao", "irma", "ir", "pr", "pra", "pastor", "pastora", "sr", "sra", "dona", "seu", "tia", "tio", "dr",
           "dra", "anciao", "diacono", "diaconisa", "prof", "professor", "professora", "iasd", "igreja", "adventista"}


@dataclass
class Resultado:
    ja_tinham: int = 0
    pelo_acms: int = 0
    por_variacao: int = 0
    pelo_outro_telefone: int = 0
    por_contato: int = 0
    com_sugestoes: int = 0
    sem_nada: int = 0
    sem_telefone: int = 0
    gravado: bool = False


def _palavras(nome: str, extras: set[str] = frozenset()) -> list[str]:
    return [p for p in normalizar_titulo(nome).split() if p not in LIGACOES and p not in extras]


def variacoes(telefone: str) -> list[str]:
    """Formas possíveis (55 + DDD + número) de um telefone do cadastro, da mais provável para a menos."""
    d = re.sub(r"\D", "", telefone or "").lstrip("0")
    if d.startswith("55") and len(d) in (12, 13):
        d = d[2:]
    if len(d) in (8, 9):
        d = DDD_PADRAO + d
    if len(d) == 11:  # DDD + 9 + 8 dígitos
        return ["55" + d, "55" + d[:2] + d[3:]]
    if len(d) == 10:  # DDD + 8 dígitos: fixo, ou celular antigo sem o 9
        return ["55" + d[:2] + "9" + d[2:], "55" + d] if d[2] in "6789" else ["55" + d]
    return []


def telefones_do_cadastro(m: Membro) -> list[str]:
    brutos = [m.celular] + re.split(r"[,;/]|\s{2,}", m.outros_telefones or "")
    vistos, saida = set(), []
    for b in brutos:
        for v in variacoes(b):
            if v not in vistos:
                vistos.add(v)
                saida.append(v)
    return saida


def pontuar(nome_membro: str, nome_contato: str, extras: set[str]) -> int:
    """0–100. O primeiro nome tem de bater; quanto mais sobrenomes em comum, maior."""
    mt = _palavras(nome_membro)
    ct = _palavras(nome_contato, TITULOS | extras)
    if not mt or not ct or ct[0] != mt[0]:
        return 0
    if len(ct) == 1:
        return 40
    comuns = set(ct) & set(mt)
    if set(ct) <= set(mt):
        return PONTUACAO_FORTE + (5 if ct[-1] == mt[-1] else 0)
    return min(80, 40 + 20 * (len(comuns) - 1))


ROTULO_ACMS = "número do cadastro do ACMS"


def indice_contatos(s: Session, canal: Canal) -> tuple[dict[str, list[tuple[str, str]]], set[str]]:
    """Contatos do WhatsApp do pastor agrupados pelo primeiro nome (sem títulos como "irmã", "pr")."""
    extras = {p for i in s.scalars(select(Igreja.nome)) for p in _palavras(i)} | {"cp", "distrito"}
    por_primeiro: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for numero, nome in canal.listar_contatos():
        if palavras := _palavras(nome, TITULOS | extras):
            por_primeiro[palavras[0]].append((numero, nome))
    return por_primeiro, extras


def mesmo_numero(a: str, b: str) -> bool:
    """Mesmo telefone mesmo com ou sem o 9 extra e o 55 (compara os 8 últimos dígitos)."""
    da, db = re.sub(r"\D", "", a or ""), re.sub(r"\D", "", b or "")
    return bool(da) and da[-8:] == db[-8:]


def contato_divergente(m: Membro, numero_usado: str, indice) -> tuple[int, str, str] | None:
    """(pontuação, número, nome) do ÚNICO contato do pastor claramente com o mesmo nome, quando o número dele é
    diferente do que o assessor usaria. None quando não há dúvida."""
    por_primeiro, extras = indice
    primeiro = (_palavras(m.nome) or [""])[0]
    fortes = [x for x in ((pontuar(m.nome, nome, extras), numero, nome) for numero, nome in por_primeiro[primeiro])
              if x[0] >= PONTUACAO_FORTE]
    if len(fortes) != 1 or mesmo_numero(fortes[0][1], numero_usado):
        return None
    return fortes[0]


def registrar_divergencia(s: Session, m: Membro, contato: tuple[int, str, str], numero_acms: str) -> None:
    """As duas opções para o pastor escolher: a) o contato dele (primeiro, recomendado) e b) o número do ACMS."""
    for antiga in s.scalars(select(SugestaoContato).where(SugestaoContato.membro_id == m.id,
                                                          SugestaoContato.status == "pendente")):
        s.delete(antiga)
    nota, numero, nome = contato
    s.add(SugestaoContato(membro_id=m.id, numero=numero, nome_contato=nome[:160], pontuacao=nota))
    s.add(SugestaoContato(membro_id=m.id, numero=numero_acms, nome_contato=ROTULO_ACMS, pontuacao=0))
    s.flush()


def conferir(s: Session, canal: Canal, gravar: bool = False) -> Resultado:
    res = Resultado()
    try:
        membros = list(s.scalars(select(Membro).order_by(Membro.nome)))
        pendentes = []
        for m in membros:
            if m.wa_destino:
                res.ja_tinham += 1
            else:
                pendentes.append(m)

        # 1) variações dos telefones do ACMS
        tentativas = {m.id: telefones_do_cadastro(m) for m in pendentes}
        todos = sorted({n for ns in tentativas.values() for n in ns})
        existe: dict[str, str | None] = {}
        for i in range(0, len(todos), LOTE):
            existe.update(canal.verificar_numeros(todos[i:i + LOTE]))
        sobra = []
        for m in pendentes:
            if not tentativas[m.id]:
                res.sem_telefone += 1
            achado = next((n for n in tentativas[m.id] if existe.get(n)), None)
            if achado:
                m.wa_destino = existe[achado]
                if achado == "55" + re.sub(r"\D", "", m.celular or ""):
                    m.wa_fonte = "acms"  # o celular do cadastro já estava no formato certo
                    res.pelo_acms += 1
                elif achado in variacoes(m.celular):
                    m.wa_fonte = "variacao"  # mesmo celular, só o formato (o 9) mudou
                    res.por_variacao += 1
                else:
                    m.wa_fonte = "outro_tel"  # veio de "outros telefones" do cadastro
                    res.pelo_outro_telefone += 1
            else:
                sobra.append(m)

        # 2) contatos salvos no WhatsApp do pastor
        por_primeiro, extras = indice_contatos(s, canal)
        for m in sobra:
            primeiro = (_palavras(m.nome) or [""])[0]
            notas = sorted(((pontuar(m.nome, nome, extras), numero, nome) for numero, nome in por_primeiro[primeiro]),
                           reverse=True)
            notas = [x for x in notas if x[0] >= PONTUACAO_MINIMA]
            for antiga in s.scalars(select(SugestaoContato).where(SugestaoContato.membro_id == m.id,
                                                                  SugestaoContato.status == "pendente")):
                s.delete(antiga)
            fortes = [x for x in notas if x[0] >= PONTUACAO_FORTE]
            if len(fortes) == 1 and len(notas) == 1:  # um único contato, claramente o mesmo nome
                m.wa_destino, m.wa_fonte = fortes[0][1], "contato"
                res.por_contato += 1
            elif notas:
                for nota, numero, nome in notas[:MAX_SUGESTOES]:
                    s.add(SugestaoContato(membro_id=m.id, numero=numero, nome_contato=nome[:160], pontuacao=nota))
                res.com_sugestoes += 1
            else:
                res.sem_nada += 1

        if gravar:
            s.commit()
            res.gravado = True
        else:
            s.rollback()
    except Exception:
        s.rollback()
        raise
    return res


def texto(r: Resultado) -> str:
    total = (r.ja_tinham + r.pelo_acms + r.por_variacao + r.pelo_outro_telefone + r.por_contato + r.com_sugestoes
             + r.sem_nada)
    return "\n".join([
        "GRAVADO" if r.gravado else "PRÉVIA (nada foi gravado)",
        f"Pessoas: {total}",
        f"  já ligadas antes: {r.ja_tinham}",
        f"  WhatsApp pelo celular do ACMS, como estava: {r.pelo_acms}",
        f"  WhatsApp pelo mesmo celular, corrigindo o formato (o 9): {r.por_variacao}",
        f"  WhatsApp pelo campo 'outros telefones' do ACMS: {r.pelo_outro_telefone}",
        f"  ligadas pelos seus contatos (nome igual, sem dúvida): {r.por_contato}",
        f"  com contatos parecidos para você escolher no dia: {r.com_sugestoes}",
        f"  sem WhatsApp e sem contato parecido: {r.sem_nada} (destes, sem telefone no cadastro: {r.sem_telefone})",
    ])


if __name__ == "__main__":
    from assessor.db import SessionLocal
    from assessor.main import obter_canal

    with SessionLocal() as sessao:
        print(texto(conferir(sessao, obter_canal(), gravar="--gravar" in sys.argv)))
