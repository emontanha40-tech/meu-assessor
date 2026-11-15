"""Recuperação ADMINISTRATIVA de acesso à conta do aplicativo (Pastor One / Assessor Voice), só pelo terminal da máquina do backend.

Não existe "esqueci a senha" por tela, WhatsApp ou rota: quem recupera é o dono, no terminal administrativo, e o MFA nunca é desativado.

  verificar-recuperacao      só LÊ: diz se a conta, o autenticador e a cópia de segurança estão prontos. Não altera nada.
  redefinir-senha            nova senha (digitada oculta). O autenticador atual é PRESERVADO e é a prova de que é o dono: exige um código
                             de 6 dígitos válido agora. Senha esquecida + autenticador em mãos.
  reinscrever-autenticador   novo segredo do autenticador (aparelho perdido). Exige a SENHA atual e a prova do NOVO aparelho (código novo).
                             Senha E autenticador perdidos: de propósito NÃO há comando (anularia o MFA); ver docs/SEGURANCA.md.

Proteções comuns (todas com teste):
 - cópia de segurança VERIFICADA antes de qualquer escrita: arquivo `assessor-*.sql.gz` com no máximo 2 h, gzip íntegro até o fim, rodapé do
   pg_dump presente, tabela `usuario_app` com a linha DESTA conta. Sem isso nada é alterado;
 - só terminal interativo; senhas por `getpass` (não aparecem, não vão a log, a histórico nem ao banco em claro);
 - mesmas travas do login: 3 tentativas por execução, 5 erros no total bloqueiam por 15 min, cada código vale uma vez;
 - confirmação escrita ("REDEFINIR <usuário>") e resumo do que muda e do que é preservado;
 - UMA transação: ou muda tudo ou nada. Muda SOMENTE a linha desta conta (senha ou segredo), encerra as sessões dela e grava a auditoria;
   Google, Microsoft, Evolution, SECRET_KEY, membros, indicadores e demais contas não são tocados;
 - a saída só traz verdadeiro/falso, nomes e contagens: nunca senha, hash, segredo, código ou token.
"""
from __future__ import annotations

import gzip
import hashlib
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from getpass import getpass
from pathlib import Path

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from assessor.agentes.base import FUSO
from assessor.api import acesso
from assessor.config import get_settings
from assessor.models import LogAuditoria, SessaoApp, UsuarioApp
from assessor.seguranca import cifrar, decifrar

BACKUP_IDADE_MAX = timedelta(hours=2)
BACKUP_TAMANHO_MIN = 1000
TENTATIVAS = 3
RODAPE = b"PostgreSQL database dump complete"
COMANDO_BACKUP = ("docker exec meu-assessor-backup-1 sh -c 'pg_dump -h postgres -U assessor -d assessor --no-owner | "
                  "gzip > /backups/assessor-antes-recuperacao-$(date +%Y-%m-%d_%H%M%S).sql.gz'")


class RecuperacaoNegada(RuntimeError):
    """Pré-condição não atendida: NADA foi alterado."""


@dataclass(frozen=True)
class Copia:
    nome: str
    tamanho: int
    idade_min: int
    sha256_12: str
    contas_na_copia: int

    def resumo(self) -> str:
        return f"{self.nome} ({self.tamanho // 1024} KB, {self.idade_min} min, sha256 {self.sha256_12}…, {self.contas_na_copia} conta(s) de acesso dentro)"


def _agora(agora: datetime | None) -> datetime:
    return agora or datetime.now(FUSO)


def _local(d: datetime) -> datetime:
    return d.replace(tzinfo=FUSO) if d.tzinfo is None else d.astimezone(FUSO)


