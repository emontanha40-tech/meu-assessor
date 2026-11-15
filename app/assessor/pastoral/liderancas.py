"""Perguntas sobre a liderança das igrejas, entendidas direto pelo código (rápido, sem gastar a IA).

Regra do pastor (26/10/2026): pediu um grupo ("anciãos", "diáconos", "tesoureiro"…) → vem SÓ aquele grupo;
pediu "liderança", "líderes" ou "oficiais" → vem todo mundo. Vale para texto e áudio, com linguagem livre.

As categorias seguem os DEPARTAMENTOS do ACMS (ex.: "anciãos" = Ancionato/Diretoria inteiro, porque em algumas
igrejas o ancião está como "Diretor(a)" desse departamento). "Diretor de X" traz só o diretor (sem associados).
"""
import re
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor.comum import igreja_por_nome, normalizar
from assessor.models import Igreja, Preferencia


@dataclass(frozen=True)
class Categoria:
    codigo: str
    titulo: str
    departamentos: tuple[str, ...]
    forte: str  # palavras que sozinhas já indicam o grupo (regex sobre o texto sem acento)
    fraco: str = ""  # nome do departamento: só vale junto de "diretor", "líder", "quem cuida"…


CATEGORIAS = (
    Categoria("anciaos", "Anciãos", ("Ancionato/Diretoria",), r"\b(ancia\w*|ancio\w*|ansia\w*|ancionato)\b"),
    Categoria("diaconisas", "Diaconisas", ("Diaconisas",), r"\bdiaconisa\w*\b"),
    Categoria("diaconos", "Diáconos", ("Diaconato",), r"\b(diacono\w*|diaconato)\b"),
    Categoria("tesoureiros", "Tesouraria", ("Tesouraria",), r"\b(tesoureir\w*|tesouraria)\b"),
    Categoria("secretarios", "Secretaria", ("Secretaria",), r"\bsecretari[oa]s?\b(?! d[ao] (escola|associacao|anp))"),
    Categoria("professores", "Escola Sabatina", ("Escola Sabatina",), r"\bprofess(or|ora|ores|oras)\b",
              r"\bescola sabatina\b"),
    Categoria("recepcao", "Recepção", ("Ministério da Recepção",), r"\brecepcionist\w*\b", r"\brecepcao\b"),
    Categoria("jovens", "Jovens", ("Sociedade de Jovens Adventistas", "Ministério Jovem"), r"\bjovens? adventistas?\b",
              r"\b(jovens?|ja)\b"),
    Categoria("adolescentes", "Adolescentes", ("Ministério dos Adolescentes",), r"$^", r"\badolescentes?\b"),
    Categoria("desbravadores", "Desbravadores", ("Clube de Desbravadores",), r"\bdesbravador\w*\b"),
    Categoria("aventureiros", "Aventureiros", ("Clube de Aventureiros",), r"\baventureir\w*\b"),
    Categoria("criancas", "Ministério da Criança", ("CHILDREN'S MINISTRIES",), r"$^", r"\b(criancas?|infantil)\b"),
    Categoria("mulheres", "Ministério da Mulher", ("WOMEN'S MINISTRIES",), r"$^", r"\b(mulher|mulheres)\b"),
    Categoria("familia", "Ministério da Família", ("Ministério da Família",), r"$^", r"\bfamilia\b"),
    Categoria("musica", "Música", ("Ministério da Música", "Coral"), r"\b(coral|regente)\b", r"\b(musica|louvor)\b"),
    Categoria("sonoplastia", "Sonoplastia", ("Sonoplastia",), r"\bsonoplast\w*\b"),
    Categoria("comunicacao", "Comunicação", ("Comunicação",), r"$^", r"\bcomunicacao\b"),
    Categoria("saude", "Ministério da Saúde", ("Ministério da Saúde",), r"$^", r"\bsaude\b"),
    Categoria("pessoal", "Ministério Pessoal", ("Ministério Pessoal",), r"$^", r"\bministerio pessoal\b"),
    Categoria("adoracao", "Adoração", ("Adoração",), r"$^", r"\badoracao\b"),
    Categoria("asa", "Ação Solidária (ASA)", ("Ação Solidária Adventista (ASA)",), r"\basa\b",
              r"\bacao solidaria\b"),
    Categoria("mordomia", "Mordomia Cristã", ("Mordomia Cristã",), r"$^", r"\bmordomia\b"),
    Categoria("evangelismo", "Evangelismo", ("Evangelismo",), r"$^", r"\bevangelismo\b"),
    Categoria("adra", "ADRA", ("ADRA",), r"\badra\b"),
    Categoria("publicacoes", "Publicações", ("Ministério de Publicações e Espírito de Profecia",), r"$^",
              r"\bpublicac\w*\b"),
    Categoria("patrimonio", "Patrimônio", ("Patrimonial",), r"$^", r"\bpatrimoni\w*\b"),
)
PAPEL = r"\b(diretor\w*|lider\w*|responsave\w*|coordenador\w*|quem cuida|quem dirige|quem lidera|equipe)\b"
SO_DIRETOR = r"\b(diretor|diretora|lider|responsavel)\b(?! associad)"
TODOS = r"\b(liderancas?|lideres|oficiais|todos os cargos|cargos da igreja|quem tem cargo)\b"
# Outros assuntos que só citam um cargo de passagem: deixa com o fluxo normal (IA)
OUTRO_ASSUNTO = (r"\b(aniversari\w*|fidelidade|dizim\w*|ofert\w*|visit\w*|agenda|marca\w*|reuniao|estudo\w*|"
                 r"engajad\w*|indicador\w*|power bi|boletim|pontos|telefone d[oa] |contato d[oa] )")
