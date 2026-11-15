"""Confere, ANTES de atualizar o backend, as 7 variáveis da política operacional (MA-UNIFICADO-02, 13/11/2026).

Sem elas o código atual sobe em homologação e bloqueia WhatsApp, IA e agendador. Este script:
 - lê do .env só os NOMES e se o valor é um booleano/modo válido (nunca mostra valores nem outras chaves);
 - confere se o docker-compose.yml repassa cada variável ao serviço app;
 - não reinicia, não altera e não conecta em nada. Saída 0 = pronto; 1 = falta algo.
Uso, na raiz do projeto:  python3 scripts/conferir-politica-env.py
"""
from pathlib import Path
import re
import sys

RAIZ = Path(__file__).resolve().parents[1]
VARIAVEIS = ("MODO_OPERACIONAL", "WHATSAPP_HABILITADO", "IA_HABILITADA", "AGENDADOR_HABILITADO", "OAUTH_HABILITADO",
             "INTEGRACOES_EXTERNAS_HABILITADAS", "ROTINAS_AUTOMATICAS_HABILITADAS")
BOOL = {"true", "false", "1", "0", "yes", "no", "on", "off"}


def main() -> int:
    env = {}
    for linha in (RAIZ / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in linha and not linha.lstrip().startswith("#"):
            k, v = linha.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'").lower()
    compose = (RAIZ / "docker-compose.yml").read_text(encoding="utf-8")
    bloco_app = re.search(r"^  app:\n(.*?)(?=^  \S)", compose, re.S | re.M)
    app = bloco_app.group(1) if bloco_app else ""
    falta = 0
    for nome in VARIAVEIS:
        no_env = nome in env
        valido = no_env and (env[nome] in ("producao", "homologacao") if nome == "MODO_OPERACIONAL" else env[nome] in BOOL)
        no_compose = re.search(rf"^\s+{nome}:\s*\$\{{{nome}", app, re.M) is not None
        ok = no_env and valido and no_compose
        falta += not ok
        print(f"[{'ok' if ok else 'FALTA'}] {nome}: .env={'sim' if no_env else 'não'}"
              f"{'' if not no_env else (' (formato válido)' if valido else ' (FORMATO INVÁLIDO)')}, compose={'sim' if no_compose else 'não'}")
    print("PRONTO" if not falta else f"NÃO PRONTO: {falta} de {len(VARIAVEIS)} variáveis com pendência. Não reinicie o app.")
    return 0 if not falta else 1


if __name__ == "__main__":
    sys.exit(main())
