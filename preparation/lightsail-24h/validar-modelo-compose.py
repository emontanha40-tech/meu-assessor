"""Valida em memória um modelo normalizado. Não invoca Docker nem lê .env.

O executor protegido de compose config ainda precisa de autorização e implementação.
"""
def validar(modelo):
    erros = []
    if not isinstance(modelo, dict) or not isinstance(modelo.get("services"), dict):
        return ("modelo inválido",)
    servicos = modelo["services"]
    if (not isinstance(modelo.get("networks"), dict)
            or any(not isinstance(v, dict) for v in modelo["networks"].values())
            or any(not isinstance(v, dict) for v in servicos.values())):
        return ("estrutura de configuração inválida",)
    app = servicos.get("app", {})
    if (not isinstance(app.get("environment", {}), dict)
            or not isinstance(app.get("networks", {}), dict)
            or not isinstance(app.get("ports", []), list)):
        return ("estrutura de aplicação inválida",)
    for nome in ("postgres", "redis", "app", "evolution", "n8n", "backup"):
        if not isinstance(servicos.get(nome), dict):
            erros.append("serviço obrigatório ausente")
    for nome in ("postgres", "redis"):
        if servicos.get(nome, {}).get("ports"):
            erros.append("porta de dados publicada")
    for nome, perfil in (("evolution", "whatsapp"), ("n8n", "automacoes"),
                         ("backup", "backup")):
        if servicos.get(nome, {}).get("profiles") != [perfil]:
            erros.append("perfil operacional inválido")
    for nome in ("dados", "cache", "entrada"):
        rede = modelo.get("networks", {}).get(nome, {})
        if rede.get("internal") is not True:
            erros.append("rede interna obrigatória")
    app = servicos.get("app", {})
    ambiente = app.get("environment", {})
    if ambiente.get("MODO_OPERACIONAL") != "homologacao":
        erros.append("homologação não configurada")
    for flag in ("AGENDADOR_HABILITADO", "WHATSAPP_HABILITADO", "OAUTH_HABILITADO", "IA_HABILITADA",
                 "INTEGRACOES_EXTERNAS_HABILITADAS", "ROTINAS_AUTOMATICAS_HABILITADAS"):
        if ambiente.get(flag) != "false":
            erros.append("efeito operacional não fechado")
    if any(modelo["networks"].get(n, {}).get("internal") is not True for n in app.get("networks", {})):
        erros.append("homologação com rede de saída")
    for porta in app.get("ports", []):
        if not isinstance(porta, dict) or porta.get("host_ip") != "127.0.0.1":
            erros.append("ingresso não restrito")
    if app.get("command") != ["uvicorn", "assessor.main:app", "--host", "0.0.0.0", "--port", "8000"]:
        erros.append("startup não aprovado")
    return tuple(erros)
