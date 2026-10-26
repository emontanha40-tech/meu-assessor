"""Aniversários dos membros: proposta diária no grupo e envio SÓ com comando do pastor, pessoa por pessoa.

A felicitação sai do WhatsApp do pastor, sem o prefixo do robô, como mensagem dele.
Nunca envia duas vezes à mesma pessoa no mesmo dia; quem não tem celular só aparece na lista.
As consultas têm a parte de dados (dados_*, para o aplicativo) e o texto em aniversarios_whatsapp.py.
"""
import random
import re
import time as _time
from calendar import isleap
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor.canais.base import Canal
from assessor.comum import telefone_legivel
from assessor.pastoral import aniversarios_whatsapp, contatos
from assessor.models import EnvioAniversario, Igreja, Membro, SugestaoContato

LETRAS = "abcd"

PAUSA_SEGUNDOS = (4, 9)  # entre um envio e outro, para não parecer disparo em massa
_dormir = _time.sleep  # substituído nos testes


def aniversariantes(s: Session, dia: date) -> list[Membro]:
    """Quem faz aniversário em `dia`. Nascidos em 29/02 são lembrados em 28/02 nos anos não bissextos."""
    pessoas = []
    for m in s.scalars(select(Membro).where(Membro.data_nascimento.is_not(None)).order_by(Membro.nome)):
        n = m.data_nascimento
        if (n.month, n.day) == (dia.month, dia.day) or (
                (n.month, n.day) == (2, 29) and not isleap(dia.year) and (dia.month, dia.day) == (2, 28)):
            pessoas.append(m)
    return pessoas


def numero_whatsapp(m: Membro) -> str:
    """Número internacional só com dígitos (55 + DDD + número), ou vazio se não der para confiar.
    O número já confirmado no WhatsApp (corrigido ou escolhido pelo pastor) tem prioridade sobre o do ACMS."""
    if m.wa_destino:
        return m.wa_destino
    if m.whatsapp and (achado := re.search(r"wa\.me/(\d{12,13})", m.whatsapp)):
        return achado.group(1)
    digitos = re.sub(r"\D", "", m.celular or "")
    return "55" + digitos if len(digitos) in (10, 11) else ""


# Texto definido pelo pastor em 24/10/2026. {nome} = primeiro nome da pessoa, em maiúsculas.
MODELO = """🎉 FELIZ ANIVERSÁRIO, {nome}!

Em nome da Igreja Adventista do Sétimo Dia, quero parabenizar você por mais um ano de vida!

Que este dia seja uma oportunidade de olhar para o passado com gratidão, viver o presente com propósito e refletir sobre o legado que está construindo para o futuro.

Que Deus continue guiando seus passos e fazendo de sua vida uma bênção para outras pessoas!

📖 “Ensina-nos a contar os nossos dias, para que alcancemos coração sábio.” — Salmos 90:12

Receba nosso carinho e nossas orações! 🙏🎂

Pr. Eduardo Montanha
Pastor Distrital — Cornélio Procópio
Igreja Adventista do Sétimo Dia"""


def texto_padrao(m: Membro) -> str:
    primeiro = m.nome.split()[0].upper() if m.nome else ""
    return MODELO.format(nome=primeiro)


def _igreja(s: Session, m: Membro) -> str:
    return s.get(Igreja, m.igreja_id).nome if m.igreja_id else "Distrito"


def _idade(m: Membro, dia: date) -> int:
    n = m.data_nascimento
    aniversario = (2, 28) if (n.month, n.day) == (2, 29) and not isleap(dia.year) else (n.month, n.day)
    return dia.year - n.year - ((dia.month, dia.day) < aniversario)


SEM_WHATSAPP = "número sem WhatsApp"
MOTIVO_DIVERGENTE = "número do ACMS diferente do contato do pastor"


def _indice_contatos(s: Session, canal: Canal | None):
    """Contatos do WhatsApp do pastor; None quando não dá para ler (aí segue sem essa conferência)."""
    if canal is None or not hasattr(canal, "listar_contatos"):
        return None
    try:
        return contatos.indice_contatos(s, canal)
    except Exception:  # noqa: BLE001 — falha na leitura dos contatos não pode travar a lista
        return None


