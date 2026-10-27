"""Alertas no WhatsApp: CURTOS (regra do pastor, 26/10/2026). Uma linha por tipo, dizendo onde está o alerta;
o texto completo de cada um fica no aplicativo (Painel e ficha da igreja). Dados de alertas.dados_alertas."""

APP = "📱 Detalhes no app Pastor One (Painel ou ficha da igreja)."


def _onde(itens: list[dict]) -> str:
    """"Uraí" · "distrito, Sertaneja e Uraí" · "distrito e 7 igrejas" (sem lista longa)."""
    nomes = list(dict.fromkeys(a["curto"] for a in itens))
    dist = [n for n in nomes if n == "distrito"]
    igrejas = [n for n in nomes if n != "distrito"]
    if itens[0]["escopo"] == "sistema" or len(igrejas) <= 3:
        partes = dist + igrejas
        return partes[0] if len(partes) == 1 else ", ".join(partes[:-1]) + " e " + partes[-1]
    return ("distrito e " if dist else "") + f"{len(igrejas)} igrejas"


def linhas(d: dict) -> list[str]:
    out = []
    for t in d["tipos"]:
        itens = [a for a in d["alertas"] if a["tipo"] == t["codigo"]]
        if itens:
            out.append(f"{t['icone']} {t['nome']}: {_onde(itens)}")
    return out


def painel(d: dict) -> str:
    ig = d["igreja"]
    titulo = f"*⚠️ Alertas — {ig['nome'] if ig else 'distrito'}*"
    desligados = [t["nome"].lower() for t in d["tipos"] if not t["ligado"]]
    nota = f"\n_Desligados: {', '.join(desligados)}._" if desligados else ""
    if not d["alertas"]:
        return f"{titulo}\n✅ Nenhum alerta no momento.{nota}"
    return (f"{titulo} ({len(d['alertas'])})\n" + "\n".join(linhas(d)) + f"\n\n{APP}{nota}\n"
            "_Ligar/desligar: *desligar alerta de queda*._")


def bloco_resumo(d: dict) -> str:
    """Bloco do resumo da manhã: as mesmas linhas curtas."""
    if not d["alertas"]:
        return ""
    return "*⚠️ Alertas*\n" + "\n".join(linhas(d)) + "\n_Detalhes no app._"
