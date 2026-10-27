"""Texto do WhatsApp para as consultas de membros (só formatação: recebe o que `membros.dados_*` devolve)."""
from datetime import date

from assessor.comum import MESES, normalizar, telefone_legivel as _telefone_legivel

MAX_LISTA = 40  # nomes por mensagem no grupo; os dados (para o aplicativo) trazem a lista completa
MAX_DEPTOS = 10
MAX_CARGOS_DETALHE = 30  # cargos com linha própria; acima disso, nomes por departamento
MAX_LIDERES = 15  # liderança: acima disso, só a contagem por departamento (WhatsApp curto)
NL = chr(10)
SEM_LIDER = "departamentos da lista oficial sem líder no ACMS: "  # texto de liderancas.avisos_acms
APP_LIDERANCA = "📱 Lista completa, com contatos, no app Pastor One (ficha da igreja → Liderança)."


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


# Seções da lista de liderança (pedido do pastor, 27/10/2026: "mais categorizado", nada grudado)
SECAO_IGREJA = ("Ancionato/Diretoria", "Diretoria do grupo", "Diaconato", "Diaconisas", "Secretaria", "Tesouraria")
JOVENS = ("crianca", "adolescente", "aventureir", "desbravador", "jove", "universitari")
SECOES = (("⛪", "Liderança da igreja"), ("📖", "Escola Sabatina"), ("🧒", "Crianças e jovens"), ("🙌", "Ministérios"))
CARGO_DE_DIRETOR = ("diretor(a)", "diretor", "lider", "líder", "coordenador(a)")


def _secao(departamento: str) -> int:
    if departamento in SECAO_IGREJA:
        return 0
    if departamento == "Escola Sabatina":
        return 1
    return 2 if any(j in normalizar(departamento) for j in JOVENS) else 3


def _pessoa_linha(p: dict, d: dict, mostrar_cargo: bool, contato: bool) -> str:
    linha = f"• {p['nome']}"
    if d["por_igreja"] or p["outra_igreja"]:
        linha += f" ({p['igreja']})"
    if mostrar_cargo:
        linha += f" — {p['cargo']}"
    if contato:
        linha += " · " + (_telefone_legivel(p["whatsapp"]) if p["whatsapp"] else "sem WhatsApp")
    return linha


def por_cargo(d: dict) -> str:
    """Por área (liderança da igreja, Escola Sabatina, crianças e jovens, ministérios) e, dentro dela, por
    departamento do ACMS, sempre com o departamento certo (pedido do pastor, 27/10/2026). Um nome por linha e
    linha em branco entre os blocos. Até MAX_CARGOS_DETALHE cargos vai com o WhatsApp de cada um; acima disso,
    sem contatos (ficam no app) e o departamento de uma pessoa só vira uma linha. No fim, o que corrigir no ACMS."""
    if not d["valido"]:
        return "Não reconheci esse cargo. Exemplos: anciãos, diáconos, tesoureiro, diretor de jovens, professores."
    pessoas = d["pessoas"]
    if not pessoas:
        return (f"Ninguém como {d['titulo'].lower()} em {d['onde']} no cadastro do ACMS. Se existir, peça ao "
                "secretário da igreja para cadastrar o cargo no departamento certo.")
    plural = "pessoa" if len(pessoas) == 1 else "pessoas"
    saida = [f"*{d['titulo']} — {d['onde']}* ({len(pessoas)} {plural})"]
    total = sum(len(g["pessoas"]) for g in d["por_departamento"])
    detalhe = total <= MAX_CARGOS_DETALHE
    grupos = [[] for _ in SECOES]
    for g in d["por_departamento"]:
        grupos[_secao(g["departamento"])].append(g)
    varias_secoes = sum(1 for gs in grupos if gs) > 1
    for (icone, nome), gs in zip(SECOES, grupos):
        if not gs:
            continue
        blocos, linhas_soltas = [], []
        for g in gs:
            cargos = {p["cargo"] for p in g["pessoas"]}
            um_so = len(g["pessoas"]) == 1
            if um_so and not detalhe and _secao(g["departamento"]) >= 2:
                p = g["pessoas"][0]  # "• Comunicação — Fulano" (o cargo só se não for o de diretor)
                cargo = "" if normalizar(p["cargo"]) in map(normalizar, CARGO_DE_DIRETOR) else f" ({p['cargo']})"
                onde = f" ({p['igreja']})" if d["por_igreja"] or p["outra_igreja"] else ""
                linhas_soltas.append(f"• {g['departamento']} — {p['nome']}{onde}{cargo}")
                continue
            mostrar_cargo = detalhe or len(cargos) > 1 or um_so
            titulo = f"*{g['departamento']}*" + ("" if um_so else f" ({len(g['pessoas'])})")
            if not mostrar_cargo:  # todos com o mesmo cargo: o cargo vai no título, uma vez só
                titulo += f" — {next(iter(cargos))}"
            blocos.append(NL.join([titulo] + [_pessoa_linha(p, d, mostrar_cargo, detalhe) for p in g["pessoas"]]))
        if linhas_soltas:
            blocos.append(NL.join(linhas_soltas))
        if varias_secoes and not (len(gs) == 1 and gs[0]["departamento"] == nome):
            saida.append(f"\n{icone} *{nome.upper()}*")
        saida.append("\n" + "\n\n".join(blocos))
    if not detalhe:
        saida.append("\n" + APP_LIDERANCA)
    if d.get("avisos"):
        saida.append("\n⚠️ *Para corrigir no ACMS:*\n" + "\n".join(_aviso(a) for a in d["avisos"]))
    return "\n".join(saida)


def _aviso(a: str) -> str:
    """Lista de departamentos sem líder: um por linha, em vez de tudo grudado com vírgulas."""
    rotulo, _, lista = a.partition(SEM_LIDER)
    if rotulo or not lista:
        return f"• {a}"
    return "• Departamentos da lista oficial sem líder:" + "".join(f"\n   – {n}" for n in lista.split(", "))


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
