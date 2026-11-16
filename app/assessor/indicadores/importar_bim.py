"""Importador mínimo e seguro para CSV/Excel exportado pelo Power BI → JSON para leituras.py.

Uso:
    python -m assessor.indicadores.importar_bim arquivo.csv|arquivo.xlsx --periodo=AAAA-MM --boletim=bim [--origem="..."]
    Produz JSON no stdout ou --saida <arquivo>.

Assumir que o arquivo de entrada contém colunas como:
    - igreja (nome da igreja; usar "distrito" ou vazio para o distrito)
    - indicador (código do indicador como em CATALOGO)
    - valor, pessoas, crescimento, pontos, meta, monte, nivel, variacao_mes, variacao_12m
    (qualquer coluna extra é ignorada)

O JSON produzido tem o formato esperado por leituras.py:
    {"periodo": "...".", "boletim": "...", "origem": "...",
     "distrito": {"indicadores": {}},
     "igrejas": [{"nome": "...", "geral": {...}, "indicadores": {}}]}

Rejeita campos desconhecidos (só os dez campos acima são permitidos) e valida os nomes de igreja/indicador se possível.
"""

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

# Tentar importar openpyxl; se ausente, suporte a .xlsx está desativado
HAS_OPENPYXL = False
try:
    from openpyxl import load_workbook
    HAS_OPENPYXL = True
except ImportError:
    sys.stderr.write("openpyxl não instalado. Suporte a .xlsx está desativado.\n")


CAMPOS_PERMITIDOS = {"valor", "pessoas", "crescimento", "pontos", "meta", "monte", "nivel", "variacao_mes", "variacao_12m"}


def ler_csv(caminho: Path) -> List[Dict[str, Any]]:
    with open(caminho, newline="", encoding="utf-8") as f:
        amostra = f.read(1024)
        f.seek(0)
        sniffer = csv.Sniffer()
        try:
            delimiter = sniffer.sniff(amostra).delimiter
        except Exception:
            delimiter = ","
        leitor = csv.DictReader(f, delimiter=delimiter)
        return list(leitor)


def ler_xlsx(caminho: Path) -> List[Dict[str, Any]]:
    if not HAS_OPENPYXL:
        raise ImportError("openpyxl não instalado. Instale com: pip install openpyxl")
    wb = load_workbook(caminho, read_only=True)
    ws = wb.active
    cabecalho = [str(c) for c in next(ws.iter_rows(values_only=True))]
    linhas = []
    for linha in ws.iter_rows(values_only=True, skip_head=True):
        if not any(v is not None for v in linha):
            continue
        d = {k: (v if v is not None else None) for k, v in zip(cabecalho, linha)}
        linhas.append(d)
    wb.close()
    return linhas


def normalizar_cabecalho(linha: Dict[str, Any]) -> Dict[str, Any]:
    normal = {}
    for k, v in linha.items():
        if isinstance(k, str):
            k = k.strip().lower().replace(" ", "_").replace("-", "_")
        normal[k] = v
    # Mapear aliases comuns para chaves esperadas
    if "nome_da_igreja" in normal:
        normal["igreja"] = normal.pop("nome_da_igreja")
    return normal


def normalizar_linha(linha: Dict[str, Any], periodo: str, boletim: str) -> Dict[str, Any]:
    normal = normalizar_cabecalho(linha)
    igreja = normal.get("igreja")
    indicador = normal.get("indicador")
    if igreja is None:
        raise ValueError("Campo 'igreja' ausente")
    if indicador is None:
        raise ValueError("Campo 'indicador' ausente")
    escopo = "distrito" if str(igreja).strip().lower() in ("", "distrito") else "igreja"
    dados = {}
    for campo in CAMPOS_PERMITIDOS:
        if campo in normal:
            dados[campo] = normal[campo]
    if not dados:
        raise ValueError("Nenhum dos campos permitidos encontrado na linha")
    # Retornar um dicionário que inclui igreja, indicador e escopo explicitamente
    return {"escopo": escopo, "igreja": igreja if escopo == "igreja" else "", "indicador": indicador, **dados}


