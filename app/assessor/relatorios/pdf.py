"""Relatórios em PDF (distrito e igreja), feitos dos mesmos dados_* do WhatsApp e do aplicativo.

Só números agregados e nomes de igreja — nenhum nome de pessoa —, para o pastor poder encaminhar o PDF (comissão,
associação) sem expor ninguém. Cada página traz a fonte e a data dos dados. Biblioteca: fpdf2 (só Python).
"""
from datetime import date, datetime

from fpdf import FPDF
from sqlalchemy import select
from sqlalchemy.orm import Session

from assessor.agentes import acompanhamento
from assessor.agentes.base import FUSO
from assessor.comum import MESES, mes_extenso
from assessor.indicadores import leituras, painel
from assessor.indicadores.catalogo import BOLETINS, CATALOGO
from assessor.models import Igreja
from assessor.mordomia import fidelidade
from assessor.pastoral import escola_sabatina

MARINHO = (31, 42, 68)
DOURADO = (200, 162, 74)
CINZA = (107, 114, 128)
LINHA = (229, 231, 235)
CORES_CATEGORIAS = ((59, 91, 143), (200, 162, 74), (156, 163, 175), (229, 231, 235))
TROCAS = {"—": "-", "–": "-", "“": '"', "”": '"', "‘": "'", "’": "'", "…": "...", "•": "·", "≈": "~", "→": "->"}


def _t(texto) -> str:
    """Texto seguro para as fontes padrão do PDF (latin-1): troca travessões e aspas curvas; tira emoji."""
    s = str(texto if texto is not None else "")
    for a, b in TROCAS.items():
        s = s.replace(a, b)
    return s.encode("latin-1", "ignore").decode("latin-1")


def _pct(v) -> str:
    return "Sem dados" if v is None else f"{v:.1f}".rstrip("0").rstrip(".").replace(".", ",") + "%"


def _pct_int(a, b) -> str:
    return f"{round(100 * a / b)}%" if b else "Sem dados"


def _dt(iso: str | None) -> str:
    return "" if not iso else "/".join(reversed(iso[:10].split("-")))


def _fontes(ref: dict) -> str:
    pbi = [f"{'C1S1' if b['boletim'] == 'c1s1' else 'Integrados'} {mes_extenso(b['periodo'])}"
           + (f" (atualizado {b['atualizado']})" if b.get("atualizado") else "") for b in ref.get("powerbi", [])]
    acms = f"cadastro do ACMS de {_dt(ref['acms'])}" if ref.get("acms") else "cadastro do ACMS"
    return "Fontes: " + acms + (" · Power BI " + ", ".join(pbi) if pbi else "")


# ---------------- dados ----------------

def dados_relatorio_distrito(s: Session, hoje: date) -> dict:
    boletins = {b: leituras.dados_resumo(s, p, b) for b in CATALOGO if (p := leituras.ultimo_periodo(s, b))}
    cruzamentos = []
    for i in s.scalars(select(Igreja).order_by(Igreja.nome)):
        cruzamentos += [{**c, "igreja": i.nome} for c in painel.dados_ficha_igreja(s, i, hoje)["cruzamentos"]]
    return {"tipo": "distrito", "gerado_em": datetime.now(FUSO).isoformat(), "distrito": painel.dados_distrito(s, hoje),
            "boletins": {b: d for b, d in boletins.items() if d},
            "fidelidade": {t: fidelidade.dados_por_igreja(s, None, t) for t in ("dizimo", "oferta")},
            "escola_sabatina": escola_sabatina.dados_resumo(s, None),
            "acompanhamento": acompanhamento.dados_relatorio(s, hoje.replace(day=1), hoje),
            "cruzamentos": cruzamentos}


def dados_relatorio_igreja(s: Session, igreja: Igreja, hoje: date) -> dict:
    return {"tipo": "igreja", "gerado_em": datetime.now(FUSO).isoformat(),
            "ficha": painel.dados_ficha_igreja(s, igreja, hoje),
            "fidelidade": {t: fidelidade.dados_por_igreja(s, igreja.id, t) for t in ("dizimo", "oferta")},
            "escola_sabatina": escola_sabatina.dados_resumo(s, igreja.id)}


# ---------------- desenho ----------------

