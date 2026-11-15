from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import stat
import unittest
from unittest.mock import patch

import ma
from protecao import autocorrecao as ac
from protecao import autocorrecao_c2 as c2


class JournalC2(unittest.TestCase):
    def setUp(self):
        self.contexto = patch.object(ac, "_verificar_contexto")
        self.contexto.start();self.addCleanup(self.contexto.stop)
        self.admissao = patch.object(ma, "admitir_contrato_sintetico", side_effect=lambda c: ac._emitir_para_executor())
        self.admitir = self.admissao.start();self.addCleanup(self.admissao.stop)
        self.lab = c2.LaboratorioC2(ac._emitir_para_executor())
        self.raiz = self.lab.sessao.raiz_sintetica
        self.addCleanup(lambda: [shutil.rmtree(s.raiz_sintetica) for s in self.lab._sessoes])
        self.addCleanup(self.lab.fechar)
        self.j = self.lab.journal

    def reserva(self):
        self.j.registrar("1"*64, "2"*64, "reservada", c2.CONTRATO.referencia, c2.CONTRATO.referencia, "reserva_duravel")

    def reabrir(self):
        ancora = self.j.sessao
        self.j.fechar()
        self.lab.journal = self.j = c2.Journal(ancora)

    def test_journal_permissoes_e_cadeia(self):
        self.reserva()
        self.assertEqual(stat.S_IMODE((self.raiz / "journal-c2").stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE((self.raiz / "journal-c2/eventos.json").stat().st_mode), 0o600)
        registros = self.j.registros
        self.reabrir();self.assertEqual(self.j.registros, registros)

    def test_recuperacao_interrupcao_nao_reaplica(self):
        self.reserva();self.reabrir()
        self.assertEqual(self.j.recuperar(), 1)
        self.assertEqual(self.j.registros[-1]["estado"], "interrompida")
        self.assertEqual(self.j.recuperar(), 0)
        self.assertEqual(self.lab.sessao._saidas, {})

    def test_corrupcao_e_truncamento_recusados(self):
        self.reserva()
        p = self.raiz / "journal-c2/eventos.json";dados = p.read_bytes()
        for errado in (dados[:10], dados.replace(b"reservada", b"revertida")):
            p.write_bytes(errado)
            with self.assertRaises(c2.RecusaC2):c2.Journal(self.lab.sessao)

    def test_gravacao_parcial_preserva_journal(self):
        self.reserva();antes = (self.raiz / "journal-c2/eventos.json").read_bytes()
        def parcial(fd, dados):os.write(fd, dados[:8]);raise OSError("FICTICIO_PRIVADO")
        with patch.object(ac, "_escrever_tudo", parcial), self.assertRaises(c2.RecusaC2) as e:
            self.j.registrar("1"*64, "2"*64, "planejada", c2.CONTRATO.referencia, c2.CONTRATO.referencia, "plano_fechado")
        self.assertNotIn("PRIVADO", str(e.exception))
        self.assertEqual((self.raiz / "journal-c2/eventos.json").read_bytes(), antes)
        self.reabrir();self.assertEqual(self.j.recuperar(), 1)

    def test_falha_antes_replace(self):
        self.reserva();antes = (self.raiz / "journal-c2/eventos.json").read_bytes()
        with patch.object(c2.os, "replace", side_effect=OSError("privado")), self.assertRaises(c2.RecusaC2):
            self.j.registrar("1"*64, "2"*64, "planejada", c2.CONTRATO.referencia, c2.CONTRATO.referencia, "plano_fechado")
        self.assertEqual((self.raiz / "journal-c2/eventos.json").read_bytes(), antes)

    def test_falha_fsync_diretorio_recuperavel(self):
        fsync = c2.os.fsync
        def falhar(fd):
            if fd == self.j.fd:raise OSError("privado")
            return fsync(fd)
        with patch.object(c2.os, "fsync", falhar), self.assertRaises(c2.RecusaC2):self.reserva()
        self.reabrir();self.assertEqual(self.j.recuperar(), 1)

    def test_concorrencia_dois_escritores(self):
        outro = c2.Journal(self.lab.sessao);self.addCleanup(outro.fechar)
        self.reserva()
        with self.assertRaises(c2.RecusaC2) as e:
            outro.registrar("3"*64, "2"*64, "reservada", c2.CONTRATO.referencia, c2.CONTRATO.referencia, "reserva_duravel")
        self.assertEqual(e.exception.codigo, "CONFLITO")
        self.assertEqual(len(self.j.registros), 1)

    def test_sessao_divergente_nao_reutiliza_contrato(self):
        self.reserva()
        with self.assertRaises(c2.RecusaC2):
            self.j.registrar("3"*64, "4"*64, "reservada", c2.CONTRATO.referencia, c2.CONTRATO.referencia, "reserva_duravel")
        self.reabrir();self.assertEqual(len(self.j.registros), 1)

    def test_modificacao_externa_mesmos_bytes_detectada(self):
        self.reserva();p = self.raiz / "journal-c2/eventos.json"
        p.write_bytes(p.read_bytes())
        with self.assertRaises(c2.RecusaC2):
            self.j.registrar("1"*64, "2"*64, "planejada", c2.CONTRATO.referencia, c2.CONTRATO.referencia, "plano_fechado")

    def test_symlink_hardlink_journal_recusados(self):
        self.reserva();p = self.raiz / "journal-c2/eventos.json"
        os.link(p, self.raiz / "ficticio-link")
        with self.assertRaises(c2.RecusaC2):c2.Journal(self.lab.sessao)
        (self.raiz / "ficticio-link").unlink()
        destino = self.raiz / "ficticio.json";p.rename(destino);p.symlink_to(destino)
        with self.assertRaises(c2.RecusaC2):c2.Journal(self.lab.sessao)

    def test_lock_trocado_recusado(self):
        p = self.raiz / "journal-c2/lock";p.rename(p.with_name("antigo"));p.write_bytes(b"");p.chmod(0o600)
        with self.assertRaises(c2.RecusaC2):self.reserva()

    def test_metadados_privados_e_estados_invalidos_recusados(self):
        for campo in ("/privado/pessoa", "credencial=FICTICIO"):
            with self.assertRaises(c2.RecusaC2):
                self.j.registrar(campo, "2"*64, "reservada", "0"*64, "0"*64, "reserva_duravel")
            self.reabrir()
        with self.assertRaises(c2.RecusaC2):
            self.j.registrar("1"*64, "2"*64, "revertida", "0"*64, "0"*64, "visao_original")

    def test_reutilizacao_valida_limite_duravel(self):
        a = self.lab.executar();b = self.lab.executar()
        self.admitir.assert_called_once_with(ac.CONTRATO_SINTETICO)
        self.assertEqual(len(self.lab._sessoes), 2)
        self.assertNotEqual(self.lab._sessoes[0].raiz_sintetica, self.lab._sessoes[1].raiz_sintetica)
        self.assertNotEqual(a["operacao"], b["operacao"])
        self.assertEqual(len(self.j.registros), 10)
        self.reabrir()
        with self.assertRaises(c2.RecusaC2) as e:self.lab.executar()
        self.assertEqual(e.exception.codigo, "LIMITE")

    def test_threads_serializadas_sem_perda_de_eventos(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            resultados = list(pool.map(lambda _:self.lab.executar(), range(2)))
        self.assertEqual(len(self.j.registros), 10)
        self.assertNotEqual(resultados[0]["operacao"], resultados[1]["operacao"])

    def test_contrato_expirado_adulterado_ampliado(self):
        for contrato in (replace(c2.CONTRATO), replace(c2.CONTRATO, modo="real"),
                         replace(c2.CONTRATO, diretorios=("/",)), replace(c2.CONTRATO, usos_por_sessao=999)):
            with self.assertRaises(c2.RecusaC2):self.lab.executar(contrato)
        self.lab.expira = 0
        with self.assertRaises(c2.RecusaC2) as e:self.lab.executar()
        self.assertEqual(e.exception.codigo, "EXPIRADO")

    def test_hash_fonte_concorrente_preservado(self):
        p = self.raiz / c2.ARQUIVO;p.write_bytes(b"CONCORRENTE FICTICIO")
        with self.assertRaises(c2.RecusaC2):self.lab.executar()
        self.assertEqual(p.read_bytes(), b"CONCORRENTE FICTICIO")
        self.assertEqual(self.j.registros[-1]["estado"], "conflito")

    def test_reversao_preserva_saida_concorrente(self):
        original = self.lab.sessao.aplicar
        alterado = []
        def mudar(plano):
            registro = original(plano)
            p = self.raiz / next(iter(self.lab.sessao._saidas.values()))[0]
            p.write_bytes(b"CONCORRENTE FICTICIO");alterado.append(p)
            return registro
        with patch.object(self.lab.sessao, "aplicar", mudar), self.assertRaises(c2.RecusaC2):self.lab.executar()
        self.assertEqual(alterado[0].read_bytes(), b"CONCORRENTE FICTICIO")
        self.assertEqual(self.lab.sessao._saidas, {})
        self.assertEqual(self.j.registros[-1]["estado"], "conflito")

    def test_falha_journal_bloqueia_sem_nova_publicacao(self):
        with patch.object(c2.os, "replace", side_effect=OSError("privado")), self.assertRaises(c2.RecusaC2):
            self.lab.executar()
        self.assertEqual(self.lab.sessao._saidas, {})
        with self.assertRaises(c2.RecusaC2):self.lab.executar()

    def test_recuperacao_depois_publicacao_desfaz_visao(self):
        self.reserva()
        p = self.lab.sessao.planejar("documentacao", (c2.ARQUIVO,))
        self.lab.sessao.aplicar(p)
        self.assertTrue(self.lab.sessao._saidas)
        self.reabrir();self.assertEqual(self.j.recuperar(), 1)
        self.assertEqual(self.lab.sessao._saidas, {})
        self.assertEqual(self.lab.sessao.ler_visao(c2.ARQUIVO), ac.FIXTURES[c2.ARQUIVO])

    def test_sem_comandos_externos_nem_acesso_outros_arquivos(self):
        abrir = os.open
        def limitado(path, flags, *args, **kwargs):
            self.assertFalse(os.path.isabs(path))
            self.assertIn("dir_fd", kwargs)
            return abrir(path, flags, *args, **kwargs)
        with patch("subprocess.run", side_effect=AssertionError("sem servicos")), patch.object(c2.os, "open", limitado):
            r = self.lab.executar()
        self.assertFalse(r["escrita_real"])
        self.assertNotIn("conteudo", json.dumps(self.j.registros))

    def test_proposta_nao_autoriza_e_contratos_anteriores_intactos(self):
        p = c2.proposta_aprovacao()
        self.assertFalse(p["escrita_real_habilitada"])
        self.assertEqual(p["aprovacao"], "pendente")
        p["contrato"]["modo"] = "real"
        self.assertEqual(c2.CONTRATO.modo, "simulacao")
        self.assertEqual(ac.digest_contrato(ac.CONTRATO_SINTETICO), ac.DIGEST_CONTRATO)
        self.assertEqual(ac.digest_contrato_c1(ac.CONTRATO_C1), ac.DIGEST_CONTRATO_C1)


class DemonstracaoC2(unittest.TestCase):
    def test_demonstracao_protegida_com_journal_retido(self):
        lab = c2.LaboratorioC2(ma.admitir_contrato_sintetico(ac.CONTRATO_SINTETICO))
        try:
            r = lab.executar()
            self.assertTrue(r["diff"])
            self.assertTrue(r["reversao"])
            r["area_temporaria"] = str(lab.sessao.raiz_sintetica)
            lab.sessao._criar_novo("relatorios/demonstracao-c2.json", (json.dumps(r, indent=2)+"\n").encode())
            print("C2_DEMONSTRACAO=" + json.dumps(r, sort_keys=True))
        finally:lab.fechar()


if __name__ == "__main__":unittest.main()
