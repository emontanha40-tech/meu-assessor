"""Monta, de forma REPRODUZÍVEL, a unidade mínima do Meu Assessor unificado (missão MA-UNIFICADO-04, 13/11/2026).

Entrada fixa: o commit cea874f (o código que rodava quando o app de produção subiu) + implantacao/unificado-min/unidade-minima.patch
(rota /api/v1/assistente, perfil somente leitura do coordenador, conversa por sessão, filtro de sexo corrigido — correção 2,
aprovada em 13/11 — e os testes). Mudanças futuras na pasta de trabalho NÃO alteram o resultado. A correção 1 (igreja com nome
completo, correcoes-opcionais.patch) foi ADIADA pelo pastor e só entra com --com-correcoes, mediante nova decisão.

Uso, na raiz do projeto:
  python3 scripts/montar-unidade-minima.py                    # monta em ~/meu-assessor-implantacao/unificado-min e confere
  python3 scripts/montar-unidade-minima.py --conferir         # só confere a unidade já montada contra o manifesto
  python3 scripts/montar-unidade-minima.py --gerar-manifesto  # (uma vez) grava o manifesto da unidade montada agora

Não reinicia nada, não toca no Docker, não lê .env nem dados. Nunca sobrescreve uma unidade existente.
"""
from pathlib import Path
import hashlib
import subprocess
import sys
import tempfile

RAIZ = Path(__file__).resolve().parents[1]
PASTA = RAIZ / "implantacao" / "unificado-min"
BASE = "cea874f"
DESTINO = Path.home() / "meu-assessor-implantacao" / ("unificado-min-com-correcoes" if "--com-correcoes" in sys.argv else "unificado-min")
MANIFESTO = PASTA / ("MANIFESTO-com-correcoes.sha256" if "--com-correcoes" in sys.argv else "MANIFESTO.sha256")
PONTOS_DE_MONTAGEM = ("dados", "credenciais")   # montados à parte no override; aqui ficam vazios


def hashes(app: Path) -> list[str]:
    linhas = []
    for p in sorted(x for x in app.rglob("*") if x.is_file()):
        rel = p.relative_to(app.parent).as_posix()
        if rel.split("/")[1] in PONTOS_DE_MONTAGEM:
            continue
        linhas.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {rel}")
    return linhas


def conferir(app: Path) -> bool:
    esperado = MANIFESTO.read_text(encoding="utf-8").splitlines()
    atual = hashes(app)
    if atual == esperado:
        print(f"CONFERE: {len(atual)} arquivos iguais ao manifesto ({MANIFESTO.name})")
        return True
    a, e = set(atual), set(esperado)
    for linha in sorted((a - e) | (e - a))[:20]:
        print("  DIFERENTE:", linha.split("  ", 1)[1])
    print("NÃO CONFERE com o manifesto")
    return False


def montar(destino: Path) -> Path:
    subprocess.run(["git", "-C", str(RAIZ), "cat-file", "-e", f"{BASE}^{{commit}}"], check=True)
    destino.mkdir(parents=True)
    arquivo = subprocess.run(["git", "-C", str(RAIZ), "archive", BASE, "app"], check=True, capture_output=True).stdout
    subprocess.run(["tar", "-x", "-C", str(destino)], input=arquivo, check=True)
    patches = [PASTA / "unidade-minima.patch"] + ([PASTA / "correcoes-opcionais.patch"] if "--com-correcoes" in sys.argv else [])
    for patch in patches:
        subprocess.run(["patch", "-p1", "--batch", "--forward", "--quiet", "-d", str(destino), "-i", str(patch)], check=True)
    for nome in PONTOS_DE_MONTAGEM:
        (destino / "app" / nome).mkdir(exist_ok=True)
    subprocess.run(["chmod", "-R", "go-rwx", str(destino)], check=True)
    sha_patches = ", ".join(f"{p.name} sha256={hashlib.sha256(p.read_bytes()).hexdigest()[:16]}" for p in patches)
    (destino / "ORIGEM.txt").write_text(f"base: commit {BASE}\npatches: {sha_patches}\n", encoding="utf-8")
    return destino / "app"


def main() -> int:
    if "--conferir" in sys.argv:
        return 0 if conferir(DESTINO / "app") else 1
    if DESTINO.exists():
        print(f"{DESTINO} já existe: nada foi sobrescrito. Para conferir: --conferir")
        return 1
    if "--gerar-manifesto" not in sys.argv and not MANIFESTO.exists():
        print(f"Falta {MANIFESTO}: rode uma vez com --gerar-manifesto (e revise antes de usar).")
        return 1
    with tempfile.TemporaryDirectory(prefix="unidade-minima-") as tmp:
        app = montar(Path(tmp) / "u")
        if "--gerar-manifesto" in sys.argv:
            MANIFESTO.write_text("\n".join(hashes(app)) + "\n", encoding="utf-8")
            print(f"manifesto gravado: {MANIFESTO} ({len(hashes(app))} arquivos)")
        elif not conferir(app):
            return 1
        DESTINO.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["chmod", "700", str(DESTINO.parent)], check=True)
        subprocess.run(["cp", "-Rp", str(Path(tmp) / "u"), str(DESTINO)], check=True)
    print(f"unidade montada em {DESTINO} (base {BASE}{' + correções opcionais' if '--com-correcoes' in sys.argv else ''})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