class _Pdf(FPDF):
    def __init__(self, titulo: str, subtitulo: str, rodape: str):
        super().__init__(format="A4")
        self.titulo, self.subtitulo, self.rodape = _t(titulo), _t(subtitulo), _t(rodape)
        self.set_auto_page_break(True, margin=18)
        self.set_margins(14, 30, 14)
        self.set_title(self.titulo)
        self.set_author("Pastor One")

    def header(self):
        self.set_fill_color(*MARINHO)
        self.rect(0, 0, 210, 22, "F")
        self.set_fill_color(*DOURADO)
        self.rect(0, 22, 210, 1.2, "F")
        self.set_xy(14, 6)
        self.set_text_color(255, 255, 255)
        self.set_font("Helvetica", "B", 14)
        self.cell(0, 6, self.titulo)
        self.set_xy(14, 13)
        self.set_font("Helvetica", "", 9)
        self.cell(0, 5, self.subtitulo)
        self.set_text_color(31, 41, 55)
        self.set_y(30)

    def footer(self):
        self.set_y(-14)
        self.set_draw_color(*LINHA)
        self.line(14, self.get_y(), 196, self.get_y())
        self.set_font("Helvetica", "", 7.5)
        self.set_text_color(*CINZA)
        self.multi_cell(150, 3.6, self.rodape, new_x="RIGHT", new_y="TOP")
        self.cell(0, 3.6, f"Página {self.page_no()}/{{nb}}", align="R")

    def secao(self, texto: str):
        if self.get_y() > 250:
            self.add_page()
        self.ln(3)
        self.set_font("Helvetica", "B", 12)
        self.set_text_color(*MARINHO)
        self.cell(0, 7, _t(texto), new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(*DOURADO)
        self.line(14, self.get_y(), 60, self.get_y())
        self.ln(2)
        self.set_text_color(31, 41, 55)

    def paragrafo(self, texto: str, tamanho: float = 9.5, cor=(31, 41, 55)):
        self.set_font("Helvetica", "", tamanho)
        self.set_text_color(*cor)
        self.multi_cell(0, 4.8, _t(texto), new_x="LMARGIN", new_y="NEXT")
        self.set_text_color(31, 41, 55)

    def cartoes(self, itens: list[tuple[str, str, str]]):
        """Cartões de resumo: (rótulo, valor, detalhe), 4 por linha."""
        largura, altura, x0 = 44, 20, 14
        for i, (rotulo, valor, det) in enumerate(itens):
            if i and i % 4 == 0:
                self.ln(altura + 3)
            x = x0 + (i % 4) * (largura + 2.5)
            y = self.get_y()
            self.set_draw_color(*LINHA)
            self.set_fill_color(248, 249, 251)
            self.rect(x, y, largura, altura, "DF")
            self.set_xy(x + 2.5, y + 2)
            self.set_font("Helvetica", "", 7.5)
            self.set_text_color(*CINZA)
            self.cell(largura - 5, 4, _t(rotulo))
            self.set_xy(x + 2.5, y + 6.5)
            self.set_font("Helvetica", "B", 13)
            self.set_text_color(*MARINHO)
            self.cell(largura - 5, 6, _t(valor))
            self.set_xy(x + 2.5, y + 13.5)
            self.set_font("Helvetica", "", 7)
            self.set_text_color(*CINZA)
            self.cell(largura - 5, 4, _t(det)[:42])
            self.set_xy(x0, y)
        self.ln(altura + 4)
        self.set_text_color(31, 41, 55)

    def tabela(self, cabecalho: list[str], linhas: list[list[str]], larguras: list[float], texto: bool = False):
        """texto=True: todas as colunas à esquerda (listas de nomes); senão, números à direita."""
        self._alinhar_texto = texto
        self._cabecalho_tabela(cabecalho, larguras)
        for n, linha in enumerate(linhas):
            if self.get_y() > 268:
                self.add_page()
                self._cabecalho_tabela(cabecalho, larguras)  # a tabela continua com o cabeçalho
            self.set_fill_color(*((248, 249, 251) if n % 2 else (255, 255, 255)))
            for i, (valor, w) in enumerate(zip(linha, larguras)):
                self.cell(w, 5.6, _t(valor), fill=True, align="L" if i == 0 or self._alinhar_texto else "R")
            self.ln()
        self.ln(2)

    def _cabecalho_tabela(self, cabecalho: list[str], larguras: list[float]):
        self.set_font("Helvetica", "B", 8)
        self.set_fill_color(*MARINHO)
        self.set_text_color(255, 255, 255)
        for c, w in zip(cabecalho, larguras):
            self.cell(w, 6, _t(c), border=0, fill=True,
                      align="L" if c == cabecalho[0] or getattr(self, "_alinhar_texto", False) else "R")
        self.ln()
        self.set_font("Helvetica", "", 8.5)
        self.set_text_color(31, 41, 55)

    def barras(self, itens: list[tuple[str, float | None]], maximo: float = 100, cor=(59, 91, 143)):
        """Barras horizontais com o valor em %; sem valor = "Sem dados"."""
        for rotulo, valor in itens:
            if self.get_y() > 272:
                self.add_page()
            y = self.get_y()
            self.set_font("Helvetica", "", 8.5)
            self.cell(46, 5.5, _t(rotulo)[:30])
            self.set_fill_color(*LINHA)
            self.rect(62, y + 1, 110, 3.6, "F")
            if valor is not None:
                self.set_fill_color(*cor)
                self.rect(62, y + 1, max(0.6, 110 * min(valor, maximo) / maximo), 3.6, "F")
            self.set_x(175)
            self.cell(20, 5.5, _t(_pct(valor)), align="R")
            self.ln(5.6)
        self.ln(1)

    def empilhadas(self, itens: list[tuple[str, list[int]]]):
        """Recorrentes, sazonais, pontuais e sem registro, em 100% da largura."""
        for rotulo, partes in itens:
            if self.get_y() > 272:
                self.add_page()
            total = sum(partes) or 1
            y = self.get_y()
            self.set_font("Helvetica", "", 8.5)
            self.cell(46, 5.5, _t(rotulo)[:30])
            x = 62
            for valor, cor in zip(partes, CORES_CATEGORIAS):
                w = 110 * valor / total
                self.set_fill_color(*cor)
                self.rect(x, y + 1, w, 3.6, "F")
                x += w
            self.set_x(175)
            self.cell(20, 5.5, str(sum(partes)), align="R")
            self.ln(5.6)
        self.set_font("Helvetica", "", 7.5)
        self.set_text_color(*CINZA)
        x = 62
        for nome, cor in zip(("recorrentes (8-12 meses)", "sazonais (4-7)", "pontuais (1-3)", "sem registro"),
                             CORES_CATEGORIAS):
            self.set_fill_color(*cor)
            self.rect(x, self.get_y() + 1.2, 3, 3, "F")
            self.set_xy(x + 4, self.get_y())
            self.cell(self.get_string_width(nome) + 1, 5, nome)
            x += self.get_string_width(nome) + 9
        self.ln(7)
        self.set_text_color(31, 41, 55)


def _categorias(f: dict) -> list[int]:
    return [f["recorrentes"], f["sazonais"], f["pontuais"], f["nenhum"]]


def _boletim(pdf: _Pdf, b: dict):
    g = b.get("geral") or {}
    pdf.paragrafo(f"{BOLETINS[b['boletim']]} - {mes_extenso(b['periodo'])}: "
                  + (f"{g['pontos']:.0f} pontos" if g.get("pontos") is not None else "pontuação sem dados")
                  + (f" · {g['monte']}" if g.get("monte") else "")
                  + (f" · {g['variacao_mes']:+d} no mês" if g.get("variacao_mes") is not None else ""), 10)
    linhas = []
    for i in b["indicadores"]:
        situacao = "" if i["meta"] is None or i["valor"] is None else ("atingida" if i["valor"] >= i["meta"] else "abaixo")
        linhas.append([i["nome"], _pct(i["valor"]), "" if i["pessoas"] is None else str(i["pessoas"]),
                       "" if i["pontos"] is None else f"{'~' if i['pontos_pela_formula'] else ''}{i['pontos']}",
                       "" if i["meta"] is None else _pct(i["meta"]), situacao])
    pdf.tabela(["Indicador", "Valor", "Pessoas", "Pontos", "Meta", "Meta do mês"], linhas, [62, 22, 22, 22, 22, 32])
    if b["mais_pontos_a_ganhar"]:
        pdf.paragrafo("Onde há mais pontos a ganhar: " + ", ".join(
            f"{f['nome']} ({'~' if f['pela_formula'] else ''}{f['pontos']})" for f in b["mais_pontos_a_ganhar"]), 9)


def _cruzamento(c: dict) -> str:
    if c["tipo"] == "frequentes_sem_engajar":
        return (f"{c.get('igreja', '')}: {c['frequentes']} frequentes no ACMS e {c['engajados']} engajados no "
                f"Power BI - cerca de {c['falta']} frequentes ainda não dizimaram 4 vezes em 12 meses.").lstrip(": ")
    nome = "Comunhão" if c["indicador"] == "comunhao" else "Missão"
    return (f"{c.get('igreja', '')}: {nome} em 0% com {c['frequentes']} frequentes - provável chamada da Escola "
            "Sabatina não lançada.").lstrip(": ")


def pdf_distrito(d: dict) -> bytes:
    dist = d["distrito"]
    ref = dist["referencias"]
    periodo = next((mes_extenso(b["periodo"]) for b in ref.get("powerbi", [])), "")
    gerado = datetime.fromisoformat(d["gerado_em"])
    pdf = _Pdf("Relatório mensal do distrito", f"Indicadores de {periodo} · gerado em {gerado:%d/%m/%Y às %H:%M}",
               _fontes(ref) + ". Só números agregados: nenhum dado individual.")
    pdf.alias_nb_pages()
    pdf.add_page()
    c, fd = dist["cadastro"], (d["fidelidade"]["dizimo"] or {}).get("distrito")
    es = d["escola_sabatina"]
    a = dist["acompanhamento"]
    freq = (c.get("classes") or {}).get("frequentes", 0)
    pdf.secao("Resumo")
    pdf.cartoes([
        ("Membros (ACMS)", str(c["membros"]), f"{freq} frequentes ({_pct_int(freq, c['membros'])})"),
        ("7Mount C1S1", f"{dist['c1s1_geral']['pontos']:.0f} pts" if dist.get("c1s1_geral") else "Sem dados",
         (dist.get("c1s1_geral") or {}).get("monte") or ""),
        ("Integrados na Missão", f"{dist['bim_geral']['pontos']:.0f} pts" if (dist.get("bim_geral") or {}).get("pontos")
         is not None else "Sem dados", (dist.get("bim_geral") or {}).get("monte") or ""),
        ("Dízimo regular (4+ meses)", _pct_int(fd["regulares"], fd["total"]) if fd else "Sem dados",
         f"{fd['recorrentes']} recorrentes · {fd['sazonais']} sazonais" if fd else ""),
        ("Presença na ES", _pct(es["distrito"]["presenca"]) if es.get("tipo") == "distrito_powerbi" else "Sem dados",
         f"participação {_pct(es['distrito']['participacao'])}" if es.get("tipo") == "distrito_powerbi" else ""),
        ("Novas gerações", str(c.get("novas_geracoes", "")), "10 a 30 anos"),
        ("Batizados em 12 meses", str(c.get("batizados_12m", "")), "pelo cadastro do ACMS"),
        ("Acompanhamento no mês", f"{a['visitas_mes']} visitas", f"{a['estudos_ativos']} estudos ativos"),
    ])
    pdf.secao("Por igreja")
    pdf.tabela(["Igreja", "Membros", "Frequentes", "C1S1", "Dizimistas", "Comunhão", "Presença ES", "Dízimo reg."],
               [[i["nome"], str(i["membros"]), _pct_int(i["frequentes"], i["membros"]),
                 f"{i['c1s1_pontos']:.0f}" if i["no_c1s1"] and i["c1s1_pontos"] is not None else "-",
                 _pct(i["dizimistas"]), _pct(i["comunhao"]), _pct(i["presenca_es"]),
                 _pct_int(i["dizimo_regulares"], i["dizimo_total"]) if i["dizimo_total"] else "Sem dados"]
                for i in dist["igrejas"]], [44, 18, 21, 16, 21, 21, 23, 18])
    if d["cruzamentos"]:
        pdf.secao("Pontos de atenção")
        for x in d["cruzamentos"]:
            pdf.paragrafo("- " + _cruzamento(x), 9)
    pdf.secao("7Mount (Power BI)")
    for b in d["boletins"].values():
        _boletim(pdf, b)
    pdf.secao("Fidelidade no dízimo (ACMS, 12 meses)")
    fid = d["fidelidade"]["dizimo"]
    if fid["periodo"]:
        pdf.empilhadas([(i["nome"], _categorias(i)) for i in fid["igrejas"]])
        of = d["fidelidade"]["oferta"]
        if of["periodo"] and of.get("distrito"):
            o = of["distrito"]
            pdf.paragrafo(f"Oferta no distrito: {o['recorrentes']} recorrentes · {o['sazonais']} sazonais · "
                          f"{o['pontuais']} pontuais · {o['nenhum']} sem registro (regulares 4+: "
                          f"{_pct_int(o['regulares'], o['total'])}).", 9)
        pdf.paragrafo("Só regularidade (meses com lançamento), nunca valores. Ausência de registro não significa "
                      "ausência de contribuição.", 8, CINZA)
    else:
        pdf.paragrafo("Sem dados de fidelidade importados.")
    if es.get("tipo") == "distrito_powerbi":
        pdf.secao(f"Escola Sabatina - presença por igreja ({mes_extenso(es['periodo'])})")
        pdf.barras([(i["nome"], i["presenca"]) for i in es["igrejas"]], cor=DOURADO)
    ac = d["acompanhamento"]
    pdf.secao("Acompanhamento pastoral no mês")
    pdf.paragrafo(f"Visitas: {ac['visitas']['total']}"
                  + (" (" + ", ".join(f"{t['tipo']}: {t['total']}" for t in ac["visitas"]["por_tipo"]) + ")"
                     if ac["visitas"]["total"] else "")
                  + f". Estudos bíblicos: {ac['estudos']['em_andamento']} em andamento, {ac['estudos']['comecaram']} "
                    f"começaram, {ac['estudos']['concluidos']} concluídos, {ac['estudos']['para_batismo']} para batismo.")
    pdf.paragrafo("Visitas e estudos: o que o pastor registrou no grupo do Meu Assessor.", 8, CINZA)
    return bytes(pdf.output())


def pdf_igreja(d: dict) -> bytes:
    f = d["ficha"]
    ref = f["referencias"]
    nome = f["igreja"]["nome"]
    gerado = datetime.fromisoformat(d["gerado_em"])
    pdf = _Pdf(f"Relatório da igreja {nome}", f"Gerado em {gerado:%d/%m/%Y às %H:%M}",
               _fontes(ref) + ". Só números agregados: nenhum dado individual.")
    pdf.alias_nb_pages()
    pdf.add_page()
    c, cl = f["cadastro"], f["cadastro"].get("classes") or {}
    g, b = (f.get("c1s1") or {}).get("geral"), (f.get("bim") or {}).get("geral")
    pdf.secao("Resumo")
    pdf.cartoes([
        ("Membros (ACMS)", str(c["membros"]), f"{cl.get('frequentes', 0)} frequentes"),
        ("Não frequentes / a resgatar", f"{cl.get('nao_frequentes', 0)} / {cl.get('a_resgatar', 0)}",
         f"{cl.get('a_transferir', 0)} a transferir"),
        ("7Mount C1S1", f"{g['pontos']:.0f} pts" if g else "Sem dados", (g or {}).get("monte") or "fora da tabela"),
        ("Integrados", f"{b['pontos']:.0f} pts" if b and b.get("pontos") is not None else
         (f"nível {b['nivel']}" if b and b.get("nivel") is not None else "Sem dados"), (b or {}).get("monte") or ""),
    ])
    if f["cruzamentos"]:
        pdf.secao("Pontos de atenção")
        for x in f["cruzamentos"]:
            pdf.paragrafo("- " + _cruzamento(x), 9)
    pdf.secao("Indicadores (Power BI)")
    linhas = []
    for i in f["indicadores"]:
        fonte = i["fontes"][0]
        linhas.append([i["nome"], _pct(fonte["valor"]), "" if fonte["pessoas"] is None else str(fonte["pessoas"]),
                       "" if fonte["pontos"] is None else str(fonte["pontos"]),
                       "C1S1" if fonte["boletim"] == "c1s1" else "Integrados"])
    if linhas:
        pdf.tabela(["Indicador", "Valor", "Pessoas", "Pontos", "Boletim"], linhas, [72, 26, 26, 26, 32])
        if (f.get("c1s1") or {}).get("mais_pontos_a_ganhar"):
            pdf.paragrafo("Onde há mais pontos a ganhar (C1S1): " + ", ".join(
                f"{x['nome']} ({x['pontos']})" for x in f["c1s1"]["mais_pontos_a_ganhar"]), 9)
    else:
        pdf.paragrafo("Sem dados: esta igreja ainda não aparece nos boletins.")
    pdf.secao("Fidelidade (ACMS, 12 meses)")
    itens = []
    for tipo, rotulo in (("dizimo", "Dízimo"), ("oferta", "Oferta")):
        dados = d["fidelidade"][tipo]
        if dados["periodo"] and dados["igrejas"]:
            ig = dados["igrejas"][0]
            itens.append((rotulo, _categorias(ig)))
            itens += [(f"  {cls['classe']} ({rotulo.lower()})", _categorias(cls)) for cls in ig["classes"]]
    if itens:
        pdf.empilhadas(itens)
        pdf.paragrafo("Só regularidade, nunca valores. Ausência de registro não significa ausência de contribuição.",
                      8, CINZA)
    else:
        pdf.paragrafo("Sem dados de fidelidade importados.")
    es = d["escola_sabatina"]
    pdf.secao("Escola Sabatina")
    if es["tipo"] == "minhaes":
        pdf.paragrafo(f"{mes_extenso(es['periodo'])} (Minha ES): {es['matriculados']} matriculados, {es['vieram']} "
                      f"vieram ao menos uma vez, {es['faixas']['100']} em todos os sábados, {es['com_licao']} com lição, "
                      f"{es['discipulando']} discipulando.")
    elif es["tipo"] == "igreja_powerbi":
        pdf.paragrafo(f"{mes_extenso(es['periodo'])} (Power BI): presença {_pct(es['presenca'])}, participação "
                      f"{_pct(es['participacao'])}.")
    else:
        pdf.paragrafo("Sem dados.")
    a = f["acompanhamento"]
    pdf.secao("Acompanhamento pastoral")
    pdf.paragrafo(f"{a['visitas_mes']} visitas em {MESES[a['mes'] - 1]} · {a['estudos_ativos']} estudos ativos · "
                  f"{a['sem_visita_90d']} membros sem visita nos últimos 90 dias.")
    return bytes(pdf.output())


def nome_arquivo(d: dict) -> str:
    dia = datetime.fromisoformat(d["gerado_em"]).date().isoformat()
    if d["tipo"] == "distrito":
        return f"relatorio-distrito-{dia}.pdf"
    from assessor.comum import normalizar
    return f"relatorio-{normalizar(d['ficha']['igreja']['nome']).replace(' ', '-')}-{dia}.pdf"


def pdf_nomeacoes(d: dict) -> bytes:
    """Relação de Oficiais já preenchida com quem ocupa cada cargo hoje no ACMS, com espaço para o indicado.
    Ponto de partida para a comissão de nomeações; não substitui o voto da igreja."""
    ig = d["igreja"]
    rotulo = "grupo" if ig["tipo"] == "grupo" else "igreja organizada"
    pdf = _Pdf(f"Relação de Oficiais — {ig['nome']}", f"Ponto de partida para a comissão de nomeações · {rotulo} · "
               f"gerado em {datetime.now(FUSO):%d/%m/%Y}",
               "Fonte: cargos atuais do ACMS, Relação de Oficiais Padrão e Manual da Igreja 2025. Documento de "
               "trabalho da comissão: não substitui o voto da igreja.")
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.paragrafo(f"{d['preenchidos']} de {d['total']} cargos com ocupante no ACMS · {len(d['vagos'])} vagos. "
                  "A última coluna fica em branco para a comissão anotar o nome indicado.", 9.5)
    for sec in d["secoes"]:
        pdf.secao(sec["secao"])
        linhas = []
        for dep in sec["departamentos"]:
            for c in dep["cargos"]:
                nomes = [o["nome"] for o in c["ocupantes"]]
                atual = ", ".join(nomes) if nomes else "(vago)"
                if len(atual) > 42:
                    atual = atual[:38].rsplit(",", 1)[0] + f" +{len(nomes) - len(atual[:38].split(','))}"
                linhas.append([dep["departamento"][:30], c["cargo"][:28], atual, "____________________"])
        pdf.tabela(["Departamento", "Cargo", "Ocupante atual (ACMS)", "Indicado(a)"], linhas, [46, 42, 60, 34],
                   texto=True)
    pdf.secao("Pontos do Manual da Igreja para a comissão")
    for m in d["manual"]:
        pdf.paragrafo(f"- {m['tema']}: {m['texto']} (p. {', '.join(map(str, m['paginas']))})", 9)
    pdf.paragrafo(f"Fora do ACMS (preencher na comissão): {d['fora_do_acms']}.", 8, CINZA)
    return bytes(pdf.output())


def pdf_comissao_intencional(d: dict) -> bytes:
    """Pauta da Comissão Intencional já preenchida com o que o assessor tem; o que falta e as ações propostas ficam
    em branco para a comissão. Traz nomes (Novos na Fé): documento interno da comissão."""
    ig = d["igreja"]
    quando = "plano anual (todas as pautas)" if d["todas"] else f"pauta de {d['mes_nome']}"
    pdf = _Pdf(f"Comissão Intencional — {ig['nome']}", f"{quando} · gerado em {datetime.now(FUSO):%d/%m/%Y}",
               "Fonte: Comissão Intencional - Plano Anual (7Mount), ACMS, Minha ES, Power BI e fidelidade do ACMS "
               "(só contagens). Documento interno da comissão: traz nomes dos Novos na Fé.")
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.paragrafo(f"{d['com_dados']} de {d['total']} itens já preenchidos pelo assessor. Onde está \"falta\", a "
                  "comissão levanta o dado; a coluna Fonte diz de onde veio cada número.", 9.5)
    for p in d["pautas"]:
        pdf.secao(f"{p['titulo']} - {p['verbo'].upper()}")
        pdf.paragrafo(f"Propõe-se: {p['proposta']}", 9, CINZA)
        if p["codigo"] == "roda_discipulado":
            pdf.paragrafo(f"Trimestre: {p['trimestre']}", 9)
            pdf.tabela(["Índice"] + [mes_extenso(m) for m in p["meses"]] + ["Fonte"],
                       [[r["nome"]] + [_pct(v["valor"]) + (f" ({v['pessoas']})" if v.get("pessoas") is not None else "")
                                       if v["valor"] is not None else "falta" for v in r["meses"]] + [r["fonte"][:24]]
                        for r in p["roda"]], [32, 34, 34, 34, 48])
            extras = [i for i in p["itens"] if i["rotulo"].startswith("Escola Sabatina")]
            if extras:
                pdf.paragrafo("; ".join(f"{i['rotulo']}: {i['valor']} ({i['fonte']})" for i in extras), 9)
        else:
            cab = "Emitido em " + _dt(p["emitido_em"]) if p.get("emitido_em") else "Item"
            linhas, abaixo = [], []
            for i in p["itens"]:
                valor = str(i["valor"]) if i["tem"] else "falta"
                if len(valor) > 18:  # texto longo não cabe na coluna: vai inteiro logo abaixo da tabela
                    abaixo.append(f"{i['rotulo']}: {valor}")
                    valor = "ver abaixo"
                fonte = i["fonte"] + (f" · {i['detalhe']}" if i["detalhe"] else "")
                if len(fonte) > 46:
                    fonte = i["fonte"][:46]
                    if i["detalhe"]:
                        abaixo.append(f"{i['rotulo']}: {i['detalhe']}")
                linhas.append([i["rotulo"][:52], valor, fonte])
            pdf.tabela([cab, "Qtde / valor", "Fonte"], linhas, [78, 28, 76], texto=True)
            for x in abaixo:
                pdf.paragrafo(f"- {x}", 8.5)
        if p.get("lista"):
            pdf.tabela(["Novo na fé", "Batismo", "Classificação", "Na ES (mês)", "Cargo"],
                       [[x["nome"][:40], _dt(x["batismo"]), x["classificacao"][:18],
                         "-" if x["presenca_es"] is None else f"{x['presenca_es']}%", "sim" if x["com_cargo"] else ""]
                        for x in p["lista"]], [70, 24, 34, 26, 28], texto=True)
        if p.get("nota"):
            pdf.paragrafo(p["nota"], 8, CINZA)
        if p.get("analise"):  # leitura dos números DESTA igreja (sugestões, não decisões)
            pdf.paragrafo(f"Base de análise - {ig['nome']}:", 9.5)
            for x in p["analise"]:
                pdf.paragrafo("- " + x.replace("💡 ", "Sugestão: "), 9)
        for campo in p["campos_comissao"]:
            pdf.paragrafo(f"{campo}:", 9.5)
            for letra in ("a", "b", "c") if campo.startswith("Ações") else ("",):
                pdf.paragrafo(f"{letra + ') ' if letra else ''}" + "_" * 86, 9.5, CINZA)
    return bytes(pdf.output())