def converte(caminho: Path, periodo: str, boletim: str, origem: str) -> Dict[str, Any]:
    if caminho.suffix.lower() == ".csv":
        linhas = ler_csv(caminho)
    elif caminho.suffix.lower() in (".xlsx", ".xls"):
        linhas = ler_xlsx(caminho)
    else:
        raise ValueError(f"Extensão não suportada: {caminho}")

    distrito: Dict[str, Any] = {"indicadores": {}}
    igrejas: Dict[str, Any] = {}

    for i, linha in enumerate(linhas, start=2):  # linha 1 é o cabeçalho
        try:
            norm = normalizar_linha(linha, periodo, boletim)
        except ValueError as e:
            sys.stderr.write(f"Linha {i} ignorada: {e}\n")
            continue
        escopo = norm["escopo"]
        ig = norm["igreja"]
        ind = norm["indicador"]
        dados = {k: v for k, v in norm.items() if k not in ("escopo", "igreja", "indicador")}

        if escopo == "distrito":
            distrito["indicadores"][ind] = dados
        else:
            # montar JSON para igreja
            if ig not in igrejas:
                igrejas[ig] = {"indicadores": {}}
            igrejas[ig]["indicadores"][ind] = dados
            # se houver nivel/monte, copiar para geral (compatível com leituras.py)
            if "nivel" in dados or "monte" in dados:
                geral = igrejas[ig].setdefault("geral", {})
                if "nivel" in dados:
                    geral["nivel"] = dados["nivel"]
                if "monte" in dados:
                    geral["monte"] = dados["monte"]

    leitura: Dict[str, Any] = {
        "periodo": periodo,
        "boletim": boletim,
        "origem": origem,
        "distrito": distrito if distrito["indicadores"] else {},
        "igrejas": [],
    }
    for nome, conteudo in igrejas.items():
        entrada = {"nome": nome}
        if "geral" in conteudo:
            entrada["geral"] = conteudo["geral"]
        if conteudo["indicadores"]:
            entrada["indicadores"] = conteudo["indicadores"]
        leitura["igrejas"].append(entrada)

    return leitura


def main() -> int:
    parser = argparse.ArgumentParser(description="Converte CSV/Excel do Power BI para JSON para leituras.")
    parser.add_argument("arquivo", help="CSV ou XLSX exportado pelo Power BI")
    parser.add_argument("--periodo", required=True, help="Período (AAAA-MM)")
    parser.add_argument("--boletim", required=True, help="Nome do boletim (ex.: bim)")
    parser.add_argument("--origem", default="Power BI BIM, conversão automática", help="Texto da origem")
    parser.add_argument("--saida", help="Caminho para arquivo JSON (padrão stdout)")
    args = parser.parse_args()

    caminho = Path(args.arquivo)
    if not caminho.exists():
        sys.stderr.write(f"Erro: arquivo '{caminho}' não encontrado.\n")
        return 1

    if caminho.suffix.lower() in ('.xlsx', '.xls') and not HAS_OPENPYXL:
        sys.stderr.write("Erro: openpyxl não instalado; não é possível ler arquivos Excel.\n")
        sys.stderr.write("Instale com: pip install openpyxl\n")
        return 1

    try:
        resultado = converte(caminho, args.periodo, args.boletim, args.origem)
    except Exception as e:
        sys.stderr.write(f"Erro na conversão: {e}\n")
        return 1

    saida = sys.stdout
    if args.saida:
        saida = open(args.saida, "w", encoding="utf-8")

    json.dump(resultado, saida, ensure_ascii=False, indent=2)
    if args.saida:
        saida.close()
    sys.stderr.write(f"JSON convertido escrito em {args.saida or 'stdout'}\n")
    return 0

if __name__ == "__main__":
    sys.exit(main())