def _verificar(canal: Canal | None, numeros: list[str]) -> dict[str, str | None] | None:
    """Confere no WhatsApp; None quando não dá para conferir (aí seguimos sem a checagem)."""
    if canal is None or not numeros or not hasattr(canal, "verificar_numeros"):
        return None
    try:
        return canal.verificar_numeros(numeros)
    except Exception:  # noqa: BLE001 — falha na checagem não pode travar a lista
        return None


def _motivo(erro: Exception) -> str:
    resposta = getattr(erro, "response", None)
    detalhe = resposta.text[:300] if resposta is not None else ""
    return f"{erro!r} {detalhe}".strip()[:1000]


def propostas_do_dia(s: Session, dia: date) -> list[EnvioAniversario]:
    return list(s.scalars(select(EnvioAniversario).where(EnvioAniversario.data == dia)
                          .order_by(EnvioAniversario.ordem)))


def propor(s: Session, dia: date, canal: Canal | None = None) -> str | None:
    """Cria (sem enviar) as felicitações do dia e devolve a lista para o grupo; None se ninguém faz aniversário.
    Com o canal, confere antes se cada número tem WhatsApp."""
    pessoas = aniversariantes(s, dia)
    if not pessoas:
        return None
    existentes = {e.membro_id: e for e in propostas_do_dia(s, dia)}
    proxima = max((e.ordem for e in existentes.values()), default=0) + 1
    novos = [m for m in pessoas if m.id not in existentes]
    conferidos = _verificar(canal, [n for m in novos if (n := numero_whatsapp(m))])
    indice = _indice_contatos(s, canal) if novos else None
    sem_celular, sem_whatsapp = [], []
    for m in novos:
        numero = numero_whatsapp(m)
        valido = bool(numero) and (conferidos is None or conferidos.get(numero) is not None)
        destino = (conferidos or {}).get(numero) or numero
        divergente = (contatos.contato_divergente(m, destino, indice)
                      if valido and indice and m.wa_fonte not in ("escolhido", "contato") else None)
        if divergente:  # o contato do pastor tem outro número: ele vê os dois e escolhe ('usar 1a')
            contatos.registrar_divergencia(s, m, divergente, destino)
            s.add(EnvioAniversario(membro_id=m.id, data=dia, ordem=proxima, texto=texto_padrao(m), status="escolher",
                                   erro=MOTIVO_DIVERGENTE))
            proxima += 1
        elif valido:
            s.add(EnvioAniversario(membro_id=m.id, data=dia, ordem=proxima, texto=texto_padrao(m)))
            proxima += 1
        elif _sugestoes(s, m):  # contatos parecidos no WhatsApp do pastor: ele escolhe ('usar 2b')
            s.add(EnvioAniversario(membro_id=m.id, data=dia, ordem=proxima, texto=texto_padrao(m), status="escolher"))
            proxima += 1
        elif not numero:
            sem_celular.append(m)
        else:
            sem_whatsapp.append(m)
    s.commit()
    return _texto_lista(s, dia, sem_celular, sem_whatsapp)


def _pessoa(s: Session, m: Membro, dia: date) -> dict:
    return {"id": m.id, "nome": m.nome, "igreja": _igreja(s, m), "idade": _idade(m, dia)}


def dados_lista_do_dia(s: Session, dia: date, sem_celular: list[Membro] | None = None,
                       sem_whatsapp: list[Membro] | None = None) -> dict:
    """A lista do dia, só dados: cada felicitação proposta (situação, texto próprio, contatos para escolher)
    e quem não tem como receber. Sem as listas (ex.: o aplicativo), quem ficou de fora é recalculado pelo cadastro."""
    propostas = propostas_do_dia(s, dia)
    if sem_celular is None and sem_whatsapp is None:
        com_proposta = {e.membro_id for e in propostas}
        resto = [m for m in aniversariantes(s, dia) if m.id not in com_proposta]
        sem_celular = [m for m in resto if not numero_whatsapp(m)]
        sem_whatsapp = [m for m in resto if numero_whatsapp(m)]
    itens = []
    for e in propostas:
        m = s.get(Membro, e.membro_id)
        itens.append({**_pessoa(s, m, dia), "ordem": e.ordem, "status": e.status,
                      "sem_whatsapp": e.status == "erro" and SEM_WHATSAPP in e.erro,
                      "motivo_escolha": ("numero_diferente" if e.erro.startswith(MOTIVO_DIVERGENTE) else "sem_whatsapp")
                      if e.status == "escolher" else None,
                      "texto_proprio": e.texto if e.status == "proposto" and e.texto != texto_padrao(m) else None,
                      "sugestoes": [{"letra": letra, "nome_contato": sug.nome_contato, "numero": sug.numero}
                                    for letra, sug in zip(LETRAS, _sugestoes(s, m))] if e.status == "escolher" else []})
    return {"data": dia.isoformat(), "propostas": itens,
            "sem_celular": [_pessoa(s, m, dia) for m in sem_celular or []],
            "sem_whatsapp": [_pessoa(s, m, dia) for m in sem_whatsapp or []],
            "pendentes": sum(1 for i in itens if i["status"] == "proposto"), "modelo": MODELO.format(nome="NOME")}


