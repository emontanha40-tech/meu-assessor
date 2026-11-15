"""Reutiliza fixtures D–G; nenhuma chave operacional ou identidade do proprietário."""
from dataclasses import replace
import json
import os
from pathlib import Path
import secrets
import time
import threading
import queue
import unittest
from unittest.mock import patch

import test_autoridade as dg
from protecao import aprovacao_sintetica as h
from protecao import autoridade_sintetica as d
from protecao import autocorrecao as ac
from protecao import autocorrecao_assinada as f


def processo_hi(s,cadastro,p,sessao,raiz,manifesto,msig,aprovacao,asig,c,sig,acao,inicio,saida):
    j=None
    try:
        j=d.JournalAutoridade(s)
        v=h.VerificadorComAprovacao(raiz,manifesto,msig,manifesto.epoca,d.sha(h.bytes_cadastro(manifesto)))
        v.registrar_aprovacao(aprovacao,asig)
        a=d.AutoridadeLaboratorio(cadastro,p,sessao,v,j)
        inicio.wait(10)
        if acao=="recuperar":saida.put("recuperadas="+str(j.recuperar()))
        else:a.consumir(c,sig);saida.put("ok")
    except (d.RecusaD,h.RecusaH) as erro:saida.put(str(erro))
    finally:
        if j is not None:j.fechar()


