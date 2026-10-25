"""Texto do WhatsApp para o lembrete dos boletins (só formatação: recebe `lembrete.dados_lembrete`)."""
from assessor.comum import mes_extenso


def lembrete(d: dict) -> str:
    mes = mes_extenso(d["periodo"])
    if d["repeticao"]:
        return (f"🔁 *Lembrete: {d['nome']}*\nAinda não lemos os números de *{mes}*. Quando puder, abra "
                "o Claude no PC e me chame: *vamos ler os indicadores*. Confira também se chegou no seu e-mail da "
                f"igreja o \"{d['assunto_email']}\" (fica fixado no topo e sinalizado).")
    return (f"📊 *Indicadores do Power BI — {d['nome']}*\n"
            f"Pelo ciclo que observamos, os números de *{mes}* devem ter saído "
            f"(costuma atualizar por volta do dia {d['dia']}). No seu e-mail da igreja deve ter chegado "
            f"\"{d['assunto_email']}\".\n\n"
            "Para lermos juntos, como da última vez:\n"
            "1. Abra o Claude no PC, no projeto Meu Assessor, e me chame: *vamos ler os indicadores*.\n"
            "2. Deixe o Power BI aberto e logado com a sua conta da igreja no navegador do Claude.\n"
            "3. Se puder, exporte do ACMS o CSV de membros atualizado, para eu cruzar com o Power BI.\n\n"
            "Eu leio os indicadores, os pontos do 7Mount, a tabela por igreja e comparo com o mês anterior.")
