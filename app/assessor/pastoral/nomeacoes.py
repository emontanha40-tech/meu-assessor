"""Assistente da Comissão de Nomeações (aprovado pelo pastor, 28/10/2026).

Para cada igreja: os cargos da "Relação de Oficiais Padrão" (formulário da Associação; aqui só a estrutura, nenhum
nome), quem ocupa cada um hoje no ACMS, o que está vago, os pontos do Manual da Igreja que valem para a comissão e
alguns cruzamentos (acúmulo de cargos, líder não frequente; fidelidade só como dado 🔒). Só consulta: nada é votado
nem alterado aqui. Igreja organizada e grupo têm quadros diferentes (Manual 2025, cap. 5, p. 42).
"""
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from assessor.comum import normalizar
from assessor.models import FidelidadeMembro, Igreja, Lider, Membro


@dataclass(frozen=True)
class Cargo:
    nome: str  # como aparece na Relação de Oficiais Padrão
    departamentos: tuple[str, ...]  # departamentos do ACMS onde procurar quem ocupa
    tipo: str  # que cargo do ACMS conta: titular | associado | secretario | tesoureiro | chefe | membro |
    #            professor | equipe | distrital | qualquer
    so: str = ""  # "" = igreja e grupo; "igreja" = só igreja organizada; "grupo" = só grupo


ANC = ("Ancionato/Diretoria",)
JOVEM = ("Ministério Jovem", "Sociedade de Jovens Adventistas")
CRIANCA = ("Ministério da Criança", "CHILDREN'S MINISTRIES")
MULHER = ("Ministério da Mulher", "WOMEN'S MINISTRIES")
MUSICA = ("Ministério da Música", "Coral", "Adoração")