def _texto_lista(s: Session, dia: date, sem_celular: list[Membro] | None = None,
                 sem_whatsapp: list[Membro] | None = None) -> str:
    return aniversarios_whatsapp.lista_do_dia(dados_lista_do_dia(s, dia, sem_celular or [], sem_whatsapp or []))


def _por_ordem(s: Session, dia: date, texto: str) -> list[EnvioAniversario]:
    props = [e for e in propostas_do_dia(s, dia) if e.status == "proposto"]
    if "todos" in texto.lower():
        return props
    numeros = {int(n) for n in re.findall(r"\d+", texto)}
    return [e for e in props if e.ordem in numeros]


def enviar(s: Session, canal: Canal, dia: date, texto: str, avisar=None) -> str:
    alvo = _por_ordem(s, dia, texto)
    if not alvo:
        return "Não achei esses números entre as felicitações pendentes de hoje. Manda *aniversariantes* pra ver a lista."
    if avisar and len(alvo) > 1:
        avisar(f"Enviando {len(alvo)} felicitações, com uma pausa entre elas… 🎂")
    pessoas = {e.id: s.get(Membro, e.membro_id) for e in alvo}
    conferidos = _verificar(canal, [numero_whatsapp(m) for m in pessoas.values()])
    enviados, sem_whatsapp, falhas = [], [], []
    tentou = False
    for e in alvo:
        m = pessoas[e.id]
        numero = numero_whatsapp(m)
        destino = conferidos.get(numero) if conferidos is not None else numero
        if destino is None:
            e.status, e.erro = "erro", f"{SEM_WHATSAPP} ({numero})"
            sem_whatsapp.append(m.nome.split()[0])
            s.commit()
            continue
        if tentou:
            _dormir(random.uniform(*PAUSA_SEGUNDOS))
        tentou = True
        try:
            e.wa_id = canal.enviar_texto(destino, e.texto) or ""
            e.status, e.enviado_em, e.erro = "enviado", datetime.now(UTC), ""
            enviados.append(m.nome.split()[0])
        except Exception as erro:  # noqa: BLE001 — falha num envio não impede os outros
            e.status, e.erro = "erro", _motivo(erro)
            falhas.append(m.nome.split()[0])
        s.commit()  # um a um: se cair no meio, não reenvia o que já foi
    partes = []
    if enviados:
        partes.append(f"Pronto! Enviei pra {', '.join(enviados)}. 🎉")
    if sem_whatsapp:
        partes.append(f"⚠️ {', '.join(sem_whatsapp)}: o número do cadastro não tem WhatsApp. Melhor ligar — "
                      "e vale atualizar o telefone no ACMS.")
    if falhas:
        partes.append(f"⚠️ Não consegui enviar pra {', '.join(falhas)} (o WhatsApp recusou). Ficou anotado.")
    return "\n".join(partes)


def _sugestoes(s: Session, m: Membro) -> list[SugestaoContato]:
    return list(s.scalars(select(SugestaoContato).where(SugestaoContato.membro_id == m.id,
                                                        SugestaoContato.status == "pendente")
                          .order_by(SugestaoContato.pontuacao.desc(), SugestaoContato.id).limit(len(LETRAS))))


_telefone_legivel = telefone_legivel  # nome antigo, usado por outros módulos


