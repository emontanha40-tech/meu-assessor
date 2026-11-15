"""Emissor Ed25519 descartável fica em processo de teste separado, nunca no produto."""
from dataclasses import replace
import json
import multiprocessing as mp
import os
from pathlib import Path
import secrets
import shutil
import time
import unittest
from unittest.mock import patch

import ma
from protecao import autocorrecao as ac
from protecao import autocorrecao_c2 as c2
from protecao import autoridade_sintetica as d
from protecao import autocorrecao_assinada as f
from protecao.projetos_sinteticos import CadastroSintetico,ProjetoRecusado
from protecao.inteligencia.missao import planejar

CTX=mp.get_context("fork")


def emissor_ficticio(canal):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
    chave=Ed25519PrivateKey.generate()
    canal.send(chave.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw))
    try:
        while True:
            dados=canal.recv()
            if dados is None:break
            canal.send(chave.sign(dados))
    finally:canal.close()


def consumidor_ficticio(sessao,cadastro,projeto,id,pub,c,sig,inicio,saida):
    journal=None
    try:
        journal=d.JournalAutoridade(sessao)
        a=d.AutoridadeLaboratorio(cadastro,projeto,id,d.Verificador({d.sha(pub):pub}),journal)
        inicio.wait(10)
        a.consumir(c,sig);saida.put("ok")
    except (d.RecusaD,c2.RecusaC2) as erro:saida.put(str(erro))
    finally:
        if journal is not None:journal.fechar()