CARGOS_DIRETOR = ("Diretor", "Diretor(a)", "Líder", "Coordenador(a)")


# ---------------- nomes do ACMS: português, um jeito só de escrever (o original fica no dado) ----------------
# Pedido do pastor (27/10/2026): liderança sempre com o departamento certo do ACMS, por categoria, sem termo em
# inglês nem cargo escrito de dois jeitos. Nome novo que aparecer no ACMS e não estiver aqui sai como veio.
ROTULO_DEPARTAMENTO = {"CHILDREN'S MINISTRIES": "Ministério da Criança", "WOMEN'S MINISTRIES": "Ministério da Mulher",
                       "YOUTH MINISTRIES": "Ministério Jovem", "FAMILY MINISTRIES": "Ministério da Família",
                       "HEALTH MINISTRIES": "Ministério da Saúde", "MEN'S MINISTRIES": "Ministério do Homem"}
ROTULO_CARGO = {"Diretor": "Diretor(a)", "Diretor associado": "Diretor(a) Associado(a)",
                "Secretário": "Secretário(a)", "Professor(a) Associado": "Professor(a) Associado(a)",
                "Coordenador": "Coordenador(a)", "Tesoureiro": "Tesoureiro(a)",
                "DISTRICT SECRETARY, COORDINATING": "Secretário(a) distrital (coordenação)",
                "DISTRICT SECRETARY, EDITING": "Secretário(a) distrital (edição)",
                "DISTRICT SECRETARY": "Secretário(a) distrital"}
# os departamentos centrais da igreja vêm primeiro; o resto em ordem alfabética
DIRETORIA_GRUPO = "Diretoria do grupo"  # o Ancionato/Diretoria de um grupo: dirigido por um diretor (cargo certo)
ORDEM_DEPARTAMENTOS = ("Ancionato/Diretoria", DIRETORIA_GRUPO, "Diaconato", "Diaconisas", "Secretaria", "Tesouraria",
                       "Escola Sabatina")
# o mínimo que toda igreja organizada tem no ACMS (para avisar o que falta cadastrar)
ESSENCIAIS = {"Ancionato/Diretoria": "ancião", "Secretaria": "secretário(a)", "Tesouraria": "tesoureiro(a)",
              "Diaconato": "diácono", "Diaconisas": "diaconisa", "Escola Sabatina": "diretor(a) da Escola Sabatina"}
# Grupo: dirigido por diretor; não elege diáconos nem diaconisas (não há ordenação em grupo — Manual da Igreja
# 2025, cap. 5, p. 42: a congregação vota "assistentes do grupo").
ESSENCIAIS_GRUPO = {"Ancionato/Diretoria": "diretor(a) do grupo", "Secretaria": "secretário(a)",
                    "Tesouraria": "tesoureiro(a)", "Escola Sabatina": "diretor(a) da Escola Sabatina"}