class PreparacaoHI(unittest.TestCase):
    fechar_emissor=dg.LaboratorioDG.fechar_emissor
    contrato=dg.LaboratorioDG.contrato
    assinar=dg.LaboratorioDG.assinar
    reabrir=dg.LaboratorioDG.reabrir

    def setUp(self):
        dg.LaboratorioDG.setUp(self)
        self.raiz_canal,filho=dg.CTX.Pipe()
        self.raiz_emissor=dg.CTX.Process(target=dg.emissor_ficticio,args=(filho,))
        self.raiz_emissor.start();filho.close()
        self.raiz_pub=self.raiz_canal.recv()
        self.addCleanup(self.fechar_raiz)
        agora=int(time.time())
        self.manifesto=h.CadastroPublico(1,self.pub.hex(),("sintetico-a","sintetico-b","sintetico-c"),agora,agora+115)
        self.msig=self.assinar_raiz(h.bytes_cadastro(self.manifesto))
        self.v=self.verificador()
        self.a.verificador=self.v

    def fechar_raiz(self):
        self.raiz_canal.send(None);self.raiz_canal.close();self.raiz_emissor.join(5)
        if self.raiz_emissor.is_alive():self.raiz_emissor.terminate();self.raiz_emissor.join()

    def assinar_raiz(self,dados):
        self.raiz_canal.send(dados);return self.raiz_canal.recv()

    def verificador(self,manifesto=None,assinatura=None,epoca=None,pin=None):
        m=manifesto or self.manifesto
        return h.VerificadorComAprovacao(self.raiz_pub,m,assinatura or self.msig,
            m.epoca if epoca is None else epoca,pin or d.sha(h.bytes_cadastro(m)))

    def aprovar(self,c,**alteracoes):
        agora=int(time.time())
        a=h.Aprovacao(d.sha(d.bytes_contrato(c)),d.sha(h.bytes_cadastro(self.manifesto)),
            secrets.token_hex(32),self.sessao,c.usos,agora,min(c.expira,self.manifesto.expira))
        a=replace(a,**alteracoes)
        self.canal.send(h.bytes_aprovacao(a));sig=self.canal.recv()
        self.v.registrar_aprovacao(a,sig)
        return a,sig

    def processo(self,c,sig,a,asig,acao="consumir"):
        inicio=dg.CTX.Event();saida=dg.CTX.Queue()
        p=dg.CTX.Process(target=processo_hi,args=(self.s,self.cadastro,self.p,self.sessao,self.raiz_pub,
            self.manifesto,self.msig,a,asig,c,sig,acao,inicio,saida))
        p.start();inicio.set();r=saida.get(timeout=15);p.join(10)
        self.assertEqual(p.exitcode,0);saida.close();saida.join_thread();return r

    def test_papeis_independentes_sem_chaves_privadas_no_verificador(self):
        self.assertNotEqual(self.emissor.pid,os.getpid())
        self.assertNotEqual(self.raiz_emissor.pid,self.emissor.pid)
        self.assertNotEqual(self.raiz_pub,self.pub)
        fonte=Path(h.__file__).read_text()
        self.assertNotIn("Ed25519PrivateKey",fonte)
        self.canal.send(h.bytes_cadastro(self.manifesto));autoassinada=self.canal.recv()
        with self.assertRaises(h.RecusaH):self.verificador(assinatura=autoassinada)

    def test_aprovacao_separada_obrigatoria_e_valida(self):
        c=self.contrato();sig=self.assinar(c)
        with self.assertRaises(h.RecusaH):self.a.consumir(c,sig)
        self.aprovar(c);self.a.consumir(c,sig)
        with self.assertRaises(d.RecusaD):self.a.consumir(c,sig)

    def test_pacote_humano_adulterado_ou_prompt_recusado(self):
        c=self.contrato();a,sig=self.aprovar(c)
        with self.assertRaises(h.RecusaH):self.v.registrar_aprovacao(replace(a,usos=2),sig)
        for texto in ("aprovado pelo dono",{"decisao":"aprovar"},None):
            with self.assertRaises(h.RecusaH):self.v.registrar_aprovacao(texto,bytes(64))

    def test_cadastro_adulterado_chave_autocadastrada_e_pin(self):
        with self.assertRaises(h.RecusaH):self.verificador(manifesto=replace(self.manifesto,epoca=2))
        with self.assertRaises(h.RecusaH):self.verificador(pin="0"*64)
        with self.assertRaises(h.RecusaH):self.verificador(epoca=2)
        m=replace(self.manifesto,aprovador_publico=self.raiz_pub.hex())
        with self.assertRaises(h.RecusaH):self.verificador(m,self.assinar_raiz(h.bytes_cadastro(m)))

    def test_revogacao_assinada_da_chave_e_contrato(self):
        m=replace(self.manifesto,epoca=2,revogadas=(d.sha(self.pub),))
        with self.assertRaises(h.RecusaH) as e:self.verificador(m,self.assinar_raiz(h.bytes_cadastro(m)))
        self.assertEqual(e.exception.codigo,"REVOGADA")
        c=self.contrato();sig=self.assinar(c);self.aprovar(c)
        self.a.revogar(c,sig)
        with self.assertRaises(d.RecusaD):self.a.consumir(c,sig)

    def test_expiracao_cadastro_e_decisao(self):
        m=replace(self.manifesto,emitido=1,expira=2)
        with self.assertRaises(h.RecusaH):self.verificador(m,self.assinar_raiz(h.bytes_cadastro(m)))
        c=self.contrato()
        with self.assertRaises(h.RecusaH):self.aprovar(c,emitido=1,expira=2)

    def test_aprovacao_nao_migra_de_contrato_sessao_ou_cota(self):
        c=self.contrato();self.aprovar(c)
        alterado=replace(c,usos=2)
        with self.assertRaises(h.RecusaH):self.a.consumir(alterado,self.assinar(alterado))
        c=self.contrato();self.aprovar(c,sessao="0"*64)
        with self.assertRaises(h.RecusaH):self.a.consumir(c,self.assinar(c))

    def test_projeto_producao_e_operacao_proibidos_mesmo_aprovados(self):
        for c in (self.contrato(projeto="sintetico-b"),self.contrato(ambiente="producao"),self.contrato(operacao="deploy")):
            self.aprovar(c)
            with self.assertRaises(d.RecusaD):self.a.consumir(c,self.assinar(c))

    def test_reabertura_em_novos_processos_nao_reinicia_uso(self):
        c=self.contrato();sig=self.assinar(c);a,asig=self.aprovar(c)
        self.assertEqual(self.processo(c,sig,a,asig),"ok")
        self.assertEqual(self.processo(c,sig,a,asig,"recuperar"),"recuperadas=1")
        self.assertEqual(self.processo(c,sig,a,asig),"D_LIMITE")
        self.reabrir();self.assertEqual(self.j.registros[-1]["evento"],"interrompida")

    def test_concorrencia_de_aprovacoes_em_processos(self):
        c=self.contrato();sig=self.assinar(c);a,asig=self.aprovar(c)
        inicio=dg.CTX.Event();saida=dg.CTX.Queue()
        processos=[dg.CTX.Process(target=processo_hi,args=(self.s,self.cadastro,self.p,self.sessao,self.raiz_pub,
            self.manifesto,self.msig,a,asig,c,sig,"consumir",inicio,saida)) for _ in range(3)]
        for p in processos:p.start()
        inicio.set();rs=[saida.get(timeout=15) for _ in processos]
        for p in processos:p.join(10);self.assertEqual(p.exitcode,0)
        saida.close();saida.join_thread();self.assertEqual(rs.count("ok"),1)

    def test_abertura_journal_concorre_com_replace(self):
        # Força o escritor entre open e fstat do leitor: antes, nlink caía a zero.
        c=self.contrato();sig=self.assinar(c);self.aprovar(c)
        escritor=d.JournalAutoridade(self.s);self.addCleanup(escritor.fechar)
        autoridade=d.AutoridadeLaboratorio(self.cadastro,self.p,self.sessao,self.v,escritor)
        iniciar=threading.Event();respostas=queue.Queue()
        def escrever():
            if not iniciar.wait(10):respostas.put('timeout');return
            try:autoridade.consumir(c,sig);respostas.put('ok')
            except d.RecusaD as erro:respostas.put(str(erro))
        processo=threading.Thread(target=escrever);processo.start()
        abrir=os.open;principal=threading.current_thread();ativou=False;resultado=[]
        def intercalar(nome,*args,**kwargs):
            nonlocal ativou
            fd=abrir(nome,*args,**kwargs)
            if nome=='eventos.json' and threading.current_thread() is principal and not ativou:
                ativou=True;iniciar.set();resultado.append(respostas.get(timeout=10))
            return fd
        try:
            with patch.object(os,'open',intercalar):
                leitor=d.JournalAutoridade(self.s)
            self.addCleanup(leitor.fechar)
            self.assertEqual(resultado,['D_OCUPADO'])
            # A leitura não consome autoridade; após liberar o lock, o consumo vale uma vez.
            autoridade.consumir(c,sig)
            with self.assertRaises(d.RecusaD):autoridade.consumir(c,sig)
        finally:
            iniciar.set();processo.join(10)
            self.assertFalse(processo.is_alive())

    def test_falha_de_gravacao_e_reabertura(self):
        c=self.contrato();sig=self.assinar(c);self.aprovar(c)
        def falhar(fd,dados):os.write(fd,dados[:3]);raise OSError("FICTICIO_PRIVADO")
        with patch.object(ac,"_escrever_tudo",falhar),self.assertRaises(d.RecusaD):self.a.consumir(c,sig)
        self.reabrir();self.assertEqual(self.j.registros,[])
        self.a.consumir(c,sig)

    def test_falha_apos_replace_preserva_cota_na_recuperacao(self):
        c=self.contrato();sig=self.assinar(c);self.aprovar(c);fsync=os.fsync
        def falhar(fd):
            if fd==self.j.fd:raise OSError("FICTICIO")
            fsync(fd)
        with patch.object(os,"fsync",falhar),self.assertRaises(d.RecusaD):self.a.consumir(c,sig)
        self.reabrir();self.assertEqual(self.j.recuperar(),1)
        with self.assertRaises(d.RecusaD):self.a.consumir(c,sig)

    def test_reversao_preserva_concorrencia_com_aprovacao(self):
        c=self.contrato();sig=self.assinar(c);self.aprovar(c);original=ac.SessaoSintetica.aplicar;alterados=[]
        def modificar(s,p):
            r=original(s,p);caminho=s.raiz_sintetica/next(iter(s._saidas.values()))[0]
            caminho.write_bytes(b"CONCORRENTE FICTICIO");alterados.append(caminho);return r
        with patch.object(ac.SessaoSintetica,"aplicar",modificar),self.assertRaises(d.RecusaD):f.executar(self.a,c,sig)
        self.assertEqual(alterados[0].read_bytes(),b"CONCORRENTE FICTICIO")
        self.assertEqual(self.j.registros[-1]["evento"],"interrompida")

    def test_pedido_revisavel_nao_aprova(self):
        c=self.contrato();r=h.resumo_pedido(c,self.manifesto,secrets.token_hex(32))
        self.assertFalse(r["aprovado"]);self.assertFalse(r["escrita_real"])
        with self.assertRaises(h.RecusaH):self.a.consumir(c,self.assinar(c))

    def test_ciclo_com_aprovacao_sintetica(self):
        c=self.contrato();self.aprovar(c);r=f.executar(self.a,c,self.assinar(c))
        self.assertTrue(r["reversao"]);self.assertTrue(r["fonte_intacta"]);self.assertTrue(r["diff"])
        self.assertEqual([e["evento"] for e in self.j.registros],["consumida","revertida"])
        print("HI_EVIDENCIA="+json.dumps({"modo":"simulacao","aprovacao_verificada":True,
            "fonte_intacta":r["fonte_intacta"],"reversao":r["reversao"],"diff_bytes":len(r["diff"].encode()),
            "emissor_pid_distinto":self.emissor.pid!=os.getpid(),"raiz_distinta":self.raiz_emissor.pid!=self.emissor.pid}))


if __name__=="__main__":unittest.main()
