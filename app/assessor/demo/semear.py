"""Banco de DEMONSTRAÇÃO do Pastor One: dados 100% fictícios para ver e testar as telas.

Recusa-se a rodar fora do modo demonstração e em qualquer banco cujo nome não tenha "demo": dado de teste nunca se
mistura com dado real. Igrejas "Exemplo …", pessoas com nomes inventados e números plausíveis (não são do
distrito).

Uso (serviço app_demo do Docker):
    docker compose run --rm app_demo alembic upgrade head
    docker compose run --rm app_demo python -m assessor.demo.semear
"""
import random
import secrets
import sys
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from assessor.agentes.base import FUSO
from assessor.api import acesso
from assessor.comum import normalizar
from assessor.config import get_settings
from assessor.indicadores import leituras
from assessor.indicadores.catalogo import CATALOGO, pontos
from assessor.models import (AgendaFonte, Documento, EstudoBiblico, EventoAnp, FidelidadeMembro, Igreja, Lider,
                             LoteImportacao, Membro, OrgUnidade, PresencaES, Registro, UsuarioApp, Visita)

IGREJAS = ("Exemplo Central", "Exemplo Jardim", "Exemplo Vila Nova", "Exemplo Santa Luz", "Exemplo Boa Vista")
TAMANHOS = (70, 45, 30, 22, 13)
PRIMEIROS = ("Ana", "Bruno", "Carla", "Daniel", "Elisa", "Fábio", "Gisele", "Heitor", "Irene", "Jonas", "Karen",
             "Lucas", "Marta", "Nilo", "Olga", "Paulo", "Quênia", "Rafael", "Sara", "Tiago", "Úrsula", "Vítor",
             "Wagner", "Yara", "Zeca", "Lívia", "Otávio", "Bianca", "Caio", "Débora")
SOBRENOMES = ("Teste", "Exemplo", "Modelo", "Fictício", "Amostra", "Demonstração", "Protótipo", "Simulado")
CLASSES = (("1. Frequente", 62), ("2. Não frequente", 14), ("5. A resgatar", 12), ("3. A transferir", 12))
CARGOS = (("Ancião(a)", "Igreja"), ("Diácono(isa)", "Igreja"), ("Tesoureiro(a)", "Tesouraria"),
          ("Diretor(a)", "Escola Sabatina"), ("Diretor(a)", "Ministério Jovem"), ("Secretário(a)", "Secretaria"))
MESES = ("2026-04", "2026-05", "2026-06", "2026-07", "2026-08", "2026-09")


class NaoEDemo(RuntimeError):
    pass


def conferir_banco_demo(nome_banco: str, modo_demo: bool) -> None:
    if not modo_demo or "demo" not in (nome_banco or "").lower():
        raise NaoEDemo("o gerador só roda no modo demonstração e num banco com 'demo' no nome")


def _monte(pts: int) -> str:
    if pts < 400:
        return "Monte Sinai"
    return "Monte Nebo" if pts < 500 else "Monte Moriá" if pts < 600 else "Monte Carmelo"


def _indicadores(rnd: random.Random, base: dict[str, float], deriva: float) -> dict[str, float]:
    return {k: round(max(0.0, min(100.0, v + deriva + rnd.uniform(-3, 3))), 1) for k, v in base.items()}