def usar(s: Session, dia: date, ordem: int, escolha: str) -> str:
    """Liga a pessoa ao contato escolhido (vale para sempre) e deixa a felicitação pronta para enviar."""
    e = next((x for x in propostas_do_dia(s, dia) if x.ordem == ordem and x.status == "escolher"), None)
    if e is None:
        return f"A {ordem} não está esperando escolha de contato hoje."
    m = s.get(Membro, e.membro_id)
    sugestoes = _sugestoes(s, m)
    if escolha == "nenhum":
        for sug in sugestoes:
            sug.status = "descartada"
        e.status = "pulado"
        s.commit()
        return f"Beleza, nenhum é a {m.nome.split()[0]}. Melhor ligar — e vale atualizar o telefone no ACMS."
    indice = LETRAS.find(escolha)
    if indice < 0 or indice >= len(sugestoes):
        return f"Não tem a opção {escolha} pra {ordem}. Manda *aniversariantes* pra ver as opções."
    escolhida = sugestoes[indice]
    for sug in sugestoes:
        sug.status = "escolhida" if sug is escolhida else "descartada"
    m.wa_destino, m.wa_fonte = escolhida.numero, "escolhido"
    e.status, e.erro = "proposto", ""
    s.commit()
    if escolhida.nome_contato == contatos.ROTULO_ACMS:
        return (f"Pronto: {m.nome.split()[0]} fica com o número do cadastro do ACMS (vale pros próximos anos também). "
                f"Pra mandar a felicitação: *enviar {ordem}*.")
    return (f"Pronto: liguei {m.nome.split()[0]} ao seu contato \"{escolhida.nome_contato}\" "
            f"(vale pros próximos anos também). Pra mandar a felicitação: *enviar {ordem}*.")


def pular(s: Session, dia: date, texto: str) -> str:
    alvo = _por_ordem(s, dia, texto)
    if not alvo:
        return "Não achei esses números entre as felicitações pendentes de hoje."
    for e in alvo:
        e.status = "pulado"
    s.commit()
    return "Beleza, não vou enviar pra " + ", ".join(s.get(Membro, e.membro_id).nome.split()[0] for e in alvo) + "."


def mudar(s: Session, dia: date, ordem: int, novo_texto: str) -> str:
    e = next((x for x in propostas_do_dia(s, dia) if x.ordem == ordem and x.status == "proposto"), None)
    if e is None:
        return f"Não achei a felicitação {ordem} pendente de hoje."
    e.texto = novo_texto.strip()[:1000]
    s.commit()
    return f"Mudei a {ordem}. Vai assim:\n_{e.texto}_\n\nPra mandar: *enviar {ordem}*."


def dados_semana(s: Session, hoje: date, dias: int = 7) -> dict:
    return {"hoje": hoje.isoformat(), "dias": dias,
            "aniversariantes": [{**_pessoa(s, m, d), "data": d.isoformat()}
                                for d in (hoje + timedelta(i) for i in range(dias)) for m in aniversariantes(s, d)]}


def semana(s: Session, hoje: date, dias: int = 7) -> str:
    return aniversarios_whatsapp.semana(dados_semana(s, hoje, dias))


def reabrir_por_numero_errado(s: Session, canal: Canal, dia: date, ordem: int) -> str:
    """Felicitação que já foi para um número diferente do contato do pastor: volta para ele escolher o número
    ('usar Na') e só sai de novo com 'enviar N'. Fica registrado para onde tinha ido."""
    e = next((x for x in propostas_do_dia(s, dia) if x.ordem == ordem and x.status == "enviado"), None)
    if e is None:
        return f"A {ordem} de hoje não está como enviada."
    m = s.get(Membro, e.membro_id)
    indice = _indice_contatos(s, canal)
    usado = m.wa_destino or numero_whatsapp(m)
    divergente = contatos.contato_divergente(m, usado, indice) if indice else None
    if divergente is None:
        return f"Não achei um contato seu de {m.nome.split()[0]} com número diferente do que foi usado."
    contatos.registrar_divergencia(s, m, divergente, usado)
    e.status, e.erro = "escolher", f"{MOTIVO_DIVERGENTE} (antes enviada para o final {usado[-4:]}, id {e.wa_id})"
    e.wa_id, e.enviado_em = "", None
    s.commit()
    return _texto_lista(s, dia)
