"""Matrix 2.0 A/B: análise consultiva; não executa nem autoriza operações."""
from .analise import ContextoObservado, avaliar, interpretar_codigo
from .memoria import validar_memoria, consultar_evidencia

__all__ = ["ContextoObservado", "avaliar", "interpretar_codigo", "validar_memoria", "consultar_evidencia"]
