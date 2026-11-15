"""Registro técnico estrito. Sem escrita, execução, permissões ou texto privado livre."""
import hashlib
import json
import re
from datetime import date

CHAVES = {"id", "natureza", "causa", "solucao", "evidencia", "resultado", "executados", "ignorados",
          "data", "versoes", "assinaturas", "condicoes", "riscos"}
CAUSAS = {"sandbox_herdado_nao_comprovado", "classificador_agregava_etapas"}
SOLUCOES = {"nenhuma_correcao_do_sandbox", "diagnostico_por_linha"}
CONDICOES = {"mesmo_executor", "mesmas_versoes", "mesmas_assinaturas", "contexto_validado"}
RISCOS = {"causa_nao_comprovada", "kernel_nao_homologado", "sem_permissoes_adicionais"}
ASSINATURAS = {"politica", "perfil", "classificador"}


def _exigir(condicao):
    if not condicao:raise ValueError("registro técnico inválido; conteúdo omitido")


def validar_memoria(documento):
    _exigir(type(documento) is dict and set(documento) == {"schema", "projeto", "registros"})
    _exigir(type(documento["schema"]) is int and documento["schema"] == 1 and documento["projeto"] == "meu-assessor")
    _exigir(type(documento["registros"]) is list and len(documento["registros"]) <= 100)
    vistos = set()
    for r in documento["registros"]:
        _exigir(type(r) is dict and set(r) == CHAVES)
        _exigir(r["id"] in ("GM-SBX-001", "GM-DIAG-001") and r["id"] not in vistos)
        vistos.add(r["id"])
        _exigir(all(type(r[n]) is str for n in ("natureza", "causa", "solucao", "evidencia", "resultado")))
        _exigir(r["natureza"] in ("hipotese", "comprovada") and r["causa"] in CAUSAS and r["solucao"] in SOLUCOES)
        _exigir(r["evidencia"] in ("diagnostico_sanitizado", "regressao_protegida"))
        _exigir(r["resultado"] in ("bloqueado", "historico_aprovado"))
        _exigir(all(type(r[n]) is int and 0 <= r[n] <= 100000 for n in ("executados", "ignorados")))
        _exigir(type(r["data"]) is str and len(r["data"]) == 10)
        try:date.fromisoformat(r["data"])
        except ValueError:raise ValueError("data técnica inválida") from None
        v = r["versoes"]
        _exigir(type(v) is dict and set(v) == {"python", "sistema"})
        _exigir(all(type(x) is str and re.fullmatch(r"[0-9]{1,3}\.[0-9]{1,3}(?:\.[0-9]{1,3})?", x) for x in v.values()))
        a = r["assinaturas"]
        _exigir(type(a) is dict and set(a) == ASSINATURAS)
        _exigir(all(type(x) is str and re.fullmatch(r"[a-f0-9]{64}", x) for x in a.values()))
        for chave, permitidos in (("condicoes", CONDICOES), ("riscos", RISCOS)):
            _exigir(type(r[chave]) is list and len(r[chave]) <= len(permitidos)
                    and all(type(x) is str and x in permitidos for x in r[chave]))
        _exigir(set(r["condicoes"]) == CONDICOES)
        if r["causa"] == "sandbox_herdado_nao_comprovado":
            _exigir(r["natureza"] == "hipotese" and r["resultado"] == "bloqueado")
        if r["id"] == "GM-SBX-001":
            _exigir(r["causa"] == "sandbox_herdado_nao_comprovado"
                    and r["solucao"] == "nenhuma_correcao_do_sandbox"
                    and r["evidencia"] == "diagnostico_sanitizado")
        else:
            _exigir(r["causa"] == "classificador_agregava_etapas" and r["natureza"] == "comprovada"
                    and r["resultado"] == "historico_aprovado" and r["solucao"] == "diagnostico_por_linha"
                    and r["evidencia"] == "regressao_protegida")
    # Cópia impede mutação do registro original pelo consumidor.
    return json.loads(json.dumps(documento, sort_keys=True))


def consultar_evidencia(documento, identificador, versoes, assinaturas, contexto_validado=False):
    base = {"reutilizavel_como_referencia": False, "autoriza_execucao": False,
            "substitui_validacao_atual": False, "repetir_automaticamente": False}
    try:
        d = validar_memoria(documento)
    except (ValueError, TypeError, KeyError):
        return {**base, "estado": "memoria_recusada"}
    if type(identificador) is not str or identificador not in ("GM-SBX-001", "GM-DIAG-001"):
        return {**base, "estado": "registro_desconhecido"}
    r = next((r for r in d["registros"] if r["id"] == identificador), None)
    if r is None:return {**base, "estado": "registro_ausente"}
    if contexto_validado is not True or versoes != r["versoes"] or assinaturas != r["assinaturas"]:
        return {**base, "estado": "condicoes_divergentes"}
    return {**base, "estado": "referencia_historica", "reutilizavel_como_referencia": True,
            "natureza": r["natureza"], "causa_comprovada": r["natureza"] == "comprovada"}


def fingerprint_de_hashes(assinaturas):
    _exigir(type(assinaturas) is dict and set(assinaturas) == ASSINATURAS)
    _exigir(all(type(x) is str and re.fullmatch(r"[a-f0-9]{64}", x) for x in assinaturas.values()))
    return hashlib.sha256(json.dumps(assinaturas, sort_keys=True).encode()).hexdigest()
