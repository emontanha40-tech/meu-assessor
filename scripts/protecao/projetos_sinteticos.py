"""Cadastro G fechado: três fixtures estruturais; nenhum repositório real importado."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile


class ProjetoRecusado(RuntimeError):
    def __init__(self):super().__init__("G_CONTEXTO")


@dataclass(frozen=True)
class Projeto:
    identificador: str
    raiz: Path
    identidade: tuple
    repositorio: tuple
    ambiente: str = "testes"
    politica: str = "sintetica-v1"

    @property
    def referencia(self):
        return hashlib.sha256(json.dumps([self.identificador, self.identidade, self.repositorio,
            self.ambiente, self.politica], separators=(",", ":")).encode()).hexdigest()


class CadastroSintetico:
    def __init__(self):
        self.raiz = Path(tempfile.mkdtemp(prefix="ma-projetos-dg-", dir="/private/tmp"))
        self._projetos = {}
        self._memoria = {}
        for numero, pasta in enumerate(("projeto", "projeto-um", "projeto-um-extra")):
            raiz = self.raiz / pasta;raiz.mkdir(mode=0o700)
            # Estrutura fictícia de identidade Git; não executa git init.
            (raiz / ".git").mkdir(mode=0o700)
            (raiz / ".git/HEAD").write_text("ref: refs/heads/ficticia\n")
            (raiz / "documentacao").mkdir(mode=0o700)
            st = raiz.stat();git = (raiz / ".git").stat()
            id = "sintetico-" + chr(97+numero)
            self._projetos[id] = Projeto(id, raiz, (st.st_dev, st.st_ino), (git.st_dev, git.st_ino), politica=id+"-v1")
            self._memoria[id] = []

    def obter(self, id):
        if type(id) is not str or id not in self._projetos:raise ProjetoRecusado()
        return self._projetos[id]

    def conferir(self, projeto):
        if type(projeto) is not Projeto or self._projetos.get(projeto.identificador) is not projeto or projeto.ambiente != "testes":raise ProjetoRecusado()
        fd = git = -1
        try:
            if projeto.raiz.parent != self.raiz or self.raiz.is_symlink():raise ProjetoRecusado()
            fd = os.open(projeto.raiz, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            git = os.open(".git", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            if (os.fstat(fd).st_dev, os.fstat(fd).st_ino) != projeto.identidade:raise ProjetoRecusado()
            if (os.fstat(git).st_dev, os.fstat(git).st_ino) != projeto.repositorio:raise ProjetoRecusado()
            return projeto.referencia
        except Exception:raise ProjetoRecusado() from None
        finally:
            if git >= 0:os.close(git)
            if fd >= 0:os.close(fd)

    def caminho(self, projeto, relativo):
        self.conferir(projeto)
        if relativo not in ("documentacao/manual.md",):raise ProjetoRecusado()
        fd = os.open(projeto.raiz, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            pasta = os.open("documentacao", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            try:
                try:st = os.stat("manual.md", dir_fd=pasta, follow_symlinks=False)
                except FileNotFoundError:return "ausente"
                if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:raise ProjetoRecusado()
                return "regular"
            finally:os.close(pasta)
        except Exception:raise ProjetoRecusado() from None
        finally:os.close(fd)

    def lembrar(self, projeto, digest):
        self.conferir(projeto)
        if type(digest) is not str or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):raise ProjetoRecusado()
        self._memoria[projeto.identificador].append(digest)

    def memoria(self, projeto):
        self.conferir(projeto)
        return tuple(self._memoria[projeto.identificador])