# ------------------------------------------------------------------------------------------------ cópia de segurança
def verificar_copia(pasta: Path, usuario: UsuarioApp, agora: datetime | None = None, idade_max: timedelta = BACKUP_IDADE_MAX) -> Copia:
    """A cópia MAIS RECENTE precisa ser recente, inteira e conter esta conta. Lê o arquivo em fluxo e NUNCA devolve conteúdo dele."""
    agora = _agora(agora)
    achados = [p for p in Path(pasta).glob("assessor-*.sql.gz") if p.is_file() and not p.is_symlink()]
    if not achados:
        raise RecuperacaoNegada("Não há cópia de segurança (assessor-*.sql.gz). Crie uma agora, no terminal do computador:\n  " + COMANDO_BACKUP)
    cop = max(achados, key=lambda p: p.stat().st_mtime)
    idade = agora - datetime.fromtimestamp(cop.stat().st_mtime, FUSO)
    if idade > idade_max:
        raise RecuperacaoNegada(f"A cópia mais recente ({cop.name}) tem {int(idade.total_seconds() // 60)} min; o limite é "
                                f"{int(idade_max.total_seconds() // 60)} min. Crie uma nova:\n  " + COMANDO_BACKUP)
    if idade < timedelta(minutes=-5):
        raise RecuperacaoNegada(f"A cópia {cop.name} está datada no futuro; confira o relógio da máquina.")
    if cop.stat().st_size < BACKUP_TAMANHO_MIN:
        raise RecuperacaoNegada(f"A cópia {cop.name} é pequena demais para ser válida.")
    sha = hashlib.sha256()
    with open(cop, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            sha.update(bloco)
    alvo = f"{usuario.id}\t{usuario.nome}\t".encode()
    dentro, contas, achou, rodape = False, 0, False, False
    try:
        with gzip.open(cop, "rb") as g:
            for linha in g:
                if linha.startswith(b"COPY public.usuario_app "):
                    dentro = True
                elif dentro and linha.rstrip(b"\r\n") == b"\\.":
                    dentro = False
                elif dentro:
                    contas += 1
                    achou = achou or linha.startswith(alvo)
                elif RODAPE in linha:
                    rodape = True
    except (OSError, EOFError) as e:
        raise RecuperacaoNegada(f"A cópia {cop.name} está corrompida ({type(e).__name__}). Crie uma nova:\n  " + COMANDO_BACKUP) from None
    if not rodape:
        raise RecuperacaoNegada(f"A cópia {cop.name} está incompleta (sem o fim do pg_dump). Crie uma nova:\n  " + COMANDO_BACKUP)
    if not achou:
        raise RecuperacaoNegada(f"A cópia {cop.name} não contém esta conta. Crie uma nova:\n  " + COMANDO_BACKUP)
    return Copia(cop.name, cop.stat().st_size, max(0, int(idade.total_seconds() // 60)), sha.hexdigest()[:12], contas)


def _pasta(pasta: Path | None) -> Path:
    return Path(pasta) if pasta is not None else Path(get_settings().dados_dir) / "backups"


# ------------------------------------------------------------------------------------------------ pré-condições
def _conta(s: Session, nome: str) -> UsuarioApp:
    u = s.scalar(select(UsuarioApp).where(UsuarioApp.nome == nome.strip()))
    if u is None or not u.ativo:
        raise RecuperacaoNegada("Não existe uma conta ATIVA com esse nome. Nada foi alterado.")
    return u


def _sem_bloqueio(u: UsuarioApp, agora: datetime) -> None:
    if u.bloqueado_ate is not None and _local(u.bloqueado_ate) > agora:
        raise RecuperacaoNegada(f"A conta está bloqueada até {_local(u.bloqueado_ate):%H:%M} por tentativas erradas. Aguarde ou use "
                                "'desbloquear' (que só limpa o bloqueio). Nada foi alterado.")


def _segredo_legivel(u: UsuarioApp) -> str:
    try:
        return decifrar(u.totp_cifrado)
    except Exception:  # noqa: BLE001 — chave trocada ou dado corrompido: nunca detalha
        raise RecuperacaoNegada("O segredo do autenticador não pôde ser lido com a SECRET_KEY atual. NÃO prossiga com a senha; use "
                                "'reinscrever-autenticador' (precisa da senha atual). Nada foi alterado.") from None


def _falha(s: Session, u: UsuarioApp, agora: datetime) -> None:
    """Mesma regra do login: conta o erro e, no quinto, bloqueia por 15 minutos."""
    u.falhas = (u.falhas or 0) + 1
    if u.falhas >= acesso.MAX_FALHAS:
        u.bloqueado_ate, u.falhas = agora + acesso.BLOQUEIO, 0
    s.commit()


def _encerrar_sessoes(s: Session, u: UsuarioApp) -> int:
    return s.execute(update(SessaoApp).where(SessaoApp.usuario_id == u.id, SessaoApp.encerrada.is_(False)).values(encerrada=True)).rowcount


def _auditar(s: Session, acao: str, u: UsuarioApp, copia: Copia, sessoes: int) -> None:
    s.add(LogAuditoria(usuario=u.nome[:80], canal="admin", acao=acao[:60], escopo="usuario_app",
                       detalhe=f"sessoes_encerradas={sessoes}; copia={copia.nome}; sha256={copia.sha256_12}"[:255]))


def _resumo(copia: Copia, nome: str, muda: str, preserva: str) -> str:
    return (f"\nConta: {nome}\nCópia de segurança verificada: {copia.resumo()}\nSerá alterado: {muda}\nSerá preservado: {preserva}\n"
            "Todas as sessões abertas desta conta (app e Voice) serão encerradas.\n")


PRESERVA_SENHA = "o autenticador, a SECRET_KEY, Google, Microsoft, Evolution, membros, indicadores e as demais contas"
PRESERVA_MFA = "a senha, a SECRET_KEY, Google, Microsoft, Evolution, membros, indicadores e as demais contas"


# ------------------------------------------------------------------------------------------------ comandos
def verificar(s: Session, entrada=input, pasta_backups: Path | None = None, agora: datetime | None = None) -> str:
    """SOMENTE LEITURA. Mostra se a recuperação pode começar e, se não, o que falta."""
    agora = _agora(agora)
    nome = (entrada("Nome de usuário da conta: ").strip())
    linhas, falta = [], []

    def item(rotulo: str, ok: bool, motivo: str = "") -> None:
        linhas.append(f"  [{'ok' if ok else 'FALTA'}] {rotulo}" + (f" — {motivo}" if motivo and not ok else ""))
        if not ok:
            falta.append(rotulo)

    u = s.scalar(select(UsuarioApp).where(UsuarioApp.nome == nome))
    item("conta existe e está ativa", u is not None and bool(u.ativo))
    ativos = s.scalar(select(func.count()).select_from(UsuarioApp).where(UsuarioApp.ativo)) or 0
    item("exatamente 1 conta ativa (exigência da API)", ativos == 1, f"há {ativos}")
    if u is not None and u.ativo:
        item("conta não está bloqueada", u.bloqueado_ate is None or _local(u.bloqueado_ate) <= agora)
        try:
            _segredo_legivel(u)
            item("segredo do autenticador legível com a SECRET_KEY atual (redefinir-senha possível)", True)
        except RecuperacaoNegada:
            item("segredo do autenticador legível com a SECRET_KEY atual (redefinir-senha possível)", False, "use reinscrever-autenticador")
        sess = s.scalar(select(func.count()).select_from(SessaoApp).where(SessaoApp.usuario_id == u.id, SessaoApp.encerrada.is_(False))) or 0
        linhas.append(f"  [info] sessões abertas desta conta: {sess}")
        try:
            c = verificar_copia(_pasta(pasta_backups), u, agora)
            item("cópia de segurança recente, íntegra e com esta conta", True)
            linhas.append(f"  [info] {c.resumo()}")
        except RecuperacaoNegada as e:
            item("cópia de segurança recente, íntegra e com esta conta", False, str(e).split("\n")[0])
    cab = "PRONTO para a recuperação." if not falta else "NÃO PRONTO: " + "; ".join(falta) + "."
    return "Verificação (nada foi alterado):\n" + "\n".join(linhas) + "\n" + cab


def redefinir_senha(s: Session, entrada=input, senha_oculta=getpass, pasta_backups: Path | None = None, agora: datetime | None = None,
                    escrever=print) -> str:
    agora = _agora(agora)
    nome = entrada("Nome de usuário da conta: ").strip()
    try:
        u = _conta(s, nome)
        _sem_bloqueio(u, agora)
        segredo_antes = _segredo_legivel(u)
        copia = verificar_copia(_pasta(pasta_backups), u, agora)
    except RecuperacaoNegada as e:
        return str(e)
    escrever(_resumo(copia, u.nome, "somente a senha", PRESERVA_SENHA))
    # prova de posse do autenticador ATUAL (o MFA continua sendo o guardião)
    for _ in range(TENTATIVAS):
        if acesso.codigo_valido(u, entrada("Código de 6 dígitos do aplicativo autenticador (o atual): "), agora):
            s.commit()                                            # o código gasto vale uma vez só
            break
        _falha(s, u, agora)
        if u.bloqueado_ate is not None and _local(u.bloqueado_ate) > agora:
            return "Muitos erros: a conta ficou bloqueada por 15 minutos. Nada foi alterado."
        escrever("Esse código não confere (cada código vale uma vez; espere o próximo, se for o mesmo de agora há pouco).")
    else:
        return "Código não conferido. Nada foi alterado."
    if entrada(f"Para confirmar, digite exatamente  REDEFINIR {u.nome}  : ").strip() != f"REDEFINIR {u.nome}":
        return "Confirmação não conferiu. Nada foi alterado."
    nova = senha_oculta(f"Nova senha (mínimo {acesso.SENHA_MINIMA} caracteres; não aparece na tela): ")
    if nova != senha_oculta("Repita a nova senha: "):
        return "As senhas não conferem. Nada foi alterado."
    if len(nova) < acesso.SENHA_MINIMA:
        return f"A senha precisa ter pelo menos {acesso.SENHA_MINIMA} caracteres. Nada foi alterado."
    if acesso.senha_confere(nova, u.senha_hash):
        return "A nova senha precisa ser diferente da atual. Nada foi alterado."
    try:
        u.senha_hash = acesso.hash_senha(nova)
        u.falhas, u.bloqueado_ate = 0, None
        n = _encerrar_sessoes(s, u)
        _auditar(s, "admin.redefinir_senha", u, copia, n)
        s.commit()
    except Exception as e:  # noqa: BLE001
        s.rollback()
        return f"Falhou ({type(e).__name__}); nada foi alterado."
    s.refresh(u)
    ok_senha = acesso.senha_confere(nova, u.senha_hash)
    ok_mfa = decifrar(u.totp_cifrado) == segredo_antes
    ativas = s.scalar(select(func.count()).select_from(SessaoApp).where(SessaoApp.usuario_id == u.id, SessaoApp.encerrada.is_(False)))
    del nova, segredo_antes
    return (f"Pronto: a senha de {u.nome} foi redefinida.\nVerificado: nova senha confere: {'sim' if ok_senha else 'NÃO'}; autenticador "
            f"preservado: {'sim' if ok_mfa else 'NÃO'}; conta ativa: {'sim' if u.ativo else 'NÃO'}; sessões abertas: {ativas}.\n"
            f"Cópia usada: {copia.nome}. Entre de novo no aplicativo e no Voice com a nova senha e o código do seu autenticador.")


def reinscrever_autenticador(s: Session, entrada=input, senha_oculta=getpass, pasta_backups: Path | None = None, agora: datetime | None = None,
                             escrever=print) -> str:
    agora = _agora(agora)
    nome = entrada("Nome de usuário da conta: ").strip()
    try:
        u = _conta(s, nome)
        _sem_bloqueio(u, agora)
        copia = verificar_copia(_pasta(pasta_backups), u, agora)
    except RecuperacaoNegada as e:
        return str(e)
    escrever(_resumo(copia, u.nome, "somente o segredo do autenticador (o aparelho antigo deixa de valer)", PRESERVA_MFA))
    for _ in range(TENTATIVAS):                                   # fator de conhecimento: a senha ATUAL
        if acesso.senha_confere(senha_oculta("Senha atual (não aparece na tela): "), u.senha_hash):
            break
        _falha(s, u, agora)
        if u.bloqueado_ate is not None and _local(u.bloqueado_ate) > agora:
            return "Muitos erros: a conta ficou bloqueada por 15 minutos. Nada foi alterado."
        escrever("Senha não confere.")
    else:
        return "Senha não conferida. Nada foi alterado."
    if entrada(f"Para confirmar, digite exatamente  REINSCREVER {u.nome}  : ").strip() != f"REINSCREVER {u.nome}":
        return "Confirmação não conferiu. Nada foi alterado."
    segredo = acesso.novo_segredo_totp()
    grupos = " ".join(segredo[i:i + 4] for i in range(0, len(segredo), 4))
    escrever("\nNo celular (autenticador NOVO): + → \"Inserir chave de configuração\" e digite (esta chave só aparece agora; "
             "não a copie para lugar nenhum):")
    escrever(f"   Nome da conta: Pastor One ({u.nome})\n   Chave: {grupos}\n   Tipo: baseado em tempo\n")
    passo = None
    for _ in range(TENTATIVAS):                                   # prova de posse do aparelho NOVO
        passo = acesso.passo_do_codigo(segredo, entrada("Digite o código de 6 dígitos que apareceu no aplicativo NOVO: "), agora.timestamp())
        if passo is not None:
            break
        escrever("Esse código não confere. Confira a chave e a hora do celular.")
    if passo is None:
        return "O novo autenticador não foi confirmado. Nada foi alterado."
    try:
        u.totp_cifrado, u.ultimo_passo_totp = cifrar(segredo), passo
        u.falhas, u.bloqueado_ate = 0, None
        n = _encerrar_sessoes(s, u)
        _auditar(s, "admin.reinscrever_autenticador", u, copia, n)
        s.commit()
    except Exception as e:  # noqa: BLE001
        s.rollback()
        return f"Falhou ({type(e).__name__}); nada foi alterado."
    s.refresh(u)
    ok_novo = decifrar(u.totp_cifrado) == segredo
    ativas = s.scalar(select(func.count()).select_from(SessaoApp).where(SessaoApp.usuario_id == u.id, SessaoApp.encerrada.is_(False)))
    del segredo
    return (f"Pronto: o autenticador de {u.nome} foi reinscrito.\nVerificado: novo segredo gravado e confirmado: {'sim' if ok_novo else 'NÃO'}; "
            f"senha preservada: sim; conta ativa: {'sim' if u.ativo else 'NÃO'}; sessões abertas: {ativas}.\nCópia usada: {copia.nome}.")


def exigir_terminal() -> None:
    if not sys.stdin.isatty():
        sys.exit("Este comando só roda em terminal interativo (use docker exec -it). Nada foi alterado.")
