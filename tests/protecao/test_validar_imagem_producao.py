"""Roteiro validar-imagem-producao.py com Docker simulado: nenhum daemon, imagem ou container real."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

RAIZ = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("validar_imagem", RAIZ / "scripts/validar-imagem-producao.py")
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)

ID = "ma-v3-val-teste12345"
FONTES = ["/h/a/app", "/h/b/app"]


def docker(run=None, fontes=FONTES):
    d = v.Docker("/docker", {}, fontes, run=run or (lambda *a, **k: subprocess.CompletedProcess([], 0, "", "")))
    d.redes_permitidas.add(ID + "-rede"); d.container_pg = ID + "-pg"
    return d


class Guarda(unittest.TestCase):
    def test_recusa_comandos_e_opcoes_fora_da_lista(self):
        d = docker()
        base = v.argumentos_teste(ID, ID + "-v3", ID + "-rede", "/h/a/app", ["-V"])
        proibidos = [("build", "."), ("compose", "up"), ("stop", "x"), ("start", "x"), ("restart", "x"), ("pull", "x"),
                     ("network", "prune"), ("volume", "prune"), ("volume", "rm", "x"), ("image", "rm", "x"),
                     ("system", "prune"), ("cp", "a", "b"), ("rm", "x"), ("rm", "-f", "nao-confirmado"),
                     ("network", "rm", "nao-confirmado"), ("exec", "outro", "pg_isready"), ("exec", ID + "-pg", "sh"),
                     ("inspect", "/var/run/docker.sock")]
        for args in proibidos:
            with self.subTest(args=args), self.assertRaises(v.Bloqueio):
                d._guarda(args)
        def com(extra, antes="--read-only"):
            i = base.index(antes); return [*base[:i], *extra, *base[i:]]
        for extra in (["--privileged"], ["-p", "8000:8000"], ["--publish", "8000"], ["-P"], ["-v", "/:/h"],
                      ["--volume", "/:/h"], ["--cap-add", "ALL"], ["--pid", "host"], ["--device", "/dev/x"],
                      ["--volumes-from", "x"], ["--env-file", ".env"], ["--mount", "type=bind,source=/var/run/docker.sock,target=/app,readonly"],
                      ["--mount", "type=bind,source=/outra,target=/app,readonly"],
                      ["--mount", "type=bind,source=/h/a/app,target=/app"], ["--entrypoint", "sh"],
                      ["--network", "host"], ["--network", "meu-assessor_default"], ["--tmpfs", "/etc"]):
            with self.subTest(extra=extra), self.assertRaises(v.Bloqueio):
                d._guarda(tuple(com(extra)))
        sem_pull = [a for a in base if a not in ("--pull", "never")]
        with self.assertRaises(v.Bloqueio): d._guarda(tuple(sem_pull))
        with self.assertRaises(v.Bloqueio): d._guarda(tuple(a for a in base if a not in ("--label", f"{v.ROTULO}={ID}")))

    def test_aceita_os_comandos_do_roteiro_e_argumentos_do_pytest(self):
        d = docker()
        rede = ID + "-rede"
        ok = [tuple(v.argumentos_teste(ID, ID + "-v3", rede, "/h/a/app",
                                       ["-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "-rs", "tests"])),
              tuple(v.argumentos_teste(ID, ID + "-x", "none", None, ["-V"])),
              tuple(v.argumentos_teste(ID, ID + "-i", rede, "/h/b/app", ["-B", "-m", "pytest", "-v", "tests/integracao"])),
              tuple(v.pg_argumentos(ID, ID + "-pg", rede)),
              ("ps", "-a", "-q", "--no-trunc"), ("network", "ls", "-q"), ("volume", "ls", "-q"),
              ("network", "create", "--internal", "--label", f"{v.ROTULO}={ID}", rede),
              ("exec", ID + "-pg", "pg_isready", "-h", "127.0.0.1"), ("image", "inspect", v.IMAGEM_APP)]
        for args in ok:
            with self.subTest(args=args[:3]): d._guarda(args)

    def test_flags_de_isolamento_dos_containers(self):
        rede = ID + "-rede"
        args = v.argumentos_teste(ID, ID + "-v3", rede, "/h/a/app", ["-V"])
        for par in (["--rm"], ["--read-only"], ["--cap-drop", "ALL"], ["--user", "65534:65534"], ["--pull", "never"],
                    ["--security-opt", "no-new-privileges"], ["--entrypoint", "python"], ["--pids-limit", "512"],
                    ["--mount", "type=bind,source=/h/a/app,target=/app,readonly"]):
            i = args.index(par[0]); self.assertEqual(args[i:i + len(par)], par)
        self.assertEqual(args.count("--mount"), 1)
        env = [args[i + 1] for i, a in enumerate(args) if a == "-e"]
        self.assertTrue(all("=" in e for e in env))
        self.assertFalse([e for e in env if any(k in e.split("=")[0] for k in ("KEY", "TOKEN", "PASSWORD", "SECRET")) and e.split("=", 1)[1]])
        self.assertEqual(args[-2:], [v.IMAGEM_APP, "-V"])
        self.assertNotIn("--mount", v.argumentos_teste(ID, "n", "none", None, ["-V"]))
        pg = v.pg_argumentos(ID, ID + "-pg", rede)
        for par in (["--network", rede], ["--network-alias", "postgres-testes"], ["--tmpfs", "/var/lib/postgresql/data"], ["--pull", "never"]):
            i = pg.index(par[0]); self.assertEqual(pg[i:i + len(par)], par)
        self.assertNotIn("-p", pg); self.assertNotIn("--publish", pg); self.assertEqual(pg[-1], v.IMAGEM_PG)


class Parser(unittest.TestCase):
    def test_resumir(self):
        texto = ("..s..\n=== short test summary info ===\n"
                 "SKIPPED [6] tests/integracao/test_postgres.py:27: PostgreSQL descartável não solicitado\n"
                 "FAILED tests/test_x.py::test_y - AssertionError: valor-secreto\nERROR tests/test_z.py::test_w\n"
                 "1 failed, 447 passed, 6 skipped, 1 error in 12.30s\n")
        r = v.resumir(texto)
        self.assertEqual((r["passed"], r["failed"], r["skipped"], r["error"]), (447, 1, 6, 1))
        self.assertEqual(r["falhas"], ["tests/test_x.py::test_y", "tests/test_z.py::test_w"])
        self.assertEqual(r["skips"], {"tests/integracao/test_postgres.py: PostgreSQL descartável não solicitado": 6})
        self.assertNotIn("segredo", json.dumps(r))
        self.assertEqual(v.resumir("")["passed"], 0)


class Pacote(unittest.TestCase):
    def test_verificacao_estrita(self):
        with tempfile.TemporaryDirectory() as t:
            base = Path(t).resolve() / "u"; (base / "app").mkdir(parents=True)
            (base / "app/a.py").write_bytes(b"x"); (base / "MANIFESTO.json").write_text("{}")
            man = Path(t) / "m.json"; man.write_text(json.dumps({"app/a.py": hashlib.sha256(b"x").hexdigest()}))
            self.assertEqual(v.verificar_pacote(base, man, 1), 1)
            (base / "app/a.py").write_bytes(b"y")
            with self.assertRaises(v.Bloqueio): v.verificar_pacote(base, man, 1)
            (base / "app/a.py").write_bytes(b"x"); (base / "extra.txt").write_text("e")
            with self.assertRaises(v.Bloqueio): v.verificar_pacote(base, man, 1)
            (base / "extra.txt").unlink(); (base / "app/l").symlink_to(base / "app/a.py")
            with self.assertRaises(v.Bloqueio): v.verificar_pacote(base, man, 1)
            with self.assertRaises(v.Bloqueio): v.verificar_pacote(Path(t) / "inexistente", man, 1)


class Fluxo(unittest.TestCase):
    def simular(self, mudar=None, python="Python 3.12.16", id_imagem=v.ID_APP, resultado=None, rotulo_pg=ID):
        resultado = resultado or {}
        chamadas, estado = [], {"existentes": {"aaa": "/app|running|t1|0", "bbb": "/db|running|t2|0"}, "pg": False, "rede": False}

        def run(argv, **kw):
            a = argv[1:]; chamadas.append(a)
            cp = lambda rc=0, out="": subprocess.CompletedProcess(argv, rc, out, "")
            if a[:3] == ["ps", "-a", "-q"]:
                return cp(out="" if "--filter" in a else "\n".join(estado["existentes"]) + "\n")
            if a[0] == "inspect" and "{{.State.Status}}" in a[2]:
                cid = a[3]; return cp(out=f"{cid}|{estado['existentes'][cid]}\n")
            if a[0] == "inspect":
                if a[3] == ID + "-pg" and estado["pg"]: return cp(out=f"pgid|{rotulo_pg}\n")
                return cp(rc=1)
            if a[:2] == ["network", "ls"]:
                return cp(out="" if "-q" in a else "bridge\nmeu-assessor_default\n")
            if a[:2] == ["network", "inspect"]: return cp(out=f"netid|{ID}\n") if estado["rede"] else cp(rc=1)
            if a[:2] == ["network", "create"]: estado["rede"] = True; return cp()
            if a[:2] == ["network", "rm"]: estado["rede"] = False; return cp()
            if a[:2] == ["volume", "ls"]: return cp(out="vol1\nvol2\n")
            if a[:2] == ["image", "inspect"]: return cp(out=(id_imagem if v.IMAGEM_APP in a else "sha256:pg") + "\n")
            if a[0] == "exec": return cp()
            if a[0] == "rm": estado["pg"] = False; return cp()
            if a[0] == "run" and "--detach" in a: estado["pg"] = True; return cp(out="pgid\n")
            if a[0] == "run":
                etapa = a[a.index("--name") + 1].removeprefix(ID + "-")
                if mudar == etapa: estado["existentes"]["aaa"] = "/app|running|t9|1"
                if etapa == "python": return cp(out=python + "\n")
                if etapa == "pipcheck": return cp(out="No broken requirements found.\n")
                if etapa == "integracao":
                    return cp(out="".join(f"tests/integracao/test_postgres.py::test_{i} PASSED [ 10%]\n" for i in range(6)) + "6 passed in 3s\n")
                rc, out = resultado.get(etapa, (0, "448 passed in 10s\n" if etapa == "v3" else "427 passed in 9s\n"))
                return cp(rc=rc, out=out)
            raise AssertionError(a)
        d = docker(run)
        with tempfile.TemporaryDirectory() as t:
            pacotes = [("v3", Path("/h/a"), "m", 177), ("rollback_v3", Path("/h/b"), "m", 175)]
            rel = v.executar(d, pacotes, ID, Path(t))
        return rel, chamadas

    def test_sucesso_com_isolamento_comprovado(self):
        rel, c = self.simular()
        self.assertEqual(rel["status"], "aprovado")
        self.assertEqual(rel["imagem"], {"nome": v.IMAGEM_APP, "id": v.ID_APP, "confere": True})
        self.assertEqual(rel["python"]["versao"], "Python 3.12.16")
        self.assertEqual((rel["pip_check"]["codigo"], rel["etapas"]["v3"]["passed"], rel["etapas"]["rollback_v3"]["passed"]), (0, 448, 427))
        self.assertEqual(len(rel["etapas"]["integracao_postgres"]["aprovados"]), 6)
        self.assertTrue(rel["isolamento"]["containers_existentes_inalterados"])
        self.assertEqual(rel["limpeza"]["postgres"], "removido"); self.assertEqual(rel["limpeza"]["rede"], "removido")
        self.assertEqual({k: x for k, x in rel["limpeza"].items() if k not in ("postgres", "rede")}, {k: "ausente" for k in ("python", "pipcheck", "v3", "rollback_v3", "integracao")})
        self.assertEqual(rel["isolamento"]["restos_do_ensaio"], {"containers": 0, "redes": 0})
        self.assertTrue(rel["isolamento"]["redes_inalteradas"] and rel["isolamento"]["volumes_inalterados"])
        usados = {a[0] for a in c}
        self.assertLessEqual(usados, v.SUBCOMANDOS)
        self.assertEqual([a for a in c if a[0] == "rm"], [["rm", "-f", "pgid"]])
        self.assertEqual([a for a in c if a[:2] == ["network", "rm"]], [["network", "rm", "netid"]])
        self.assertEqual(len([a for a in c if a[:2] == ["network", "create"]]), 1)
        self.assertIn("--internal", [a for a in c if a[:2] == ["network", "create"]][0])
        for a in (x for x in c if x[0] == "run"):
            self.assertEqual(a[a.index("--pull") + 1], "never"); self.assertIn("--label", a)

    def test_falha_interrompe_mas_limpa(self):
        rel, c = self.simular(resultado={"v3": (1, "FAILED tests/test_x.py::test_y\n1 failed, 447 passed, 6 skipped in 9s\n")})
        self.assertEqual(rel["status"], "bloqueado"); self.assertIn("v3", rel["causa"])
        self.assertEqual(rel["etapas"]["v3"]["falhas"], ["tests/test_x.py::test_y"])
        self.assertFalse([a for a in c if a[0] == "run" and (ID + "-rollback_v3") in a])
        self.assertEqual(rel["limpeza"]["postgres"], "removido"); self.assertEqual(rel["limpeza"]["rede"], "removido")
        self.assertEqual(rel["isolamento"]["restos_do_ensaio"], {"containers": 0, "redes": 0})

    def test_skips_reais_sao_registrados_e_postgres_exige_seis(self):
        rel, _ = self.simular(resultado={"v3": (0, "SKIPPED [6] tests/integracao/test_postgres.py:27: x\n442 passed, 6 skipped in 9s\n")})
        self.assertEqual(rel["etapas"]["v3"]["skipped"], 6); self.assertEqual(rel["etapas"]["v3"]["skips"], {"tests/integracao/test_postgres.py: x": 6})

    def test_python_ou_imagem_divergentes_bloqueiam_cedo(self):
        rel, c = self.simular(python="Python 3.14.10")
        self.assertEqual(rel["status"], "bloqueado")
        self.assertFalse([a for a in c if a[0] == "run" and any(x.endswith("-v3") for x in a)])
        rel, c = self.simular(id_imagem="sha256:outra")
        self.assertEqual(rel["status"], "bloqueado"); self.assertEqual(rel["causa"], "ID da imagem diverge do esperado")
        self.assertFalse([a for a in c if a[0] in ("run", "rm") or a[:2] == ["network", "create"]])

    def test_container_existente_alterado_reprova_o_isolamento(self):
        rel, _ = self.simular(mudar="v3")
        self.assertFalse(rel["isolamento"]["containers_existentes_inalterados"]); self.assertEqual(rel["status"], "bloqueado")

    def test_identidade_divergente_nao_remove(self):
        rel, c = self.simular(rotulo_pg="outra-execucao")
        self.assertEqual(rel["limpeza"]["postgres"], "identidade-divergente-nao-removido")
        self.assertFalse([a for a in c if a[0] == "rm"])


if __name__ == "__main__":
    unittest.main()
