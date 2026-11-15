# Contexto autorizado — primeira implementação

Entrega local em 05/11/2026, na branch `dev/python-3.14.10`, sobre `cea874f`.
Sem commit, migração, acesso a banco real, credenciais ou mudança no esquema.

## Limite desta entrega

O contexto e os controles de propriedade estão implementados para a identidade autenticada
e sessões do aplicativo. As tabelas pastorais continuam sem `tenant_id`. Não há RLS,
cadastro de tenants, atribuição de propriedade a registros antigos ou ativação de outros
pastores. Não considerar esta versão pronta para compartilhar dados pastorais entre usuários.

Antes das alterações, o diagnóstico confirmou projeto, branch e hook local. As pendências
anteriores eram `.gitignore`, `.vscode`, `AGENTS.md`, scripts e testes de proteção e documentos
de planejamento. Seus conteúdos foram preservados; não foi feito checkout, stage ou commit.

## Infraestrutura

`assessor/autorizacao.py` não depende de FastAPI, banco ou IA. Define:

- `ContextoAutorizado`: identidade positiva de usuário, permissões imutáveis e tenant UUID
  opcional, sem segredo, token, senha ou conteúdo pastoral.
- `exigir_usuario`: exige propriedade e a permissão específica de consulta/alteração.
- `exigir_tenant`: recusa tenant ausente, incompatível ou sem permissão; não há fallback.
- `AcessoNegado`: mensagem genérica que não revela existência ou proprietário de recurso.

O contexto é criado apenas por código confiável do servidor após autenticação. A classe
não é um token assinado: qualquer código Python confiável pode construí-la. Não aceitar
instâncias, usuário, tenant ou permissões declarados pelo cliente ou pela IA como autorização.
Não existe contexto global mutável, variável de ambiente de tenant ou concessão automática
de todas as permissões ao usuário atual.

## Integração com autenticação e sessões

`api/acesso.py` revalida o usuário ativo durante a validação de sessão e reconfirmação,
atualizando também objetos que já estejam no cache ORM. `contexto_da_sessao` exige esse
vínculo persistido; a verificação do token e dos prazos é feita antes por `sessao`.
Uma sessão encerrada ou usuário desativado não recebe contexto. Não há renovação de uso
para sessão recusada por desativação.

`consultar_sessao_autorizada` filtra no SQL simultaneamente por ID da sessão e pelo usuário
do contexto, em vez de carregar primeiro a sessão alheia. Recurso alheio e inexistente
retornam o mesmo resultado. `encerrar_sessao_autorizada` exige permissão de alteração e
usa a consulta filtrada; falha de autorização não faz commit nem encerra outra sessão.

`api/rotas.py` cria `IdentidadeAutenticada` a partir do token no cookie ou Bearer já utilizado
pelo aplicativo. A dependência `contexto_autorizado` disponibiliza a identidade ao servidor,
sem ler tenant ou usuário de query, corpo ou cabeçalhos livres. A saída usa a sessão do token,
não o ID recebido no corpo; continua disponível mesmo se houver ambiguidade de usuários.

O contexto emitido atualmente tem `tenant_id=None` e somente permissões de usuário. A política
de tenant é testada com UUIDs fictícios, mas nenhum token de produção passa a representar um
tenant inventado. Não se deve equiparar usuário, distrito e tenant para contornar a ausência
de coluna no banco.

## Compatibilidade e recusa preventiva

As consultas pastorais existentes ainda são globais. A dependência `sessao_valida` exige
exatamente um usuário ativo antes de autorizar essas rotas. Com um único usuário, respostas,
TOTP, auditoria e fluxos pastorais anteriores permanecem compatíveis. Com dois usuários
ativos, a API recusa o acesso legado com 403 em vez de compartilhar os dados.

Esse bloqueio é uma contenção temporária da API, não isolamento multi-tenant. O login continua
verificando credenciais como antes, e a CLI de criação não foi alterada: esta entrega não é
uma política permanente de cadastro exclusivo do proprietário. Desativar todos os usuários
menos outro também não comprova que esse outro é o dono original. Fixar essa identidade exige
etapa própria controlada; não escolhemos o primeiro registro nem consultamos usuários reais.
WhatsApp, CLI, agendador e consultas chamadas diretamente ainda precisam de adaptação.

Não há novos endpoints públicos. Os helpers não interceptam SQLAlchemy, SQL direto ou mutações
em objetos ORM por código que não os utilize. Não reutilizar uma Session ORM entre tenants
quando o esquema futuro for implementado.

## Testes isolados

Comando pelo guardião existente, em uma sessão sem variáveis de contexto/credenciais herdadas:

```zsh
/Library/Frameworks/Python.framework/Versions/3.13/bin/python3 -B /Users/Windows/Documents/Meu assessor/Projetos/meu-assessor/scripts/ma.py --ambiente testes testes protecao
```

O novo teste `tests/protecao/test_fundacao_autorizacao.py` chama o executor fixo
`scripts/testar-fundacao-autorizacao.py`. O executor valida repositório/branch, limpa variáveis
antes de importar a aplicação, usa `DATABASE_URL=sqlite://`, diretório de dados temporário,
desabilita plugins externos do pytest e recusa conexões de rede. Não modifica `scripts/ma.py`
nem usa Docker, Compose, `.env`, banco persistente ou Alembic. O executor não admite caminhos
ou comandos arbitrários. Os recursos temporários são exclusivamente os criados pela execução.

`app/tests/test_autorizacao.py` cria dois pastores e sessões inteiramente fictícios em SQLite
na memória, usando os modelos e funções reais. Verifica:

- consulta e encerramento apenas das próprias sessões, em ambos os sentidos;
- recusa mesmo com o objeto alheio previamente carregado no cache ORM;
- contexto ausente, falta de permissão de escrita, imutabilidade e identidades inválidas;
- política de tenant para leitura/escrita sem conceder tenant ao contexto legado;
- usuário desativado, sessão encerrada e expirada;
- dependência HTTP usando o token e ignorando IDs declarados pelo cliente;
- saída sem encerrar a sessão do outro pastor;
- recusa das consultas globais com dois usuários ativos e compatibilidade com um só.

Resultado local: **443 testes da aplicação aprovados**, seis integrações PostgreSQL puladas;
**24 testes do conjunto de proteção aprovados**, incluindo a ponte da regressão da aplicação.
Não somar a ponte novamente como se fosse outro conjunto de testes da aplicação.
O Python disponível no Mac é **3.13.17**. A execução Python 3.14.10/PostgreSQL em container não
foi repetida nesta entrega; não houve acesso ao daemon Docker ou elevação de permissão.

## Próximo passo

Definir o vínculo persistido do proprietário e a identidade de canal antes de propagar contexto
para WhatsApp e automações. Preparar expansão de esquema em etapa autorizada separadamente:
tenant, vínculo de usuário e propriedade dos registros; ensaiar migrações apenas em banco
descartável, com testes PostgreSQL e depois RLS. Manter a beta com um único usuário real.
Retirar a contenção por contagem somente quando o isolamento das consultas estiver comprovado.