def semear(s: Session, hoje: date, rnd: random.Random | None = None) -> dict:
    """Preenche um banco VAZIO de demonstração. Devolve um resumo do que foi criado."""
    rnd = rnd or random.Random(2026)
    if s.scalar(select(Igreja.id).limit(1)) is not None:
        raise NaoEDemo("o banco de demonstração já tem dados (apague e crie de novo para semear)")
    distrito = OrgUnidade(tipo="distrito", nome="Distrito Exemplo")
    s.add(distrito)
    s.flush()
    igrejas = [Igreja(nome=n, distrito_id=distrito.id, origem="demo") for n in IGREJAS]
    s.add_all(igrejas)
    s.flush()

    membros: list[Membro] = []
    usados: set[str] = set()
    for ig, tamanho in zip(igrejas, TAMANHOS):
        for _ in range(tamanho):
            nome = ""
            while not nome or nome in usados:  # nomes únicos (a lista da ES não aceita repetidos no mês)
                nome = f"{rnd.choice(PRIMEIROS)} {rnd.choice(SOBRENOMES)} {rnd.choice(SOBRENOMES)}"
            usados.add(nome)
            nasc = date(rnd.randint(1945, 2014), rnd.randint(1, 12), rnd.randint(1, 28))
            if rnd.random() < 0.03:  # alguns aniversariantes hoje e nos próximos dias
                nasc = nasc.replace(month=hoje.month, day=min(hoje.day + rnd.randint(0, 6), 28))
            batismo = date(rnd.randint(1990, hoje.year), rnd.randint(1, 12), rnd.randint(1, 28))
            if batismo > hoje:
                batismo = hoje - timedelta(days=rnd.randint(10, 300))
            classe = rnd.choices([c for c, _ in CLASSES], [p for _, p in CLASSES])[0]
            m = Membro(nome=nome, igreja_id=ig.id, data_nascimento=nasc, data_batismo=batismo, classificacao=classe,
                       sexo=rnd.choice("MF"), e_membro=True, origem="demo",
                       chave=f"{normalizar(nome)}|{nasc.isoformat()}|{len(membros)}")
            membros.append(m)
    s.add_all(membros)
    s.flush()

    for ig in igrejas:
        da_igreja = [m for m in membros if m.igreja_id == ig.id]
        for (cargo, depto), m in zip(CARGOS, rnd.sample(da_igreja, min(len(CARGOS), len(da_igreja)))):
            s.add(Lider(membro_id=m.id, nome=m.nome, igreja_id=ig.id, cargo=cargo, departamento=depto, origem="demo"))

    for m in membros:
        frequente = m.classificacao.startswith("1.")
        for tipo, peso in (("dizimo", 1.0), ("oferta", 0.7)):
            meses = rnd.choices(range(13), [3, 2, 2, 2, 3, 3, 3, 3, 4, 5, 6, 7, 9] if frequente else
                                [20, 4, 3, 3, 2, 2, 1, 1, 1, 1, 1, 1, 1])[0]
            s.add(FidelidadeMembro(membro_id=m.id, periodo="2026-09", tipo=tipo, meses=int(meses * peso)))

    central = igrejas[0]
    for m in [m for m in membros if m.igreja_id == central.id]:
        s.add(PresencaES(nome=m.nome, membro_id=m.id, igreja_id=central.id, periodo="2026-09",
                         presenca=rnd.choice((0, 25, 50, 75, 100, 100)) if m.classificacao.startswith("1.") else
                         rnd.choice((0, 0, 0, 25)), batizado=True, tem_licao=rnd.random() < 0.5,
                         discipulando=rnd.random() < 0.08, estudo_biblico=rnd.random() < 0.05))

    for k in range(18):
        m = rnd.choice(membros)
        s.add(Visita(data=hoje - timedelta(days=rnd.randint(0, 40)), membro_id=m.id, pessoa=m.nome,
                     igreja_id=m.igreja_id,
                     tipo=rnd.choice(("visita", "visita", "enfermo", "outro")), resumo=f"visita de exemplo {k + 1}",
                     origem="demo"))
    for k, status in enumerate(("ativo", "ativo", "ativo", "pausado", "concluido", "batismo")):
        s.add(EstudoBiblico(interessado=f"Interessado Exemplo {k + 1}", igreja_id=rnd.choice(igrejas).id,
                            serie="Está Escrito", licao_atual=rnd.randint(1, 20), total_licoes=20,
                            inicio=hoje - timedelta(days=30 * (k + 1)), atualizado_em=hoje - timedelta(days=k),
                            status=status))
    for k, (tipo, desc, valor, cat) in enumerate((("ganho", "salário (exemplo)", "4800.00", "salário"),
                                                   ("gasto", "mercado (exemplo)", "612.40", "alimentação"),
                                                   ("gasto", "combustível (exemplo)", "280.00", "combustível"),
                                                   ("gasto", "aluguel (exemplo)", "1500.00", "moradia"))):
        s.add(Registro(data=hoje.replace(day=1) + timedelta(days=k), hora=time(9), tipo=tipo, descricao=desc,
                       valor=Decimal(valor), categoria=cat, origem="demo", transcricao_original=desc))
    s.add(LoteImportacao(fonte="acms", referencia=hoje, arquivo="demo", resumo="dados fictícios"))
    s.commit()

    # indicadores do Power BI: 6 meses, para os gráficos de evolução
    base = {i.codigo: rnd.uniform(15, 70) for i in CATALOGO["c1s1"]}
    base_bim = {i.codigo: rnd.uniform(10, 70) for i in CATALOGO["bim"]}
    for n, periodo in enumerate(MESES):
        atual = (date.fromisoformat(periodo + "-01") + timedelta(days=40)).replace(day=9)
        for boletim, base_b in (("c1s1", base), ("bim", base_bim)):
            leitura = {"periodo": periodo, "boletim": boletim,
                       "origem": f"DEMONSTRAÇÃO, atualizado em "
                                 f"{atual.replace(day=9 if boletim == 'c1s1' else 16):%d/%m/%Y}",
                       "distrito": {"indicadores": {}}, "igrejas": []}
            escopos = [("", 0.0)] + [(ig.nome, rnd.uniform(-12, 12)) for ig in igrejas]
            for nome, desvio in escopos:
                valores = _indicadores(rnd, {k: v + desvio for k, v in base_b.items()}, n * 0.8)
                ind = {}
                for i in CATALOGO[boletim]:
                    item = {"valor": valores[i.codigo], "pessoas": rnd.randint(2, 60)}
                    if (p := pontos(valores[i.codigo], i)) is not None:
                        item["pontos"] = p
                    ind[i.codigo] = item
                pts = [v["pontos"] for v in ind.values() if "pontos" in v]
                media = round(sum(pts) / len(pts)) if pts else round(400 + desvio * 8 + n * 5)
                geral = {"pontos": media, "monte": _monte(media), "nivel": 1 + min(4, media // 150)}
                if nome:
                    leitura["igrejas"].append({"nome": nome, "geral": geral, "indicadores": ind})
                else:
                    leitura["distrito"] = {"geral": geral, "indicadores": ind}
            leituras.gravar(s, leitura)
    return {"igrejas": len(igrejas), "membros": len(membros), "meses_de_indicadores": len(MESES),
            "agendas": semear_agendas(s, hoje)}


def _pdf_demo(s: Session, tipo: str, nome: str, eventos: list[tuple]) -> int:
    """Um "PDF lido" fictício (não há arquivo): (título, início, fim, local, departamento)."""
    doc = Documento(nome=nome, mimetype="application/pdf", sha256=secrets.token_hex(32), caminho="demo", origem="demo")
    s.add(doc)
    s.flush()
    fonte = AgendaFonte(tipo=tipo, documento_id=doc.id, versao=1, paginas=1, ano_referencia=eventos[0][1].year,
                        status="processada", processado_em=datetime.now(FUSO))
    s.add(fonte)
    s.flush()
    for n, (titulo, ini, fim, local, depto) in enumerate(eventos):
        s.add(EventoAnp(fonte_id=fonte.id, chave=f"demo-{tipo}-{n}", titulo=titulo, data_inicio=ini, data_fim=fim,
                        local=local, departamento=depto, pagina=1, confianca="alta", status="sincronizado"))
    return len(eventos)


def semear_agendas(s: Session, hoje: date) -> int:
    """Itinerário, agenda da ANP e itinerário dos departamentais fictícios do ano atual (aba Planejamento).
    A última igreja fica de propósito sem atendimento, para a tela mostrar o "nenhum"."""
    if s.scalar(select(AgendaFonte.id).limit(1)) is not None:
        return 0
    ano = hoje.year
    atendidas = IGREJAS[:-1]
    primeiro = date(ano, 1, 1) + timedelta(days=(5 - date(ano, 1, 1).weekday()) % 7)  # 1º sábado do ano
    sabados = [d for k in range(53) if (d := primeiro + timedelta(days=7 * k)).year == ano]
    itinerario = [(f"{'Santa Ceia' if k % 13 == 12 else 'Culto'} em {atendidas[k % len(atendidas)]}", d, None,
                   atendidas[k % len(atendidas)], "") for k, d in enumerate(sabados)]
    itinerario.append(("Comissão Diretiva", sabados[10], None, IGREJAS[0], ""))
    anp = [("Missão Calebe (exemplo)", date(ano, 1, 16), date(ano, 1, 31), "Associação", "Jovens"),
           ("10 Dias de Oração (exemplo)", date(ano, 2, 18), date(ano, 2, 28), "", "Ministério Pessoal"),
           ("Semana Santa (exemplo)", date(ano, 3, 21), date(ano, 3, 28), "", "Evangelismo"),
           ("Concílio Pastoral (exemplo)", date(ano, 5, 4), date(ano, 5, 7), "Associação", ""),
           ("Semana da Primavera (exemplo)", date(ano, 9, 19), date(ano, 9, 26), "", "Evangelismo"),
           ("Batismo da Primavera (exemplo)", date(ano, 9, 26), None, "", "Evangelismo")]
    departamentais = [("Visita do departamental de Jovens (exemplo)", date(ano, 4, 11), None, IGREJAS[0], "Jovens"),
                      ("Treinamento de Escola Sabatina (exemplo)", date(ano, 6, 13), None, IGREJAS[1],
                       "Escola Sabatina"),
                      ("Visita do departamental de Mordomia (exemplo)", date(ano, 8, 22), None, IGREJAS[2],
                       "Mordomia")]
    total = (_pdf_demo(s, "itinerario", f"Itinerário {ano} (exemplo).pdf", itinerario)
             + _pdf_demo(s, "anp", f"Agenda ANP {ano} (exemplo).pdf", anp)
             + _pdf_demo(s, "departamentais", f"Departamentais {ano} (exemplo).pdf", departamentais))
    s.commit()
    return total


def copiar_acessos(s: Session, origem_url: str) -> int:
    """Copia os acessos do aplicativo do banco real (só hash da senha e segredo cifrado: nada é revelado),
    para o pastor entrar na demonstração com a mesma senha e o mesmo código."""
    with Session(create_engine(origem_url)) as real:
        usuarios = list(real.scalars(select(UsuarioApp).where(UsuarioApp.ativo)))
        for u in usuarios:
            s.add(UsuarioApp(nome=u.nome, senha_hash=u.senha_hash, totp_cifrado=u.totp_cifrado, ativo=True))
    s.commit()
    return len(usuarios)


def criar_acesso_de_teste(s: Session, pasta: Path) -> Path:
    """Usuário "teste" só da demonstração, com senha e segredo gerados; ficam num arquivo fora do Git."""
    senha = secrets.token_urlsafe(12)
    u, segredo = acesso.criar_usuario(s, "teste", senha)
    u.ativo = True
    s.commit()
    pasta.mkdir(parents=True, exist_ok=True)
    arquivo = pasta / "demo-acesso.txt"
    arquivo.write_text(f"usuario=teste\nsenha={senha}\nsegredo_totp={segredo}\n", encoding="utf-8")
    return arquivo


def main(argv: list[str]) -> None:
    import os

    from assessor.db import SessionLocal, engine

    cfg = get_settings()
    conferir_banco_demo(engine.url.database, cfg.modo_demo)
    if argv[:1] == ["agendas"]:  # só as agendas fictícias, num banco de demonstração que já existe
        with SessionLocal() as s:
            print(f"Agendas fictícias criadas: {semear_agendas(s, datetime.now(FUSO).date())} eventos.")
        return
    with SessionLocal() as s:
        resumo = semear(s, datetime.now(FUSO).date())
        copiados = copiar_acessos(s, origem) if (origem := os.environ.get("ORIGEM_ACESSO_URL")) else 0
        arquivo = criar_acesso_de_teste(s, Path(cfg.dados_dir))
    print(f"Demonstração pronta: {resumo}. Acessos copiados do banco real: {copiados}. "
          f"Acesso de teste em {arquivo} (fora do Git).")


if __name__ == "__main__":
    main(sys.argv[1:])
