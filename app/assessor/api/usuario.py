"""Acesso do pastor ao aplicativo, criado por ele mesmo no terminal (a senha não aparece na tela nem é guardada).

Dentro do container, de forma interativa:
    docker compose exec app python -m assessor.api.usuario criar
    docker compose exec app python -m assessor.api.usuario desbloquear
    docker compose exec app python -m assessor.api.usuario sair-de-tudo      (encerra todas as sessões)

Recuperação de acesso (conta que já existe; ver assessor/api/recuperacao.py e docs/SEGURANCA.md). Só em terminal interativo:
    docker exec -it meu-assessor-app-1 python -m assessor.api.usuario verificar-recuperacao      (só lê; nada é alterado)
    docker exec -it meu-assessor-app-1 python -m assessor.api.usuario redefinir-senha            (autenticador atual preservado)
    docker exec -it meu-assessor-app-1 python -m assessor.api.usuario reinscrever-autenticador   (precisa da senha atual)
"""
import sys
from getpass import getpass

from sqlalchemy import select, update

from assessor.api import acesso, recuperacao
from assessor.config import get_settings
from assessor.models import SessaoApp, UsuarioApp


def _nome_padrao() -> str:
    return get_settings().pastor_nome or "pastor"


def criar(s, entrada=input, senha_oculta=getpass) -> str:
    nome = (entrada(f"Nome de usuário [{_nome_padrao()}]: ").strip() or _nome_padrao())
    if s.scalar(select(UsuarioApp).where(UsuarioApp.nome == nome)) is not None:
        return f"Já existe o usuário {nome}."
    senha = senha_oculta(f"Escolha uma senha (mínimo {acesso.SENHA_MINIMA} caracteres; não aparece na tela): ")
    if senha != senha_oculta("Repita a senha: "):
        return "As senhas não conferem. Nada foi criado."
    try:
        u, segredo = acesso.criar_usuario(s, nome, senha)
    except ValueError as e:
        return f"Nada foi criado: {e}."
    grupos = " ".join(segredo[i:i + 4] for i in range(0, len(segredo), 4))
    print("\nNo celular, abra o aplicativo autenticador (Google Authenticator, Microsoft Authenticator…),")
    print("toque em + → \"Inserir chave de configuração\" e digite:")
    print(f"   Nome da conta: Pastor One ({nome})\n   Chave: {grupos}\n   Tipo: baseado em tempo")
    print(f"(ou use este link num leitor de QR: {acesso.uri_autenticador(segredo, nome)})\n")
    for _ in range(3):
        passo = acesso.passo_do_codigo(segredo, entrada("Digite o código de 6 dígitos que apareceu: "))
        if passo is not None:
            u.ativo, u.ultimo_passo_totp = True, passo  # este código já foi usado
            s.commit()
            return f"Pronto! O acesso de {nome} está ativo."
        print("Esse código não confere. Confira a chave e a hora do celular.")
    s.delete(u)
    s.commit()
    return "Não confirmou o código: o acesso não foi criado. Rode o comando de novo."


def desbloquear(s, entrada=input) -> str:
    nome = (entrada(f"Nome de usuário [{_nome_padrao()}]: ").strip() or _nome_padrao())
    u = s.scalar(select(UsuarioApp).where(UsuarioApp.nome == nome))
    if u is None:
        return f"Não existe o usuário {nome}."
    u.falhas, u.bloqueado_ate = 0, None
    s.commit()
    return f"Desbloqueado: {nome}."


def sair_de_tudo(s) -> str:
    n = s.execute(update(SessaoApp).where(SessaoApp.encerrada.is_(False)).values(encerrada=True)).rowcount
    s.commit()
    return f"{n} sessões encerradas. Será preciso entrar de novo no aplicativo."


def main(argv: list[str]) -> None:
    from assessor.db import SessionLocal

    comando = argv[0] if argv else ""
    with SessionLocal() as s:
        if comando == "criar":
            print(criar(s))
        elif comando == "desbloquear":
            print(desbloquear(s))
        elif comando == "sair-de-tudo":
            print(sair_de_tudo(s))
        elif comando == "verificar-recuperacao":
            print(recuperacao.verificar(s))
        elif comando == "redefinir-senha":
            recuperacao.exigir_terminal()
            print(recuperacao.redefinir_senha(s))
        elif comando == "reinscrever-autenticador":
            recuperacao.exigir_terminal()
            print(recuperacao.reinscrever_autenticador(s))
        else:
            sys.exit("Use: criar | desbloquear | sair-de-tudo | verificar-recuperacao | redefinir-senha | reinscrever-autenticador")


if __name__ == "__main__":
    main(sys.argv[1:])
