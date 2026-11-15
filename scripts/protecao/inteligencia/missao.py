"""Planejamento D–G consultivo. Reutiliza diagnósticos/evidência sem autorizar I/O."""
from .analise import interpretar_codigo
from .memoria import consultar_evidencia


def planejar(bloqueios=()):
    if type(bloqueios) is not tuple:raise ValueError("entrada inválida")
    return {"executor":"scripts/ma.py","autoriza_execucao":False,
        "dependencias":{"D":(),"E":("D",),"F":("D","E"),"G":("D",)},
        "independentes_do_compose":("D","E","F","G"),
        "bloqueios":tuple(interpretar_codigo(c) for c in bloqueios),
        "repetir_recusa":False,"escrita_real":False}


def evidencia_atual(documento,id,versoes,assinaturas,contexto_validado=False):
    return consultar_evidencia(documento,id,versoes,assinaturas,contexto_validado)