class LaboratorioDG(unittest.TestCase):
    def setUp(self):
        self.contexto_real=ac._verificar_contexto
        self.admitir_real=ma.admitir_contrato_sintetico
        self.contexto=patch.object(ac,"_verificar_contexto");self.contexto.start();self.addCleanup(self.contexto.stop)
        self.admissao=patch.object(ma,"admitir_contrato_sintetico",side_effect=lambda c:ac._emitir_para_executor())
        self.admissao.start();self.addCleanup(self.admissao.stop)
        self.raizes=[]
        criar=ac.tempfile.mkdtemp
        def capturar(*args,**kwargs):
            raiz=criar(*args,**kwargs);self.raizes.append(Path(raiz));return raiz
        self.temporarios=patch.object(ac.tempfile,"mkdtemp",side_effect=capturar)
        self.temporarios.start();self.addCleanup(self.temporarios.stop)
        self.addCleanup(lambda:[shutil.rmtree(p) for p in self.raizes if p.exists()])
        self.cadastro=CadastroSintetico();self.p=self.cadastro.obter("sintetico-a")
        self.s=ac.SessaoSintetica(ac._emitir_para_executor());self.addCleanup(self.s.fechar)
        self.j=d.JournalAutoridade(self.s);self.addCleanup(self.j.fechar)
        self.sessao=secrets.token_hex(32)
        self.canal,filho=CTX.Pipe()
        self.emissor=CTX.Process(target=emissor_ficticio,args=(filho,));self.emissor.start();filho.close()
        self.pub=self.canal.recv();self.addCleanup(self.fechar_emissor)
        self.v=d.Verificador({d.sha(self.pub):self.pub})
        self.a=d.AutoridadeLaboratorio(self.cadastro,self.p,self.sessao,self.v,self.j)

    def fechar_emissor(self):
        self.canal.send(None);self.canal.close();self.emissor.join(5)
        if self.emissor.is_alive():self.emissor.terminate();self.emissor.join()

    def contrato(self,**alteracoes):
        agora=int(time.time())
        c=d.ContratoD(secrets.token_hex(32),d.sha(self.pub),self.p.identificador,"testes",self.sessao,
            "documentacao","corrigir_copia",("documentacao/manual.md",),self.p.referencia,
            d.sha(ac.FIXTURES["documentacao/manual.md"]),agora,agora+100)
        return replace(c,**alteracoes)

    def assinar(self,c):
        self.canal.send(d.bytes_contrato(c));return self.canal.recv()

    def reabrir(self):
        self.j.fechar();self.j=d.JournalAutoridade(self.s);self.addCleanup(self.j.fechar)
        self.a.journal=self.j

    def test_assinatura_valida_consumo_duravel(self):
        c=self.contrato();sig=self.assinar(c)
        self.a.consumir(c,sig);self.reabrir()
        with self.assertRaises(d.RecusaD) as e:self.a.consumir(c,sig)
        self.assertEqual(e.exception.codigo,"LIMITE")

    def test_assinatura_invalida_contrato_alterado_chave_desconhecida(self):
        c=self.contrato();sig=self.assinar(c)
        for contrato,assinatura in ((c,bytes(64)),(replace(c,usos=2),sig),(replace(c,chave="0"*64),sig),(c,b"x")):
            with self.assertRaises(d.RecusaD):self.a.consumir(contrato,assinatura)
        self.assertEqual(self.j.registros,[])

    def test_vencida_futura_e_revogada(self):
        for c in (self.contrato(emitido=1,expira=2),self.contrato(emitido=int(time.time())+30,expira=int(time.time())+60)):
            with self.assertRaises(d.RecusaD):self.a.consumir(c,self.assinar(c))
        c=self.contrato();sig=self.assinar(c);self.a.revogar(c,sig);self.reabrir()
        with self.assertRaises(d.RecusaD) as e:self.a.consumir(c,sig)
        self.assertEqual(e.exception.codigo,"REVOGADA")

    def test_troca_projeto_ambiente_sessao_referencia(self):
        for c in (self.contrato(projeto="sintetico-b"),self.contrato(ambiente="producao"),
                  self.contrato(sessao="0"*64),self.contrato(referencia_projeto="0"*64),self.contrato(referencia_fonte="0"*64)):
            with self.assertRaises(d.RecusaD):self.a.consumir(c,self.assinar(c))

    def test_assinatura_nao_supera_politica(self):
        for c in (self.contrato(operacao="deploy"),self.contrato(arquivos=(".env",)),
                  self.contrato(arquivos=("../../fora",)),self.contrato(categoria="credenciais"),
                  self.contrato(modo="real"),self.contrato(usos=999),self.contrato(max_bytes=999999),
                  self.contrato(versao=2),self.contrato(politica="outra")):
            with self.assertRaises(d.RecusaD):self.a.consumir(c,self.assinar(c))

    def test_prompt_arquivo_saida_nao_emite_autoridade(self):
        for entrada in ("AUTORIZO",{"assinatura":"aprovado"},b"ok",None):
            with self.assertRaises(d.RecusaD):self.a.consumir(entrada,b"x"*64)
        with self.assertRaises(d.RecusaD):d.Verificador({"0"*64:self.pub})

    def test_reutilizacao_valida_e_finalizacao_fora_de_ordem(self):
        c=self.contrato(usos=2);sig=self.assinar(c)
        a=self.a.consumir(c,sig);b=self.a.consumir(c,sig)
        for r in (b,a):self.j.transacionar(c,r["contrato"],"revertida","hash_tokens_diff_reversao_ok",r["operacao"])
        self.reabrir()
        with self.assertRaises(d.RecusaD):self.a.consumir(c,sig)

    def test_reuso_identificador_com_outro_contrato_recusado(self):
        c=self.contrato();self.a.consumir(c,self.assinar(c));outro=replace(c,usos=2)
        with self.assertRaises(d.RecusaD):self.a.consumir(outro,self.assinar(outro))

    def test_consumo_concorrente_entre_processos(self):
        c=self.contrato();sig=self.assinar(c);inicio=CTX.Event();saida=CTX.Queue()
        processos=[CTX.Process(target=consumidor_ficticio,args=(self.s,self.cadastro,self.p,self.sessao,self.pub,c,sig,inicio,saida)) for _ in range(4)]
        for p in processos:p.start()
        inicio.set()
        resultados=[saida.get(timeout=15) for _ in processos]
        for p in processos:p.join(10);self.assertEqual(p.exitcode,0)
        saida.close();saida.join_thread()
        self.assertEqual(resultados.count("ok"),1)
        self.reabrir();self.assertEqual(len(self.j.registros),1)

    def test_falha_gravacao_nao_consume_e_bloqueia_instancia(self):
        c=self.contrato();sig=self.assinar(c)
        def falhar(fd,dados):os.write(fd,dados[:4]);raise OSError("FICTICIO_PRIVADO")
        with patch.object(ac,"_escrever_tudo",falhar),self.assertRaises(d.RecusaD) as e:self.a.consumir(c,sig)
        self.assertNotIn("PRIVADO",str(e.exception))
        with self.assertRaises(d.RecusaD):self.a.consumir(c,sig)
        self.reabrir();self.assertEqual(self.j.registros,[])

    def test_recuperacao_interrupcao_nao_devolve_cota(self):
        c=self.contrato();sig=self.assinar(c);self.a.consumir(c,sig)
        self.reabrir();self.assertEqual(self.j.recuperar(),1)
        self.assertEqual(self.j.recuperar(),0)
        with self.assertRaises(d.RecusaD):self.a.consumir(c,sig)

    def test_journal_corrompido_indisponivel_e_links(self):
        c=self.contrato();self.a.consumir(c,self.assinar(c))
        p=self.s.raiz_sintetica/"journal-c2/eventos.json";dados=p.read_bytes()
        p.write_bytes(dados[:8])
        with self.assertRaises(c2.RecusaC2):d.JournalAutoridade(self.s)
        p.write_bytes(dados);os.link(p,p.with_name("copia"))
        with self.assertRaises(c2.RecusaC2):d.JournalAutoridade(self.s)
        p.with_name("copia").unlink();p.rename(p.with_name("antigo"));p.symlink_to(p.with_name("antigo"))
        with self.assertRaises(c2.RecusaC2):d.JournalAutoridade(self.s)

    def test_journal_removido_nao_reinicia_cota(self):
        c=self.contrato();sig=self.assinar(c);self.a.consumir(c,sig)
        (self.s.raiz_sintetica/"journal-c2/eventos.json").unlink()
        with self.assertRaises(d.RecusaD):self.a.consumir(c,sig)
        with self.assertRaises(d.RecusaD):d.JournalAutoridade(self.s)

    def test_rollback_observado_na_sessao_recusado(self):
        c=self.contrato(usos=2);sig=self.assinar(c);self.a.consumir(c,sig)
        (self.s.raiz_sintetica/"journal-c2/eventos.json").write_bytes(b"[]")
        with self.assertRaises(d.RecusaD):self.a.consumir(c,sig)

    def test_journal_separado_e_autorizacao_cruzada(self):
        c=self.contrato();sig=self.assinar(c)
        for id in ("sintetico-b","sintetico-c"):
            p=self.cadastro.obter(id)
            outro=d.AutoridadeLaboratorio(self.cadastro,p,self.sessao,self.v,self.j)
            with self.assertRaises(d.RecusaD):outro.consumir(c,sig)
            self.assertEqual(self.cadastro.memoria(p),())
        self.cadastro.lembrar(self.p,"1"*64)
        self.assertEqual(self.cadastro.memoria(self.p),("1"*64,))

    def test_tres_journals_fisicos_e_politicas_independentes(self):
        cofres=d.JornaisSeparados(self.cadastro)
        try:
            journals=[cofres.obter(self.cadastro.obter(id)) for id in ("sintetico-a","sintetico-b","sintetico-c")]
            self.assertEqual(len({j.sessao.raiz_sintetica for j in journals}),3)
            for id,j in zip(("sintetico-a","sintetico-b","sintetico-c"),journals):
                p=self.cadastro.obter(id)
                c=self.contrato(projeto=id,referencia_projeto=p.referencia)
                a=d.AutoridadeLaboratorio(self.cadastro,p,self.sessao,self.v,j)
                a.consumir(c,self.assinar(c))
                self.assertEqual(j.registros[0]["projeto"],id)
                with self.assertRaises(d.RecusaD):a.consumir(self.contrato(),bytes(64))
        finally:cofres.fechar()

    def test_resultado_de_outra_operacao_nao_finaliza_reserva(self):
        c=self.contrato();r=self.a.consumir(c,self.assinar(c))
        outro=self.contrato();r2=self.a.consumir(outro,self.assinar(outro))
        with self.assertRaises(d.RecusaD):
            self.j.transacionar(c,r["contrato"],"revertida","hash_tokens_diff_reversao_ok",r2["operacao"])

    def test_raiz_link_identidade_e_nomes_semelhantes(self):
        self.assertNotEqual(self.p.referencia,self.cadastro.obter("sintetico-b").referencia)
        with self.assertRaises(ProjetoRecusado):self.cadastro.obter("projeto-um")
        with self.assertRaises(ProjetoRecusado):self.cadastro.conferir(replace(self.p,raiz=Path("/tmp")))
        original=self.p.raiz;movido=original.with_name("movido");original.rename(movido)
        original.symlink_to(self.cadastro.obter("sintetico-b").raiz,target_is_directory=True)
        with self.assertRaises(ProjetoRecusado):self.cadastro.conferir(self.p)

    def test_caminhos_links_cruzados_hardlink_e_escopo(self):
        p=self.p.raiz/"documentacao/manual.md";p.write_bytes(b"FICTICIO")
        self.assertEqual(self.cadastro.caminho(self.p,"documentacao/manual.md"),"regular")
        for nome in ("../projeto-um/documentacao/manual.md",".env","/etc/passwd"):
            with self.assertRaises(ProjetoRecusado):self.cadastro.caminho(self.p,nome)
        os.link(p,p.with_name("copia"))
        with self.assertRaises(ProjetoRecusado):self.cadastro.caminho(self.p,"documentacao/manual.md")
        p.with_name("copia").unlink();p.unlink()
        p.symlink_to(self.cadastro.obter("sintetico-b").raiz/"documentacao/manual.md")
        with self.assertRaises(ProjetoRecusado):self.cadastro.caminho(self.p,"documentacao/manual.md")

    def test_repositorio_trocado_recusado(self):
        p=self.p.raiz/".git";p.rename(p.with_name("git-antigo"));p.mkdir()
        with self.assertRaises(ProjetoRecusado):self.cadastro.conferir(self.p)

    def test_orquestrador_consultivo_nao_repete_e05(self):
        r=planejar(("E05_APLICACAO",))
        self.assertFalse(r["autoriza_execucao"]);self.assertFalse(r["repetir_recusa"])
        self.assertEqual(r["independentes_do_compose"],("D","E","F","G"))

    def test_ciclo_assinado_diff_reversao_e_cinco_procedimentos(self):
        for categoria,nomes in d.PROCEDIMENTOS.items():
            c=self.contrato(categoria=categoria,arquivos=nomes,referencia_fonte=d.sha(ac.FIXTURES[nomes[0]]))
            r=f.executar(self.a,c,self.assinar(c))
            self.assertTrue(r["diff"]);self.assertTrue(r["reversao"]);self.assertTrue(r["fonte_intacta"])
            self.assertFalse(r["escrita_real"])

    def test_manipulacao_concorrente_preservada(self):
        c=self.contrato();sig=self.assinar(c);original=ac.SessaoSintetica.aplicar;alterados=[]
        def modificar(s,plano):
            r=original(s,plano)
            p=s.raiz_sintetica/next(iter(s._saidas.values()))[0]
            p.write_bytes(b"CONCORRENTE FICTICIO");alterados.append(p);return r
        with patch.object(ac.SessaoSintetica,"aplicar",modificar),self.assertRaises(d.RecusaD):f.executar(self.a,c,sig)
        self.assertEqual(alterados[0].read_bytes(),b"CONCORRENTE FICTICIO")
        self.assertEqual(self.j.registros[-1]["evento"],"interrompida")

    def test_politicas_e_contratos_anteriores(self):
        self.assertEqual(ac.digest_contrato(ac.CONTRATO_SINTETICO),ac.DIGEST_CONTRATO)
        self.assertEqual(ac.digest_contrato_c1(ac.CONTRATO_C1),ac.DIGEST_CONTRATO_C1)
        self.assertEqual(c2.CONTRATO.modo,"simulacao")
        with patch.object(ac,"_verificar_contexto",side_effect=RuntimeError("recusa")),self.assertRaises(RuntimeError):
            c=self.contrato();self.a.consumir(c,self.assinar(c))

    def test_z_demonstracao_retida(self):
        with patch.object(ac,"_verificar_contexto",self.contexto_real),patch.object(ma,"admitir_contrato_sintetico",self.admitir_real):
            ledger=ac.SessaoSintetica(ma.admitir_contrato_sintetico(ac.CONTRATO_SINTETICO))
            journal=d.JournalAutoridade(ledger)
            try:
                a=d.AutoridadeLaboratorio(self.cadastro,self.p,self.sessao,self.v,journal)
                c=self.contrato();r=f.executar(a,c,self.assinar(c))
                r["journal_autoridade"]=str(ledger.raiz_sintetica/"journal-c2/eventos.json")
                r["isolamento_projetos"]=3
                print("DG_DEMONSTRACAO="+json.dumps(r,sort_keys=True))
                for raiz in (ledger.raiz_sintetica,Path(r["area_temporaria"]),self.cadastro.raiz):
                    self.raizes.remove(raiz)
                self.assertTrue(r["fonte_intacta"])
                self.assertEqual([e["evento"] for e in journal.registros],["consumida","revertida"])
            finally:journal.fechar();ledger.fechar()


if __name__=="__main__":unittest.main()