# A Relação de Oficiais Padrão, seção por seção (cargos "Teen", "Distrital" de departamento e professores por classe
# não existem no ACMS: ficam para a comissão preencher, e o quadro avisa isso)
SECOES: tuple[tuple[str, tuple[tuple[str, tuple[Cargo, ...]], ...]], ...] = (
    ("Administração", (
        ("Ancionato", (Cargo("Anciãos / Anciãs", ANC, "qualquer", "igreja"),
                       Cargo("Diretor(a) do grupo", ANC, "qualquer", "grupo"))),
        ("Secretaria", (Cargo("Secretário(a) distrital", ("Secretaria",), "distrital"),
                        Cargo("Secretário(a) da igreja", ("Secretaria",), "secretario"),
                        Cargo("Secretário(a) associado(a)", ("Secretaria",), "associado"))),
        ("Tesouraria", (Cargo("Tesoureiro(a)", ("Tesouraria",), "tesoureiro"),
                        Cargo("Tesoureiro(a) associado(a)", ("Tesouraria",), "associado"),
                        Cargo("Patrimônio", ("Patrimonial",), "qualquer"))),
        ("Mordomia Cristã", (Cargo("Diretor(a)", ("Mordomia Cristã",), "titular"),
                             Cargo("Diretor(a) associado(a)", ("Mordomia Cristã",), "associado"))),
    )),
    ("Diaconato", (
        ("Diaconato", (Cargo("Primeiro diácono", ("Diaconato",), "chefe", "igreja"),
                       Cargo("Diáconos", ("Diaconato",), "membro", "igreja"),
                       Cargo("Primeira diaconisa", ("Diaconisas",), "chefe", "igreja"),
                       Cargo("Diaconisas", ("Diaconisas",), "membro", "igreja"),
                       Cargo("Assistentes do grupo", ("Diaconato", "Diaconisas"), "qualquer", "grupo"))),
    )),
    ("Novas Gerações", (
        ("Ministério da Criança", (Cargo("Coordenador(a)", CRIANCA, "titular"),
                                   Cargo("Coordenador(a) associado(a)", CRIANCA, "associado"))),
        ("Ministério dos Adolescentes", (Cargo("Coordenador(a)", ("Ministério dos Adolescentes",), "titular"),
                                         Cargo("Coordenador(a) associado(a)", ("Ministério dos Adolescentes",),
                                               "associado"))),
        ("Ministério Jovem", (Cargo("Diretor(a)", JOVEM, "titular"),
                              Cargo("Diretor(a) associado(a)", JOVEM, "associado"))),
        ("Clube de Aventureiros", (Cargo("Diretor(a)", ("Clube de Aventureiros",), "titular"),
                                   Cargo("Diretor(a) associado(a)", ("Clube de Aventureiros",), "associado"))),
        ("Clube de Desbravadores", (Cargo("Diretor(a)", ("Clube de Desbravadores",), "titular"),
                                    Cargo("Diretor(a) associado(a)", ("Clube de Desbravadores",), "associado"))),
    )),
    ("Escola Sabatina", (
        ("Escola Sabatina", (Cargo("Diretor(a)", ("Escola Sabatina",), "titular"),
                             Cargo("Diretor(a) associado(a)", ("Escola Sabatina",), "associado"),
                             Cargo("Secretário(a)", ("Escola Sabatina",), "secretario"),
                             Cargo("Professores(as)", ("Escola Sabatina",), "professor"))),
    )),
    ("Ministério Pessoal e Evangelismo", (
        ("Ministério Pessoal", (Cargo("Diretor(a)", ("Ministério Pessoal",), "titular"),
                                Cargo("Diretor(a) associado(a)", ("Ministério Pessoal",), "associado"))),
        ("Evangelismo", (Cargo("Diretor(a)", ("Evangelismo",), "titular"),
                         Cargo("Diretor(a) associado(a)", ("Evangelismo",), "associado"),
                         Cargo("Secretário(a)", ("Evangelismo",), "secretario"))),
        ("Ação Solidária Adventista", (Cargo("Diretor(a)", ("Ação Solidária Adventista (ASA)", "ADRA"), "titular"),
                                       Cargo("Diretor(a) associado(a)", ("Ação Solidária Adventista (ASA)", "ADRA"),
                                             "associado"))),
        ("Ministério da Recepção", (Cargo("Líder", ("Ministério da Recepção",), "titular"),
                                    Cargo("Diretor(a) associado(a)", ("Ministério da Recepção",), "associado"),
                                    Cargo("Equipe", ("Ministério da Recepção",), "equipe"))),
    )),
    ("Ministérios", (
        ("Ministério da Saúde", (Cargo("Diretor(a)", ("Ministério da Saúde",), "titular"),
                                 Cargo("Diretor(a) associado(a)", ("Ministério da Saúde",), "associado"))),
        ("Ministério das Possibilidades", (Cargo("Diretor(a)", ("Ministério das Possibilidades",), "titular"),
                                           Cargo("Diretor(a) associado(a)", ("Ministério das Possibilidades",),
                                                 "associado"))),
        ("Ministério da Família", (Cargo("Casal diretor", ("Ministério da Família",), "titular"),
                                   Cargo("Casal associado", ("Ministério da Família",), "associado"))),
        ("Ministério do Homem", (Cargo("Diretor", ("Ministério do Homem",), "titular"),
                                 Cargo("Diretor associado", ("Ministério do Homem",), "associado"))),
        ("Ministério da Mulher", (Cargo("Diretora", MULHER, "titular"),
                                  Cargo("Diretora associada", MULHER, "associado"))),
        ("Ministério da Música", (Cargo("Diretor(a)", MUSICA, "titular"),
                                  Cargo("Diretor(a) associado(a)", MUSICA, "associado"))),
        ("Comunicação", (Cargo("Diretor(a)", ("Comunicação",), "titular"),
                         Cargo("Diretor(a) associado(a)", ("Comunicação",), "associado"))),
        ("Sonoplastia", (Cargo("Diretor(a)", ("Sonoplastia",), "titular"),
                         Cargo("Diretor(a) associado(a)", ("Sonoplastia",), "associado"),
                         Cargo("Equipe", ("Sonoplastia",), "equipe"))),
    )),
)

FORA_DO_ACMS = ("cargos Teen (ancião, secretário, tesoureiro, diácono e discípulo Teen), distritais de cada "
                "departamento, professores por classe da Escola Sabatina infantil e redes sociais")