# Departamentos da "Relação de Oficiais Padrão" (formulário da Associação, em branco, em
# app/dados/conhecimento/relacao-oficiais-padrao.pdf) → nomes que o ACMS usa. Serve para mostrar quais
# departamentos estão sem líder cadastrado.
DEPARTAMENTOS_OFICIAIS = {
    "Mordomia Cristã": ("Mordomia Cristã",), "Ministério da Criança": ("Ministério da Criança", "CHILDREN'S MINISTRIES"),
    "Ministério dos Adolescentes": ("Ministério dos Adolescentes",),
    "Ministério Jovem": ("Ministério Jovem", "Sociedade de Jovens Adventistas"),
    "Clube de Aventureiros": ("Clube de Aventureiros",), "Clube de Desbravadores": ("Clube de Desbravadores",),
    "Ministério Pessoal": ("Ministério Pessoal",), "Evangelismo": ("Evangelismo",),
    "Ação Solidária Adventista": ("Ação Solidária Adventista (ASA)", "ADRA"),
    "Ministério da Recepção": ("Ministério da Recepção",), "Ministério da Saúde": ("Ministério da Saúde",),
    "Ministério das Possibilidades": ("Ministério das Possibilidades",),
    "Ministério da Família": ("Ministério da Família",), "Ministério do Homem": ("Ministério do Homem",),
    "Ministério da Mulher": ("Ministério da Mulher", "WOMEN'S MINISTRIES"),
    "Ministério da Música": ("Ministério da Música", "Coral", "Adoração"), "Comunicação": ("Comunicação",),
    "Sonoplastia": ("Sonoplastia",)}


def rotulo_departamento(d: str, tipo_igreja: str = "") -> str:
    """Em grupo, o Ancionato/Diretoria é a "Diretoria do grupo" (regra do pastor, 28/10/2026)."""
    d = (d or "").strip()
    if d == "Ancionato/Diretoria" and tipo_igreja == "grupo":
        return DIRETORIA_GRUPO
    return ROTULO_DEPARTAMENTO.get(d.upper(), d) or "Sem departamento"


def rotulo_cargo(c: str) -> str:
    c = (c or "").strip()
    return ROTULO_CARGO.get(c, ROTULO_CARGO.get(c.upper(), c)) or "Sem cargo"


def ordem_departamento(d: str) -> tuple:
    return (ORDEM_DEPARTAMENTOS.index(d) if d in ORDEM_DEPARTAMENTOS else len(ORDEM_DEPARTAMENTOS), normalizar(d))


def avisos_acms(pessoas: list[dict], todos: bool, onde: str, tipo_onde: str = "") -> list[str]:
    """O que parece errado ou faltando no ACMS, para o pastor pedir a correção ao secretário da igreja.
    Grupo: "Diretor(a)" na Diretoria é o certo; igreja organizada: o esperado é ancião."""
    avisos = []
    if todos and onde != "distrito":
        tem = {c["departamento_acms"] for p in pessoas for c in p["cargos"]}
        essenciais = ESSENCIAIS_GRUPO if tipo_onde == "grupo" else ESSENCIAIS
        faltam = [rotulo for dep, rotulo in essenciais.items() if dep not in tem]
        if faltam:
            avisos.append(f"{onde}: não há no ACMS {' nem '.join(faltam) if len(faltam) == 2 else ', '.join(faltam)} "
                          "— se existir, peça ao secretário para cadastrar")
        tem_norm = {normalizar(d) for d in tem}
        sem_lider = [nome for nome, nomes_acms in DEPARTAMENTOS_OFICIAIS.items()
                     if not any(normalizar(n) in tem_norm for n in nomes_acms)]
        if sem_lider:
            avisos.append(f"departamentos da lista oficial sem líder no ACMS: {', '.join(sem_lider)}")
    for p in pessoas:
        for c in p["cargos"]:
            if (c["departamento_acms"] == "Ancionato/Diretoria" and c.get("tipo_igreja") == "igreja"
                    and "anci" not in normalizar(c["cargo_acms"])):
                avisos.append(f"{p['nome']} está no Ancionato como \"{c['cargo']}\"; se for ancião, o cargo certo "
                              "no ACMS é Ancião(ã)")
            if not c["departamento_acms"].strip():
                avisos.append(f"{p['nome']}: cargo \"{c['cargo']}\" sem departamento no ACMS")
    return list(dict.fromkeys(avisos))


def apelidos(s: Session) -> dict[str, str]:
    """Apelidos de igreja definidos pelo pastor (Preferência "apelido_igreja:<palavra>" → nome no cadastro)."""
    return {p.chave.split(":", 1)[1]: p.valor
            for p in s.scalars(select(Preferencia).where(Preferencia.chave.like("apelido_igreja:%")))}


