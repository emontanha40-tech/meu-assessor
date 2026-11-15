# Segurança — Meu Assessor e Pastor One

Atualizado em 25/10/2026. Os dados de membros revelam convicção religiosa: **dado pessoal sensível** (LGPD,
art. 5º, II). As regras abaixo valem para o WhatsApp e para o aplicativo.

## Entradas

| Porta | Proteção |
|---|---|
| Webhook do WhatsApp (`/webhook/evolution`) | código secreto `X-Assessor-Token` (sem ele, 401); só o grupo `GRUPO_ID` é lido; outras conversas não são gravadas |
| API do aplicativo (`/api/v1`) | login com senha + código de 6 dígitos; cookie HttpOnly, SameSite=Strict, só em `/api`; **só leitura** |
| Portas 8000, 8080, 5678 | atendem só este computador (`127.0.0.1`); a rede local não alcança |

## Login do aplicativo

- **Senha:** só o hash `scrypt` com sal fica guardado (nunca a senha). Mínimo de 10 caracteres.
- **Código de 6 dígitos (TOTP):** padrão RFC 6238 (Google/Microsoft Authenticator); segredo cifrado com a
  `SECRET_KEY`; cada código vale uma vez só; aceita 30 s de diferença no relógio do celular.
- **Bloqueio:** 5 tentativas erradas bloqueiam por 15 minutos; a mensagem não diz se errou a senha ou o código.
- **Sessão:** só o hash do token fica no banco; expira com 2 horas sem uso ou 12 horas no total.
- **Dado restrito 🔒** (fidelidade, Escola Sabatina por pessoa, "quem reclassificar", detalhe de visita): exige o
  código de 6 dígitos confirmado nos últimos 10 minutos.
- **Quem cria o acesso é o pastor**, no terminal (a senha não aparece na tela e ninguém mais a vê):
  `docker compose exec app python -m assessor.api.usuario criar`. Também: `desbloquear` e `sair-de-tudo`.
- Quando houver HTTPS (celular ou servidor), ligar `APP_COOKIE_SEGURO=true` no `.env`.

### Recuperação de acesso (conta que já existe)

Não há "esqueci a senha" por tela, WhatsApp ou rota: só o dono, no terminal da máquina do backend (`docker exec -it`), e o MFA nunca é desativado.

| Situação | Comando (`python -m assessor.api.usuario …`) | Prova exigida |
|---|---|---|
| Ver se dá para recuperar (só lê) | `verificar-recuperacao` | — |
| Senha esquecida, autenticador em mãos | `redefinir-senha` | código atual do autenticador (preservado) |
| Aparelho do autenticador perdido, senha em mãos | `reinscrever-autenticador` | senha atual + código do aparelho NOVO |
| Senha E autenticador perdidos | **nenhum comando, de propósito** (anularia o MFA) | exige decisão do dono e desenvolvimento com verificação independente |

Em todos: cópia de segurança `assessor-*.sql.gz` de até 2 h, íntegra e contendo a conta (senão nada é alterado; o comando mostra como criar a cópia);
senha digitada oculta; frase de confirmação; 3 tentativas por execução e as mesmas travas do login (5 erros = 15 min); uma transação que muda só a
conta indicada, encerra as sessões dela (app e Voice) e grava a auditoria (canal `admin`, sem segredo). Google, Microsoft, Evolution e `SECRET_KEY`
não são tocados. Detalhes e testes: `app/assessor/api/recuperacao.py`, `app/tests/test_recuperacao_acesso.py`.

## Dados

- Segredos só no `.env` (fora do Git); dados em `app/dados/` e cópias do banco também fora do Git.
- Tokens do Google e da Microsoft, segredo do autenticador e detalhes sigilosos de visitas: cifrados (Fernet).
- Fidelidade: só a regularidade (meses), **nunca valores em dinheiro**.
- Dado individual: só da pessoa pedida, marcado com 🔒, fora do histórico enviado à IA externa e registrado na
  auditoria (`log_auditoria`, com o canal: `whatsapp` ou `app`). Logins do aplicativo também ficam na auditoria.
- Custo da IA: só números (modelo, tokens), nunca o conteúdo.
- Nenhum dado vai para serviços de terceiros além da OpenAI (só o necessário para entender o pedido; nada 🔒) e do
  Google (agenda e planilha do próprio pastor).

## O que nunca é feito

- Robô que entra no ACMS, Power BI, 7Mount, Minha ES ou Outlook com a senha do pastor.
- Envio de mensagem a terceiros sem o comando do pastor (felicitações só com "enviar").
- Ferramenta de pagamento ou transferência.

## Cópias e recuperação

Cópia diária do banco (30 dias) e conferência diária automática; restauração descrita no `README.md` e testada.
Antes de qualquer migração: cópia manual e teste da migração indo e voltando numa cópia do banco.