# Pontos do Manual da Igreja (edição 2025) para a comissão — páginas conferidas no texto do Manual
MANUAL = (
    ("Mandato", "O mandato dos oficiais é de um ano, ou dois se a igreja votar em Reunião Administrativa; em casos "
                "excepcionais, com a Associação, pode ser estendido por mais um ano. Não é aconselhável servir "
                "indefinidamente no mesmo cargo.", (82, 83)),
    ("Fidelidade", "Ninguém deve permanecer como líder da igreja se não estiver em conformidade com o padrão de "
                   "liderança fiel na devolução do dízimo.", (152,)),
    ("Comissão de nomeações", "Os oficiais são eleitos por uma comissão de nomeações; só membros em situação regular "
                              "podem compor a comissão.", (124, 126)),
)
MANUAL_GRUPO = ("Grupo", "Em grupo não há ordenação: diáconos e diaconisas não são eleitos; a congregação vota "
                         "\"assistentes do grupo\". O grupo é dirigido por um diretor.", (42,))
MUITOS_CARGOS = 4  # a partir daqui, o quadro aponta o acúmulo


def _conta(cargo_acms: str, tipo: str) -> bool:
    c = normalizar(cargo_acms)
    associado = "associad" in c
    if tipo == "qualquer":
        return True
    if tipo == "associado":
        return associado
    if tipo == "distrital":
        return "distrit" in c
    if tipo == "secretario":
        return "secretari" in c and not associado and "distrit" not in c
    if tipo == "tesoureiro":
        return "tesoureir" in c and not associado
    if tipo == "chefe":
        return "chefe" in c
    if tipo == "membro":
        return "chefe" not in c
    if tipo == "professor":
        return "professor" in c
    if tipo == "equipe":
        return any(p in c for p in ("colaborador", "recepcionista", "membro", "equipe"))
    # titular: quem dirige (diretor, coordenador, líder), sem ser associado
    return any(p in c for p in ("diretor", "coordenador", "lider")) and not associado


def dados_quadro(s: Session, igreja: Igreja) -> dict:
    """O quadro de nomeações de uma igreja, só dados (WhatsApp, app e PDF)."""
    tipo = igreja.tipo or "igreja"
    lideres = list(s.scalars(select(Lider).where(Lider.igreja_id == igreja.id)))
    membros = {m.id: m for m in s.scalars(select(Membro).where(Membro.id.in_({l.membro_id for l in lideres})))}
    igrejas = {i.id: i.nome for i in s.scalars(select(Igreja))}
    por_pessoa: dict[int, list[str]] = {}
    secoes, total, preenchidos = [], 0, 0
    for secao, departamentos in SECOES:
        deps_out = []
        for depto, cargos in departamentos:
            cargos_out = []
            for c in cargos:
                if c.so and c.so != tipo:
                    continue
                alvo = {normalizar(d) for d in c.departamentos}
                ocupantes = []
                for l in lideres:
                    if normalizar(l.departamento or "") in alvo and _conta(l.cargo, c.tipo):
                        m = membros.get(l.membro_id)
                        if m is None or any(o["id"] == m.id for o in ocupantes):
                            continue
                        ocupantes.append({"id": m.id, "nome": m.nome, "cargo_acms": l.cargo,
                                          "frequente": (m.classificacao or "").startswith("1."),
                                          "classificacao": m.classificacao or "",
                                          "outra_igreja": igrejas.get(m.igreja_id) if m.igreja_id != igreja.id else None,
                                          "whatsapp": m.wa_destino or None})
                        por_pessoa.setdefault(m.id, []).append(f"{depto}: {c.nome}")
                total += 1
                preenchidos += bool(ocupantes)
                cargos_out.append({"cargo": c.nome, "ocupantes": ocupantes, "vago": not ocupantes})
            if cargos_out:
                deps_out.append({"departamento": depto, "cargos": cargos_out})
        secoes.append({"secao": secao, "departamentos": deps_out})
    nomes = {m.id: m.nome for m in membros.values()}
    atencao = {
        "acumulo": [{"nome": nomes[i], "cargos": cs} for i, cs in sorted(por_pessoa.items(), key=lambda x: -len(x[1]))
                    if len(cs) >= MUITOS_CARGOS],
        "nao_frequentes": sorted({o["nome"] + (f" ({o['classificacao'].split('. ', 1)[-1]})" if o["classificacao"] else "")
                                  for sec in secoes for d in sec["departamentos"] for c in d["cargos"]
                                  for o in c["ocupantes"] if not o["frequente"] and not o["outra_igreja"]}),
    }
    vagos = [f"{d['departamento']}: {c['cargo']}" for sec in secoes for d in sec["departamentos"] for c in d["cargos"]
             if c["vago"]]
    manual = list(MANUAL) + ([MANUAL_GRUPO] if tipo == "grupo" else [])
    return {"igreja": {"id": igreja.id, "nome": igreja.nome, "tipo": tipo}, "secoes": secoes, "total": total,
            "preenchidos": preenchidos, "vagos": vagos, "atencao": atencao, "fora_do_acms": FORA_DO_ACMS,
            "manual": [{"tema": t, "texto": x, "paginas": list(p)} for t, x, p in manual],
            "fonte": "ACMS (cargos atuais) + Relação de Oficiais Padrão + Manual da Igreja 2025"}


