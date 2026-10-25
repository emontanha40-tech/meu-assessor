"""Texto do WhatsApp para o custo da IA (só formatação: recebe `custos.dados_custos`)."""
from datetime import datetime

from assessor.comum import MESES

OPERACOES = {"texto": "conversas e comandos", "imagem": "leitura de PDF", "audio": "áudios transcritos"}


def _valor(usd: float, dolar_brl: float | None) -> str:
    texto = f"US$ {usd:.4f}".replace(".", ",") if usd < 1 else f"US$ {usd:.2f}".replace(".", ",")
    return texto + (f" (≈ R$ {usd * dolar_brl:.2f})".replace(".", ",") if dolar_brl else "")


def painel(d: dict) -> str:
    if not d["registrando_desde"]:
        return "💲 Ainda não há uso da IA registrado. O registro começa na próxima mensagem."
    ano, mes = map(int, d["periodo"].split("-"))
    h, m = d["hoje"], d["mes"]
    tokens = f"{m['tokens_entrada'] + m['tokens_saida']:,}".replace(",", ".")  # 1.110.020
    linhas = ["💲 *Custo da IA* (OpenAI)",
              f"Hoje: *{_valor(h['custo_usd'], d['dolar_brl'])}* em {h['chamadas']} chamadas",
              f"{MESES[mes - 1].capitalize()}/{ano}: *{_valor(m['custo_usd'], d['dolar_brl'])}* em {m['chamadas']} "
              f"chamadas · {tokens} tokens"
              + (f" · {m['minutos_audio']:g} min de áudio".replace(".", ",") if m["minutos_audio"] else "")]
    if d["por_tipo"]:
        linhas.append("\nNo mês, por tipo:")
        linhas += [f"• {OPERACOES.get(t['operacao'], t['operacao'])} ({t['modelo']}): "
                   f"{_valor(t['custo_usd'], d['dolar_brl'])} · {t['chamadas']}" for t in d["por_tipo"]]
    if d["sem_preco"]:
        linhas.append(f"⚠️ {d['sem_preco']} chamadas de um modelo sem preço na tabela (não entram no total).")
    desde = datetime.fromisoformat(d["registrando_desde"])
    linhas.append(f"\n_Registro desde {desde:%d/%m/%Y}. Valores estimados pela tabela de preços da OpenAI; "
                  "a fatura é a referência final._")
    return "\n".join(linhas)
