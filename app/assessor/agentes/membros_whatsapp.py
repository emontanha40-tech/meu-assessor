"""Texto do WhatsApp para as consultas de membros (só formatação: recebe o que `membros.dados_*` devolve)."""
from datetime import date

from assessor.comum import MESES
from assessor.pastoral.aniversarios import _telefone_legivel

MAX_LISTA = 40  # nomes por mensagem no grupo; os dados (para o aplicativo) trazem a lista completa


def ficha(p: dict) -> str:
    linhas = [f"*{p['nome']}* — {p['igreja']}"]
    if p["nascimento"]:
        linhas.append(f"• Nascimento: {date.fromisoformat(p['nascimento']):%d/%m/%Y} ({p['idade']} anos)")
    if p["whatsapp"]:
        linhas.append(f"• WhatsApp: {_telefone_legivel(p['whatsapp'])} — wa.me/{p['whatsapp']}")
    elif p["telefones_acms"]:
        linhas.append(f"• Telefone no ACMS: {p['telefones_acms']} (sem WhatsApp confirmado)")
    else:
        linhas.append("• Sem telefone no cadastro")
    if p["email"]:
        linhas.append(f"• E-mail: {p['email']}")
    if p["cargos"]:
        linhas.append("• Cargos: " + "; ".join(f"{c['cargo']} – {c['departamento']}"
                                              + (f" ({c['outra_igreja']})" if c["outra_igreja"] else "")
                                              for c in p["cargos"]))
    extras = [x for x in (p["situacao"], f"batismo {date.fromisoformat(p['batismo']):%d/%m/%Y}" if p["batismo"] else "")
              if x]
    if extras:
        linhas.append("• " + " · ".join(extras))
    if not p["e_membro"]:
        linhas.append("• Não é membro (só cargo distrital)")
    return "\n".join(linhas)


def pessoa(d: dict) -> str:
    if not d["achados"]:
        return f"Não achei ninguém com \"{d['pedido']}\" no cadastro."
    if d["pessoa"]:
        return ficha(d["pessoa"])
    if d["achados"] > 8:
        return f"Achei {d['achados']} pessoas com \"{d['pedido']}\". Me fala o sobrenome ou a igreja."
    opcoes = "\n".join(f"• {o['nome']} ({o['igreja']})" for o in d["opcoes"])
    return f"Achei {d['achados']} pessoas com \"{d['pedido']}\":\n{opcoes}\n\nDe qual você quer saber?"


def por_cargo(d: dict) -> str:
    if not d["valido"]:
        return "Não reconheci esse cargo. Exemplos: anciãos, diáconos, tesoureiro, diretor de jovens, professores."
    pessoas = d["pessoas"]
    if not pessoas:
        return f"Ninguém como {d['titulo'].lower()} em {d['onde']} no cadastro."
    plural = "pessoa" if len(pessoas) == 1 else "pessoas"
    saida = [f"*{d['titulo']} — {d['onde']}* ({len(pessoas)} {plural})"]
    for p in pessoas[:MAX_LISTA]:
        contato = _telefone_legivel(p["whatsapp"]) if p["whatsapp"] else "sem WhatsApp"
        igreja = f" ({p['igreja']})" if d["por_igreja"] else ""
        saida.append(f"\n*{p['nome']}*{igreja} · {contato}")
        for c in p["cargos"]:
            outra = f" ({c['outra_igreja']})" if d["por_igreja"] and c["outra_igreja"] else ""
            saida.append(f"   • {c['cargo']} – {c['departamento']}{outra}")
    if len(pessoas) > MAX_LISTA:
        saida.append(f"\n… e mais {len(pessoas) - MAX_LISTA} pessoas. Filtra por igreja ou cargo pra ver todos.")
    return "\n".join(saida)


def contar(d: dict) -> str:
    texto = f"*{d['total']}* {d['descricao']}."
    if d["por_classificacao"]:
        texto += "\n" + "\n".join(f"• {c['classificacao']}: {c['total']}" for c in d["por_classificacao"])
    return texto


def listar(d: dict) -> str:
    pessoas = d["pessoas"]
    if not pessoas:
        return f"Ninguém: 0 {d['descricao']}."
    linhas = [f"*{len(pessoas)} {d['descricao']}*"]
    linhas += [f"• {p['nome']}" + (f" ({p['igreja']})" if d["por_igreja"] else "") for p in pessoas[:MAX_LISTA]]
    if len(pessoas) > MAX_LISTA:
        linhas.append(f"… e mais {len(pessoas) - MAX_LISTA}. Filtra por igreja pra ver todos.")
    return "\n".join(linhas)


def aniversarios_do_mes(d: dict) -> str:
    nome_mes = MESES[d["mes"] - 1]
    onde = f" em {d['igreja']}" if d["igreja"] else ""
    if not d["aniversariantes"]:
        return f"Ninguém faz aniversário em {nome_mes}{onde}."
    linhas = [f"• {date.fromisoformat(a['data']):%d/%m} — {a['nome']} (faz {a['idade']}"
              + ("" if d["igreja"] else f", {a['igreja']}") + ")" for a in d["aniversariantes"]]
    return f"🎂 *Aniversariantes de {nome_mes}{onde}* ({len(linhas)})\n" + "\n".join(linhas)
