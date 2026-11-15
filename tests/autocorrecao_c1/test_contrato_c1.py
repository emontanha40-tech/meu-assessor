"""Sem fonte real: raiz fictícia, hash de fixture e contexto simulado explicitamente."""
from contextlib import ExitStack, redirect_stdout, redirect_stderr
from dataclasses import replace
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import ma
from protecao import autocorrecao as ac


class ContratoC1(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.base = Path(tempfile.mkdtemp(prefix="ma-teste-c1-", dir="/private/tmp"))
        self.addCleanup(shutil.rmtree, self.base)
        self.fonte = self.base / "docs/guardiao-matrix-2/ETAPA-C.md"
        self.fonte.parent.mkdir(parents=True)
        self.dados = b"# Manual FICTICIO\r\n\r\n## Regras\r\nNao alterar permissoes.\r\n\r\n"
        self.fonte.write_bytes(self.dados)
        self.original_contrato = ac.CONTRATO_C1
        self.original_digest = ac.DIGEST_CONTRATO_C1
        self.contrato = replace(ac.CONTRATO_C1, fonte_sha256=hashlib.sha256(self.dados).hexdigest())
        self.stack.enter_context(patch.object(ac, "CONTRATO_C1", self.contrato))
        self.stack.enter_context(patch.object(ac, "DIGEST_CONTRATO_C1", ac.digest_contrato_c1(self.contrato)))
        self.stack.enter_context(patch.object(ma, "RAIZ", self.base))
        self.verificar = self.stack.enter_context(patch.object(ma, "verificar", return_value=({}, "dev/python-3.14.10")))
        self.hook = self.stack.enter_context(patch.object(ma, "hook_ativo", return_value=True))
        self.raizes = []
        criar = ac.tempfile.mkdtemp
        def criar_proprio(*args, **kwargs):
            raiz = criar(*args, **kwargs)
            self.raizes.append(Path(raiz))
            return raiz
        self.stack.enter_context(patch.object(ac.tempfile, "mkdtemp", side_effect=criar_proprio))
        self.addCleanup(self.limpar_proprios)

    def limpar_proprios(self):
        for raiz in self.raizes:
            if raiz.exists():shutil.rmtree(raiz)

    def sessao(self):
        s = ac.SessaoC1(ac._emitir_c1_para_executor())
        self.addCleanup(s.fechar)
        return s

    def recusado(self, codigo, func, *args):
        with self.assertRaises(ac.PilotoC1Recusado) as erro:func(*args)
        self.assertEqual(erro.exception.codigo, codigo)
        self.assertNotIn(str(self.base), str(erro.exception))

    def test_admissao_oficial_contrato_exato(self):
        with patch.object(ac, "CONTRATO_C1", self.original_contrato), patch.object(ac, "DIGEST_CONTRATO_C1", self.original_digest):
            autoridade = ma.admitir_contrato_c1(self.original_contrato)
            self.assertIs(autoridade.contrato, self.original_contrato)
            self.assertEqual(ac.digest_contrato_c1(self.original_contrato), self.original_digest)

    def test_contrato_copiado_ou_adulterado_recusado(self):
        for contrato in (replace(self.contrato), replace(self.contrato, fonte="/externo/arquivo.md"),
                         replace(self.contrato, fonte="docs/outro.md"), replace(self.contrato, limite_bytes=99999)):
            self.recusado("C1_CONTRATO", ac.conferir_contrato_c1, contrato)
        with patch.object(ac, "DIGEST_CONTRATO_C1", "0" * 64):
            self.recusado("C1_CONTRATO", ac.conferir_contrato_c1, self.contrato)

    def test_admissao_hook_contexto_e_pin_independente(self):
        self.hook.return_value = False
        with self.assertRaises(ma.Bloqueio):ma.admitir_contrato_c1(self.contrato)
        self.hook.return_value = True
        with self.assertRaises(ma.Bloqueio):ma.admitir_contrato_c1(self.contrato)
        self.verificar.side_effect = RuntimeError("FICTICIO_PRIVADO")
        self.recusado("C1_CONTEXTO", ac._contexto_c1)

    def test_hash_incorreto_e_limite(self):
        self.fonte.write_bytes(b"FICTICIO diferente")
        self.recusado("C1_HASH", ac._ler_fonte_c1)
        self.fonte.write_bytes(b"x" * 8193)
        self.recusado("C1_HASH", ac._ler_fonte_c1)

    def test_symlink_fonte_recusado(self):
        alvo = self.base / "ficticio.md"
        self.fonte.rename(alvo)
        self.fonte.symlink_to(alvo)
        self.recusado("C1_FONTE", ac._ler_fonte_c1)

    def test_symlink_diretorio_recusado(self):
        diretorio = self.fonte.parent
        movido = self.base / "movido"
        diretorio.rename(movido)
        diretorio.symlink_to(movido, target_is_directory=True)
        self.recusado("C1_FONTE", ac._ler_fonte_c1)

    def test_hardlink_recusado(self):
        os.link(self.fonte, self.base / "hardlink")
        self.recusado("C1_FONTE", ac._ler_fonte_c1)

    def test_diretorio_como_fonte_recusado(self):
        self.fonte.unlink();self.fonte.mkdir()
        self.recusado("C1_FONTE", ac._ler_fonte_c1)

    def test_autoridade_tipo_expiracao_e_uso_unico(self):
        self.recusado("C1_CONTRATO", ac.SessaoC1, object())
        autoridade = ac._emitir_c1_para_executor();autoridade.expira = 0
        self.recusado("C1_CONTRATO", ac.SessaoC1, autoridade)
        autoridade = ac._emitir_c1_para_executor()
        s = ac.SessaoC1(autoridade);self.addCleanup(s.fechar)
        self.recusado("C1_CONTRATO", ac.SessaoC1, autoridade)

    def test_transformacao_estritamente_mecanica(self):
        s = self.sessao();plano = s.planejar();s.aplicar(plano)
        esperado = self.dados.replace(b"\r\n", b"\n").rstrip(b"\n") + b"\n"
        self.assertEqual(s.ler_visao(self.contrato.destino_logico), esperado)
        self.assertEqual(self.fonte.read_bytes(), self.dados)
        self.assertTrue(ac._equivalencia_c1(self.dados, esperado))
        for invalido in (esperado.replace(b"Nao", b"Pode"), esperado.replace(b"##", b"#"),
                          esperado.replace(b"\n\n##", b"\n##"), esperado + b"\n"):
            self.recusado("C1_SEMANTICA", ac._equivalencia_c1, self.dados, invalido)

    def test_original_normalizado_noop(self):
        dados = b"# FICTICIO\n"
        self.assertTrue(ac._equivalencia_c1(dados, dados))

    def test_fonte_alterada_antes_aplicacao(self):
        s = self.sessao();p = s.planejar()
        self.fonte.write_bytes(b"CONCORRENTE FICTICIO")
        self.recusado("C1_CONCORRENCIA", s.aplicar, p)
        self.assertEqual(self.fonte.read_bytes(), b"CONCORRENTE FICTICIO")
        self.assertEqual(s.memoria_operacional(), [])

    def test_identidade_fonte_trocada_mesmo_hash(self):
        s = self.sessao();p = s.planejar()
        substituta = self.base / "substituta.md";substituta.write_bytes(self.dados)
        os.replace(substituta, self.fonte)
        self.recusado("C1_CONCORRENCIA", s.aplicar, p)

    def test_copia_concorrente_preservada(self):
        s = self.sessao();p = s.planejar()
        copia = s.raiz_sintetica / self.contrato.destino_logico
        copia.write_bytes(b"COPIA CONCORRENTE")
        self.recusado("C1_CONCORRENCIA", s.aplicar, p)
        self.assertEqual(copia.read_bytes(), b"COPIA CONCORRENTE")

    def test_saida_concorrente_reverte_sem_apagar(self):
        s = self.sessao();p = s.planejar();s.aplicar(p)
        saida = s.raiz_sintetica / s._saidas[self.contrato.destino_logico][0]
        saida.write_bytes(b"SAIDA CONCORRENTE")
        with self.assertRaises(ac.CorrecaoRecusada):s.ler_visao(self.contrato.destino_logico)
        self.assertEqual(saida.read_bytes(), b"SAIDA CONCORRENTE")
        self.assertEqual(s.memoria_operacional(), [])

    def test_plano_ou_destino_livre_recusado(self):
        s = self.sessao();p = s.planejar()
        self.recusado("C1_CONTRATO", s.aplicar, replace(p))
        self.recusado("C1_CONTRATO", s.ler_visao, "../externo")
        with self.assertRaises(TypeError):s.planejar("outro.md")

    def test_falha_antes_gravacao(self):
        with patch.object(ac, "_escrever_tudo", side_effect=OSError("FICTICIO_PRIVADO")):
            self.recusado("C1_GRAVACAO", ac.SessaoC1, ac._emitir_c1_para_executor())
        self.assertEqual(self.fonte.read_bytes(), self.dados)

    def test_falha_durante_gravacao_reverte(self):
        s = self.sessao();p = s.planejar()
        def parcial(fd, dados):
            os.write(fd, dados[:3]);raise ac.CorrecaoRecusada("C_GRAVACAO")
        with patch.object(ac, "_escrever_tudo", side_effect=parcial):
            self.recusado("C1_GRAVACAO", s.aplicar, p)
        self.assertEqual(s._saidas, {})
        self.assertEqual(self.fonte.read_bytes(), self.dados)

    def test_interrupcao_inesperada_fecha_e_reverte(self):
        with patch.object(ac.SessaoC1, "_verificar_resultados", side_effect=KeyboardInterrupt("PRIVADO")):
            self.recusado("C1_EXECUCAO", ac.executar_piloto_c1, ac._emitir_c1_para_executor())
        self.assertEqual(self.fonte.read_bytes(), self.dados)

    def test_falha_limpeza_bloqueante(self):
        fechar = ac.SessaoC1.fechar
        def fechar_com_erro(s):
            fechar(s);raise OSError("PRIVADO")
        with patch.object(ac.SessaoC1, "fechar", fechar_com_erro):
            self.recusado("C1_LIMPEZA", ac.executar_piloto_c1, ac._emitir_c1_para_executor())

    def test_piloto_completo_diff_reversao_identidade(self):
        antes = ac._ler_fonte_c1()[1]
        with patch("subprocess.run", side_effect=AssertionError("sem comandos externos")):
            r = ac.executar_piloto_c1(ac._emitir_c1_para_executor())
        self.assertEqual(r["status"], "aprovado")
        self.assertEqual(ac._ler_fonte_c1()[1], antes)
        self.assertEqual(r["identidade_antes"], r["identidade_depois"])
        self.assertTrue(r["descritores_fechados"])
        self.assertFalse(r["escrita_no_original"])
        self.assertEqual(r["reversao"]["resultado"], "revertida")
        raiz = Path(r["area_temporaria"])
        self.assertNotEqual(raiz, self.base)
        self.assertEqual((raiz / r["copia"]).read_bytes(), self.dados)
        self.assertEqual((raiz / r["resultado"]).read_bytes(), self.dados.replace(b"\r\n", b"\n").rstrip(b"\n") + b"\n")
        self.assertTrue((raiz / "diferencas.patch").exists())
        self.assertNotIn(str(self.base), json.dumps(r))

    def test_cli_admissao_e_argumentos_fechados(self):
        for argumentos in (["--ambiente", "testes", "piloto-c1"],
                           ["--ambiente", "desenvolvimento", "piloto-c1", "PRIVADO"],
                           ["--ambiente", "desenvolvimento", "piloto-c1", "--fonte", "PRIVADO"]):
            out = io.StringIO()
            with redirect_stderr(out), patch.object(ac, "executar_piloto_c1") as piloto:
                self.assertEqual(ma.main(argumentos), 2)
                piloto.assert_not_called()
            self.assertNotIn("PRIVADO", out.getvalue())
        with patch.object(ma, "admitir_contrato_c1", return_value="opaca") as admitir, patch.object(ac, "executar_piloto_c1", return_value={"status": "simulado"}) as piloto, redirect_stdout(io.StringIO()):
            self.assertEqual(ma.main(["--ambiente", "desenvolvimento", "piloto-c1"]), 0)
            admitir.assert_called_once_with(self.contrato)
            piloto.assert_called_once_with("opaca")

    def test_contrato_sintetico_intacto_e_autoridade_separada(self):
        self.assertEqual(ac.digest_contrato(ac.CONTRATO_SINTETICO), "0772d174977c76231e6d4b26d6e6c1b2b37d0069ee11f837570cac33f524d185")
        self.recusado("C1_CONTRATO", ac.SessaoC1, ac._emitir_para_executor())
        with self.assertRaises(ac.CorrecaoRecusada):ac.SessaoSintetica(ac._emitir_c1_para_executor())


if __name__ == "__main__":unittest.main()
