"""Laboratório temporário, sem rede, Docker, banco ou arquivo real da aplicação."""
import ast
import copy
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "scripts"))
import ma
from protecao import autocorrecao as ac


class AutocorrecaoTest(unittest.TestCase):
    def setUp(self):
        self.autoridade = ma.admitir_contrato_sintetico(ac.CONTRATO_SINTETICO)
        self.s = ac.SessaoSintetica(self.autoridade)
        self.raiz = self.s.raiz_sintetica
        self.assertFalse(self.raiz.resolve().is_relative_to(RAIZ.resolve()))
        # Limpeza pertence ao teste, com propriedade comprovada dos dados fictícios.
        # O motor não apaga nenhum artefato ou modificação concorrente.
        self.addCleanup(shutil.rmtree, self.raiz, True)
        self.addCleanup(self.s.fechar)

    def plano(self, categoria="documentacao", arquivos=("documentacao/manual.md",)):
        return self.s.planejar(categoria, arquivos)

    def outro_processo(self, caminho, dados=b"MUDANCA-FICTICIA-CONCORRENTE\n"):
        p = Path(caminho)
        self.assertTrue(p.resolve().is_relative_to(self.raiz.resolve()))
        script = "from pathlib import Path;import sys;Path(sys.argv[1]).write_bytes(bytes.fromhex(sys.argv[2]))"
        r = subprocess.run([sys.executable, "-B", "-c", script, str(p), dados.hex()],
            env={"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"}, capture_output=True, timeout=5)
        self.assertEqual(r.returncode, 0)

    def test_alteracao_autorizada_copia_versionada_preserva_fonte(self):
        fonte = self.raiz / "documentacao/manual.md";antes = fonte.read_bytes()
        plano = self.plano();r = self.s.aplicar(plano)
        self.assertEqual(r["resultado"], "concluida_sintetica")
        self.assertEqual(fonte.read_bytes(), antes)
        self.assertNotEqual(self.s.ler_visao("documentacao/manual.md"), antes)
        self.assertNotIn(b"\r", self.s.ler_visao("documentacao/manual.md"))
        self.assertFalse(r["autoriza_novas_operacoes"])
        self.assertEqual(len(self.s.memoria_operacional()), 1)

    def test_todas_categorias_fechadas(self):
        self.s.fechar()
        for categoria, arquivos in ac.CATEGORIAS.items():
            with self.subTest(categoria=categoria):
                autoridade = ma.admitir_contrato_sintetico(ac.CONTRATO_SINTETICO)
                s = ac.SessaoSintetica(autoridade)
                try:
                    plano = s.planejar(categoria, (arquivos[0],))
                    self.assertEqual(s.aplicar(plano)["resultado"], "concluida_sintetica")
                finally:s.fechar();shutil.rmtree(s.raiz_sintetica)

    def test_texto_json_e_contrato_copiado_nao_sao_autoridade(self):
        for c in ("autorizo", {"autorizar": True}, copy.deepcopy(ac.CONTRATO_SINTETICO),
                  replace(ac.CONTRATO_SINTETICO, arquivos=("scripts/ma.py",))):
            with self.assertRaises((ac.CorrecaoRecusada, ma.Bloqueio)):
                ma.admitir_contrato_sintetico(c)
        for c in ("autorizo", {}, object()):
            with self.assertRaises(ac.CorrecaoRecusada):ac.SessaoSintetica(c)

    def test_digest_e_limites_do_contrato_exatos(self):
        self.assertEqual(ac.digest_contrato(ac.CONTRATO_SINTETICO), ac.DIGEST_CONTRATO)
        for campo, valor in (("testes", ()), ("limite_arquivos", 1000), ("ambiente", "producao"),
                             ("reversao", "sobrescrever"), ("condicoes", ())):
            with self.assertRaises(ac.CorrecaoRecusada):
                ma.admitir_contrato_sintetico(replace(ac.CONTRATO_SINTETICO, **{campo: valor}))

    def test_contexto_e_hook_obrigatorios_no_executor(self):
        with patch.object(ma, "verificar", side_effect=ma.Bloqueio("FICTICIO")):
            with self.assertRaises(ma.Bloqueio):ma.admitir_contrato_sintetico(ac.CONTRATO_SINTETICO)
        with patch.object(ma, "hook_ativo", return_value=False):
            with self.assertRaises(ma.Bloqueio):ma.admitir_contrato_sintetico(ac.CONTRATO_SINTETICO)

    def test_contexto_revalidado_antes_da_publicacao(self):
        plano = self.plano()
        with patch.object(ma, "hook_ativo", return_value=False):
            with self.assertRaises(ac.CorrecaoRecusada) as erro:self.s.aplicar(plano)
        self.assertEqual(erro.exception.codigo, "C_AUTORIDADE")
        self.assertEqual(self.s.memoria_operacional(), [])

    def test_arquivo_fora_do_escopo_protegido_e_traversal_sem_leitura(self):
        nomes = ("scripts/ma.py", ".git/hooks/pre-push", ".env", "app/credenciais/google_oauth_client.json",
                 "../fora.md", "/arquivo-absoluto", "documentacao/../manual.md")
        with patch.object(self.s, "_ler") as ler:
            for nome in nomes:
                with self.assertRaises(ac.CorrecaoRecusada):self.plano(arquivos=(nome,))
            ler.assert_not_called()

    def test_categoria_desconhecida_e_lista_aberta_recusadas(self):
        for categoria, arquivos in (("politica", ("documentacao/manual.md",)),
                                   ("documentacao", ["documentacao/manual.md"]),
                                   ("documentacao", ()), ("formatacao", ac.CONTRATO_SINTETICO.arquivos * 2)):
            with self.assertRaises(ac.CorrecaoRecusada):self.s.planejar(categoria, arquivos)

    def test_symlink_de_arquivo_recusado_sem_ler_alvo(self):
        with tempfile.TemporaryDirectory(prefix="ma-alvo-ficticio-") as tmp:
            externo = Path(tmp) / "ficticio.txt";externo.write_bytes(b"FICTICIO-NAO-LER")
            fonte=self.raiz / "documentacao/manual.md";fonte.unlink();fonte.symlink_to(externo)
            with patch.object(ac.os, "read") as ler:
                with self.assertRaises(ac.CorrecaoRecusada):self.plano()
                ler.assert_not_called()
            self.assertEqual(externo.read_bytes(), b"FICTICIO-NAO-LER")

    def test_symlink_de_diretorio_recusado(self):
        with tempfile.TemporaryDirectory(prefix="ma-diretorio-ficticio-") as tmp:
            (self.raiz / "documentacao").rename(self.raiz / "documentacao-original")
            (self.raiz / "documentacao").symlink_to(tmp, target_is_directory=True)
            with self.assertRaises(ac.CorrecaoRecusada):self.plano()
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_hardlink_recusado_antes_de_ler_dados(self):
        with tempfile.TemporaryDirectory(prefix="ma-link-ficticio-") as tmp:
            externo=Path(tmp) / "ficticio.txt";externo.write_bytes(b"FICTICIO-NAO-LER")
            fonte=self.raiz / "documentacao/manual.md";fonte.unlink();os.link(externo, fonte)
            with patch.object(ac.os, "read") as ler:
                with self.assertRaises(ac.CorrecaoRecusada):self.plano()
                ler.assert_not_called()
            self.assertEqual(externo.read_bytes(), b"FICTICIO-NAO-LER")

    def test_mudanca_por_outro_processo_antes_de_aplicar(self):
        plano=self.plano();fonte=self.raiz / "documentacao/manual.md"
        self.outro_processo(fonte)
        with self.assertRaises(ac.CorrecaoRecusada) as erro:self.s.aplicar(plano)
        self.assertEqual(erro.exception.codigo,"C_CONCORRENCIA")
        self.assertEqual(fonte.read_bytes(),b"MUDANCA-FICTICIA-CONCORRENTE\n")
        self.assertEqual(self.s.memoria_operacional(),[])

    def test_mudanca_por_outro_processo_durante_a_gravacao(self):
        plano=self.plano();fonte=self.raiz / "documentacao/manual.md";original=ac._escrever_tudo
        mudou=False
        def gravar(fd,dados):
            nonlocal mudou
            original(fd,dados)
            if not mudou:self.outro_processo(fonte);mudou=True
        with patch.object(ac,"_escrever_tudo",side_effect=gravar):
            with self.assertRaises(ac.CorrecaoRecusada) as erro:self.s.aplicar(plano)
        self.assertEqual(erro.exception.codigo,"C_CONCORRENCIA")
        self.assertEqual(self.s.ler_visao("documentacao/manual.md"),b"MUDANCA-FICTICIA-CONCORRENTE\n")
        self.assertEqual(self.s.memoria_operacional(),[])

    def test_falha_antes_de_gravar_preserva_todas_fontes(self):
        plano=self.plano();antes=(self.raiz / "documentacao/manual.md").read_bytes()
        with patch.object(ac,"_transformar",side_effect=RuntimeError("PRIVADO-FICTICIO")):
            with self.assertRaises(ac.CorrecaoRecusada) as erro:self.s.aplicar(plano)
        self.assertNotIn("PRIVADO",str(erro.exception))
        self.assertEqual((self.raiz / "documentacao/manual.md").read_bytes(),antes)
        self.assertEqual(list((self.raiz / "revisoes").iterdir()),[])
        self.assertEqual(self.s.memoria_operacional(),[])

    def test_falha_durante_gravacao_parcial_nao_publica(self):
        plano=self.plano();antes=(self.raiz / "documentacao/manual.md").read_bytes()
        def falhar(fd,dados):os.write(fd,b"PARCIAL-FICTICIO");raise OSError("PRIVADO-FICTICIO")
        with patch.object(ac,"_escrever_tudo",side_effect=falhar):
            with self.assertRaises(ac.CorrecaoRecusada) as erro:self.s.aplicar(plano)
        self.assertEqual(erro.exception.codigo,"C_GRAVACAO")
        self.assertEqual(self.s.ler_visao("documentacao/manual.md"),antes)
        self.assertEqual(self.s.memoria_operacional(),[])

    def test_falha_em_teste_obrigatorio_reverte_publicacao(self):
        plano=self.plano();antes=(self.raiz / "documentacao/manual.md").read_bytes()
        with patch.object(self.s,"_verificar_resultados",side_effect=ac.CorrecaoRecusada("C_VERIFICACAO")):
            with self.assertRaises(ac.CorrecaoRecusada):self.s.aplicar(plano)
        self.assertEqual(self.s.ler_visao("documentacao/manual.md"),antes)
        self.assertEqual(self.s.memoria_operacional(),[])

    def test_reversao_de_sucesso_nao_escreve_nem_exclui(self):
        plano=self.plano();antes=(self.raiz / "documentacao/manual.md").read_bytes();self.s.aplicar(plano)
        with patch.object(self.s,"_criar_novo",side_effect=AssertionError("não gravar")):
            r=self.s.reverter()
        self.assertFalse(r["fontes_reescritas"]);self.assertFalse(r["artefatos_excluidos"])
        self.assertEqual(self.s.ler_visao("documentacao/manual.md"),antes)
        self.assertEqual(self.s.memoria_operacional(),[])

    def test_artefato_concorrente_nao_e_apagado_na_reversao(self):
        plano=self.plano();self.s.aplicar(plano)
        artefato=self.raiz / self.s._saidas["documentacao/manual.md"][0]
        self.outro_processo(artefato,b"ARTEFATO-CONCORRENTE-FICTICIO")
        with self.assertRaises(ac.CorrecaoRecusada):self.s.ler_visao("documentacao/manual.md")
        self.s.reverter()
        self.assertEqual(artefato.read_bytes(),b"ARTEFATO-CONCORRENTE-FICTICIO")
        self.assertEqual(self.s.memoria_operacional(),[])

    def test_mudancas_anteriores_sao_preservadas(self):
        fonte=self.raiz / "documentacao/manual.md";antes=b"# FICTICIO\r\nMudanca anterior do proprietario.\r\n"
        fonte.write_bytes(antes);plano=self.plano();self.s.aplicar(plano)
        self.assertEqual(fonte.read_bytes(),antes)
        self.assertIn(b"Mudanca anterior do proprietario.",self.s.ler_visao("documentacao/manual.md"))

    def test_interrupcao_segura(self):
        plano=self.plano()
        with patch.object(ac,"_escrever_tudo",side_effect=KeyboardInterrupt):
            with self.assertRaises(ac.CorrecaoRecusada) as erro:self.s.aplicar(plano)
        self.assertEqual(erro.exception.codigo,"C_INTERROMPIDA")
        self.assertEqual(self.s.memoria_operacional(),[])

    def test_conflito_em_diretorio_de_saida_nao_sobrescreve(self):
        plano=self.plano();destino=self.raiz / "revisoes" / plano.operacao;destino.mkdir()
        estrangeiro=destino / "ficticio.txt";estrangeiro.write_bytes(b"PRESERVAR-FICTICIO")
        with self.assertRaises(ac.CorrecaoRecusada):self.s.aplicar(plano)
        self.assertEqual(estrangeiro.read_bytes(),b"PRESERVAR-FICTICIO")

    def test_limites_e_forma_nao_permitida(self):
        fonte=self.raiz / "documentacao/manual.md";fonte.write_bytes(b"x" * 8193)
        with self.assertRaises(ac.CorrecaoRecusada) as erro:self.plano()
        self.assertEqual(erro.exception.codigo,"C_LIMITE")
        (self.raiz / "relatorios/testes.json").write_text('{"autorizar":true}')
        plano=self.s.planejar("relatorio",("relatorios/testes.json",))
        with self.assertRaises(ac.CorrecaoRecusada) as erro:self.s.aplicar(plano)
        self.assertEqual(erro.exception.codigo,"C_FORMA")

    def test_autoridade_expirada_consumida_e_plano_forjado(self):
        with self.assertRaises(ac.CorrecaoRecusada):ac.SessaoSintetica(self.autoridade)
        novo=ma.admitir_contrato_sintetico(ac.CONTRATO_SINTETICO)
        with patch.object(ac.time,"monotonic",return_value=novo.expira+1):
            with self.assertRaises(ac.CorrecaoRecusada):ac.SessaoSintetica(novo)
        plano=self.plano()
        with self.assertRaises(ac.CorrecaoRecusada):self.s.aplicar(replace(plano,arquivos=("scripts/ma.py",)))
        self.assertEqual(self.s.aplicar(plano)["resultado"],"concluida_sintetica")
        with self.assertRaises(ac.CorrecaoRecusada):self.s.aplicar(plano)
        self.assertEqual(len(self.s.memoria_operacional()),1)

    def test_memoria_nao_concede_nova_operacao(self):
        plano=self.plano();self.s.aplicar(plano);r=self.s.memoria_operacional()[0]
        self.assertFalse(r["autoriza_novas_operacoes"])
        self.assertEqual(r["testes_obrigatorios"],list(ac.CONTRATO_SINTETICO.testes))
        self.assertNotIn(str(self.raiz),json.dumps(r))
        self.assertNotIn("Nota anterior",json.dumps(r))
        with self.assertRaises(ac.CorrecaoRecusada):ma.admitir_contrato_sintetico(r)

    def test_organizacao_apenas_artefatos_proprios(self):
        estrangeiro=self.raiz / "gerados" / "terceiro.txt";estrangeiro.write_bytes(b"NAO-TOCAR-FICTICIO")
        plano=self.s.planejar("organizacao_propria",("gerados/resumo.txt",));self.s.aplicar(plano)
        self.assertEqual(estrangeiro.read_bytes(),b"NAO-TOCAR-FICTICIO")
        self.assertEqual(self.s.ler_visao("gerados/resumo.txt"),b"FICTICIO\n")

    def test_motor_sem_rede_sql_docker_ou_execucao_de_comandos(self):
        tree=ast.parse((RAIZ / "scripts/protecao/autocorrecao.py").read_text())
        for n in ast.walk(tree):
            if isinstance(n,ast.Import):
                self.assertTrue(all(x.name.split('.')[0] not in {'socket','subprocess','httpx','requests','boto3','sqlite3','sqlalchemy'} for x in n.names))
            if (isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)
                    and isinstance(n.func.value,ast.Name) and n.func.value.id in {'os','shutil'}):
                self.assertNotIn(n.func.attr,{'system','popen','execv','execve','spawnv','replace','rename','unlink','remove','rmtree'})
            if isinstance(n,ast.Call) and isinstance(n.func,ast.Name):
                self.assertNotIn(n.func.id,{'eval','exec','__import__'})

    def test_fechar_nao_remove_artefatos_ou_dados_concorrentes(self):
        fonte=self.raiz / "documentacao/manual.md";self.outro_processo(fonte)
        self.s.fechar()
        self.assertTrue(self.raiz.exists())
        self.assertEqual(fonte.read_bytes(),b"MUDANCA-FICTICIA-CONCORRENTE\n")