def dados_fidelidade_lideres(s: Session, igreja: Igreja) -> dict:
    """🔒 Regularidade no dízimo de quem ocupa cargo (meses com lançamento em 12, nunca valores). Só o pastor."""
    from assessor.mordomia import fidelidade
    ids = {l.membro_id for l in s.scalars(select(Lider).where(Lider.igreja_id == igreja.id))}
    periodo = s.scalar(select(func.max(FidelidadeMembro.periodo)).where(FidelidadeMembro.tipo == "dizimo"))
    meses = {f.membro_id: f.meses for f in s.scalars(select(FidelidadeMembro).where(
        FidelidadeMembro.tipo == "dizimo", FidelidadeMembro.periodo == periodo, FidelidadeMembro.membro_id.in_(ids)))}
    lideres = []
    for m in s.scalars(select(Membro).where(Membro.id.in_(ids)).order_by(Membro.nome)):
        n = meses.get(m.id, 0)
        lideres.append({"nome": m.nome, "meses": n, "categoria": fidelidade.categoria(n)})
    return {"igreja": igreja.nome, "periodo": periodo, "lideres": lideres,
            "abaixo_de_4": [l["nome"] for l in lideres if l["meses"] < 4],
            "nota": "Só regularidade (meses com lançamento em 12), nunca valores. Ausência de registro não "
                    "significa ausência de contribuição: converse antes de concluir (Manual, p. 152)."}


# ---------------- WhatsApp (curto: o quadro completo fica no app) ----------------

MAX_VAGOS = 8


def texto_quadro(d: dict) -> str:
    ig = d["igreja"]
    rotulo = "grupo" if ig["tipo"] == "grupo" else "igreja organizada"
    linhas = [f"🗳️ *Nomeações — {ig['nome']}* ({rotulo})",
              f"✅ {d['preenchidos']} de {d['total']} cargos com ocupante no ACMS · ⚠️ {len(d['vagos'])} vagos"]
    if d["vagos"]:
        mais = f" … e mais {len(d['vagos']) - MAX_VAGOS}" if len(d["vagos"]) > MAX_VAGOS else ""
        linhas.append("Vagos: " + "; ".join(d["vagos"][:MAX_VAGOS]) + mais)
    if d["atencao"]["acumulo"]:
        linhas.append("👥 Acumulam cargos: " + ", ".join(f"{a['nome'].split()[0]} ({len(a['cargos'])})"
                                                       for a in d["atencao"]["acumulo"]))
    if d["atencao"]["nao_frequentes"]:
        linhas.append("🔎 Líderes não frequentes no ACMS: " + ", ".join(d["atencao"]["nao_frequentes"]))
    linhas.append("📖 Manual: " + " · ".join(f"{m['tema'].lower()} (p. {', '.join(map(str, m['paginas']))})"
                                            for m in d["manual"]))
    linhas.append("📱 Quadro completo, fidelidade dos líderes 🔒 e a Relação em PDF no app (aba Nomeações).")
    return "\n".join(linhas)


def texto_distrito(quadros: list[dict]) -> str:
    linhas = ["🗳️ *Nomeações — distrito* (cargos com ocupante no ACMS)"]
    linhas += [f"• {d['igreja']['nome']} ({'grupo' if d['igreja']['tipo'] == 'grupo' else 'igreja'}): "
               f"{d['preenchidos']}/{d['total']} · {len(d['vagos'])} vagos" for d in quadros]
    linhas.append("Uma igreja só: *nomeações de Sertaneja*. 📱 Quadro completo no app (aba Nomeações).")
    return "\n".join(linhas)