def igreja_da_frase(s: Session, texto: str) -> tuple[Igreja | None, bool]:
    """(igreja citada, citou algo que parecia igreja e não achei). Aceita nome, palavra própria ("Fátima") e
    apelido ("central")."""
    frase = f" {normalizar(texto)} "
    achadas: set[int] = set()
    igrejas = list(s.scalars(select(Igreja)))
    # Nome COMPLETO citado vence a palavra solta: "Cornélio Procópio Central" não fica ambígua só porque outra igreja
    # também tem "Cornélio" no nome (vale para qualquer lista de igrejas). Um nome contido em outro citado ("Central" dentro
    # de "Cornélio Procópio Central") sai; duas igrejas distintas citadas por inteiro continuam ambíguas, como antes.
    completas = [normalizar(i.nome) for i in igrejas if f" {normalizar(i.nome)} " in frase]
    restantes = [n for n in completas if not any(n != o and f" {n} " in f" {o} " for o in completas)]
    if len(restantes) == 1:
        return next(i for i in igrejas if normalizar(i.nome) == restantes[0]), False
    if len(restantes) > 1:
        return None, True
    for i in igrejas:
        nome = normalizar(i.nome)
        if f" {nome} " in frase or any(len(p) >= 6 and f" {p} " in frase for p in nome.split()):
            achadas.add(i.id)
    for palavra, nome in apelidos(s).items():
        if f" {normalizar(palavra)} " in frase and (ig := igreja_por_nome(s, nome)) is not None:
            achadas.add(ig.id)
    if len(achadas) == 1:
        return s.get(Igreja, achadas.pop()), False
    return None, len(achadas) > 1


def interpretar(texto: str) -> dict | None:
    """O que foi pedido sobre a liderança, ou None se a frase não é sobre isso.
    {"categorias": [Categoria], "todos": bool, "so_diretor": bool}"""
    t = normalizar(texto)
    if re.search(OUTRO_ASSUNTO, t):
        return None
    papel = re.search(PAPEL, t) is not None
    cats = [c for c in CATEGORIAS if re.search(c.forte, t) or (c.fraco and papel and re.search(c.fraco, t))]
    if "diaconisas" in {c.codigo for c in cats} and not re.search(r"\bdiacono", t):
        cats = [c for c in cats if c.codigo != "diaconos"]
    if cats:
        return {"categorias": cats, "todos": False, "so_diretor": re.search(SO_DIRETOR, t) is not None}
    if re.search(TODOS, t):
        return {"categorias": [], "todos": True, "so_diretor": False}
    return None


def responder(s: Session, texto: str) -> str | None:
    """Resposta pronta para o grupo, ou None quando a frase não é sobre liderança (segue o fluxo normal)."""
    from assessor import auditoria
    from assessor.agentes import membros

    pedido = interpretar(texto)
    if pedido is None:
        return None
    igreja, ambigua = igreja_da_frase(s, texto)
    if ambigua:
        return "Citou mais de uma igreja. Me diz qual, por exemplo: \"anciãos de Sertaneja\"."
    igreja_id = igreja.id if igreja else None
    if pedido["todos"]:
        texto_r = membros.por_cargo(s, [], [], igreja_id, todos=True)
    else:
        deptos = [d for c in pedido["categorias"] for d in c.departamentos]
        cargos = list(CARGOS_DIRETOR) if pedido["so_diretor"] else []
        titulo = " e ".join(c.titulo for c in pedido["categorias"])
        if igreja is not None and igreja.tipo == "grupo":  # grupo é dirigido por diretor, não por anciãos
            titulo = titulo.replace("Anciãos", f"{DIRETORIA_GRUPO} (anciãos)")
        if pedido["so_diretor"]:
            titulo = "Direção — " + titulo
        elif re.search(r"\bprofess(or|ora|ores|oras)\b", normalizar(texto)):
            cargos = ["Professor(a)", "Professor(a) Associado"]  # "professores": só quem dá aula, não a direção
            titulo = titulo.replace("Escola Sabatina", "Professores da Escola Sabatina")
        texto_r = membros.por_cargo(s, cargos, deptos, igreja_id, titulo=titulo)
    auditoria.registrar(s, "membros.lideranca", igreja.nome if igreja else "distrito",
                        ",".join(c.codigo for c in pedido["categorias"]) or "todos")
    from assessor.indicadores import painel
    return texto_r + "\n\n" + painel.referencias(s)
