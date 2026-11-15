"""F: integra C, journal C.2 e autoridade D somente em cópias sintéticas."""
import difflib
import json
import re

from protecao import autocorrecao as ac
from protecao import autocorrecao_c2 as c2
from protecao.autoridade_sintetica import sha, RecusaD


def identificar(categoria):
    if categoria not in ac.CATEGORIAS:raise RecusaD("POLITICA")
    return {"problema":"fixture_mecanica_conhecida", "risco":"baixo_sintetico",
            "procedimento":categoria,"autoriza_execucao":False}


def executar(autoridade, contrato, assinatura):
    """Sem destino livre. ma continua exigido para a admissão e todas as checagens."""
    autoridade.conferir(contrato,assinatura)
    from ma import admitir_contrato_sintetico
    s=ac.SessaoSintetica(admitir_contrato_sintetico(ac.CONTRATO_SINTETICO))
    j=None;reserva=None
    try:
        nome=contrato.arquivos[0]
        antes,estado=s._ler(nome)
        if sha(antes)!=contrato.referencia_fonte:raise RecusaD("CONFLITO")
        problema=identificar(contrato.categoria)
        plano=s.planejar(contrato.categoria,contrato.arquivos)
        # Consumo persistente antes da primeira alteração da cópia corretiva.
        reserva=autoridade.consumir(contrato,assinatura)
        j=c2.Journal(s) if nome==c2.ARQUIVO else None
        op=reserva["operacao"]
        if j is not None:
            j.registrar(op,contrato.sessao,"reservada",sha(antes),sha(antes),"reserva_duravel")
            j.registrar(op,contrato.sessao,"planejada",sha(antes),sha(antes),"plano_fechado")
        s.aplicar(plano);depois=s.ler_visao(nome)
        if j is not None:j.registrar(op,contrato.sessao,"aplicada",sha(antes),sha(depois),"copia_transformada")
        esperado=ac._transformar(contrato.categoria,nome,antes)
        if depois!=esperado or len(depois)>contrato.max_bytes or s._ler(nome)[1]!=estado:raise RecusaD("CONFLITO")
        # Para Markdown/texto: tokens idênticos. JSON: equivalência de objetos,
        # permitindo somente a correção literal fictícia já fixada na Etapa C.
        if nome.endswith(".json"):
            original=json.loads(antes);novo=json.loads(depois)
            if contrato.categoria=="diagnostico":
                original["mensagem"]=original["mensagem"].replace("isolameto nao homologado","isolamento não homologado")
            if novo!=original:raise RecusaD("CONFLITO")
        elif re.findall(rb"\S+",antes)!=re.findall(rb"\S+",depois):raise RecusaD("CONFLITO")
        diff="".join(difflib.unified_diff(antes.decode().splitlines(keepends=True),depois.decode().splitlines(keepends=True),fromfile="ficticio:antes",tofile="ficticio:depois"))
        if not diff:raise RecusaD("CONFLITO")
        s._criar_novo("revisoes/demonstracao-assinada.patch",diff.encode())
        if j is not None:j.registrar(op,contrato.sessao,"verificada",sha(antes),sha(depois),"tokens_diff_hash_ok")
        autoridade.conferir(contrato,assinatura)
        s.reverter()
        if s.ler_visao(nome)!=antes:raise RecusaD("CONFLITO")
        if j is not None:j.registrar(op,contrato.sessao,"revertida",sha(antes),sha(depois),"visao_original")
        recibo=autoridade.journal.transacionar(contrato,reserva["contrato"],"revertida","hash_tokens_diff_reversao_ok",op)
        autoridade.cadastro.lembrar(autoridade.projeto,recibo["digest"])
        r={"modo":"simulacao","status":"aprovado","projeto":contrato.projeto,"problema":problema,
           "operacao":op,"contrato":reserva["contrato"],"arquivo":nome,"diff":diff,"hash_antes":sha(antes),
           "hash_depois":sha(depois),"fonte_intacta":s._ler(nome)[1]==estado,
           "reversao":True,"area_temporaria":str(s.raiz_sintetica),"escrita_real":False}
        s._criar_novo("relatorios/entrega-dg.json",(json.dumps(r,sort_keys=True,indent=2)+"\n").encode())
        return r
    except BaseException:
        s.reverter()
        if reserva is not None and not autoridade.journal.falhou:
            try:autoridade.journal.transacionar(contrato,reserva["contrato"],"interrompida","conflito",reserva["operacao"])
            except Exception:pass  # falha continua bloqueante; recuperação não devolve uso
        raise RecusaD("CONFLITO") from None
    finally:
        try:
            if j is not None:j.fechar()
        finally:s.fechar()
