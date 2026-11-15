# Revisão de consolidação — contexto autorizado

Data: 05/11/2026. Branch `dev/python-3.14.10`, base `cea874f`.
Resultado: testes aprovados para a fundação atual. Nenhum commit realizado.

## Inventário e privacidade

Foram revisados os 20 arquivos pendentes no início da etapa, incluindo arquivos novos,
as alterações de autenticação, testes, guardião, instalador, hook, configurações VS Code e
documentos. Nenhum arquivo estava preparado no índice. A revisão combinou leitura dos
arquivos, busca de padrões de credenciais/identificadores e validação de sintaxe Python/JSON.

Não foram encontrados segredos reais, dados pastorais, nomes de membros ou conteúdo
confidencial entre esses arquivos. As senhas, tokens gerados e identidades dos testes são
fictícios; o endereço de teste usa domínio `.invalid`. Caminhos absolutos identificam esta
instalação local, mas não são credenciais. Não se trata de garantia contra todos os formatos
possíveis de segredo nem auditoria completa do histórico Git.

Confirmada a exclusão de `.env`, `app/dados/`, diretórios de credenciais e `.ma/` do conjunto
versionável. Não foi necessário ler os arquivos excluídos. Impressões SHA-256 dos arquivos
pendentes foram registradas antes do trabalho e conferidas depois: nenhum dos 20 conteúdos
preexistentes foi alterado. Não houve checkout, stage, descarte ou sobrescrita.

## Alterações desta etapa

Adicionado `app/tests/integracao/test_autorizacao_postgres.py`, com dez casos usando a
fixture PostgreSQL descartável já existente. Adicionado este relatório. Nenhuma alteração
no código funcional, modelos, dependências, migrações, credenciais ou `.env` foi necessária.

Os novos casos verificam:

- leitura das próprias sessões e recusa de sessões alheias, nos dois sentidos;
- encerramento da própria sessão sem modificar a do outro pastor, nos dois sentidos;
- contexto ausente, falta de permissão e ausência de tenant inventado;
- revalidação de usuário desativado, incluindo estado persistido diferente do cache ORM;
- bloqueio de consultas pastorais globais com dois usuários ativos, nos dois sentidos;
- fluxo de usuário único: login por senha/TOTP, cookie, identificação, consulta, reconfirmação e saída;
- saída HTTP que ignora IDs de outro usuário fornecidos no corpo.

Somente nomes e valores explicitamente fictícios foram utilizados. Nenhuma conta real foi
consultada ou ativada. A compatibilidade do proprietário foi verificada pelo contrato do
fluxo individual com dados fictícios, não por login no ambiente real.

## Execuções e evidências

Comandos protegidos usados, a partir da raiz física, em ambiente sem credenciais herdadas:

```zsh
python3 -B scripts/ma.py --ambiente testes testes protecao
python3 -B scripts/ma.py --ambiente testes testes python314
```

O sandbox inicialmente recusou o socket Docker antes do build. A elevação foi feita apenas
depois da autorização específica do proprietário para a validação isolada, mantendo o
mesmo guardião e roteiro. Não foi alterado o sandbox ou qualquer configuração global.

| Verificação | Resultado |
|---|---|
| Python 3.13.17 local, SQLite em memória, rede bloqueada | 443 aprovados; 16 integrações puladas |
| Proteções locais, incluindo ponte da regressão | 24 aprovados |
| Build Linux/ARM64, Python 3.14.10, dependências com hashes | Aprovado |
| `pip check` no container | Sem conflitos declarados |
| Suíte geral Python 3.14.10, sem rede | 443 aprovados; 16 integrações puladas |
| PostgreSQL 16 descartável, Python 3.14.10 | 16 aprovados, incluindo dez casos novos |
| Sintaxe Python/JSON/shell e verificação de espaços Git | Aprovadas |

As integrações puladas na suíte geral foram executadas na segunda fase com PostgreSQL.
São **459 casos da aplicação aprovados nas duas fases Python 3.14**, não uma soma dos
resultados repetidos em Python 3.13. O teste-ponte das proteções também não deve ser contado
como outra suíte independente da aplicação.

O roteiro montou somente fontes, testes e configuração de build em contexto temporário.
Containers de teste sem privilégios, somente leitura, sem rede externa na fase geral;
PostgreSQL em rede interna, sem portas publicadas ou volumes persistentes. As tabelas são
criadas apenas no banco descartável via metadata; Alembic não é executado. A transação
externa de cada caso reverte inclusive commits chamados pela aplicação.

Execução Docker: `assessor-validacao-ee7c420abb11`. Container PostgreSQL, rede interna e
referência de imagem dessa execução foram removidos pelo roteiro, com conclusão exit 0.
Não houve uso do Compose pastoral, APIs de IA reais, Google, Microsoft, Evolution ou n8n.
O aviso de builder legado do cliente Docker não causou falha nem motivou instalação global.

## Riscos residuais

- A autorização comprovada limita sessões e identidade; os dados pastorais ainda não têm
  `tenant_id` ou RLS. Não habilitar outro pastor real.
- A contenção da API por um usuário ativo não fixa a identidade permanente do proprietário
  nem impede criação pela CLI. WhatsApp e automações ainda exigem adaptação.
- Estes testes não homologam concorrência de TOTP, carga de 100 pastores, migrações,
  restauração ou todos os cenários de conexão reciclada. Não usam papel PostgreSQL com RLS.
- A arquitetura de imagem validada é ARM64; outra arquitetura precisa de homologação própria.
- Instalação com hashes e `pip check` não substituem auditoria atual de vulnerabilidades.
- O Dockerfile de operação continua executando migrações no startup padrão; o roteiro de
  validação substitui o entrypoint e não pode ser confundido com autorização para iniciar produção.
- Hooks e comandos protegidos continuam sendo controles locais contornáveis.

## Próximo ciclo seguro proposto

Ampliar os testes de contrato da identidade e do ciclo de sessão: token malformado, sessão
encerrada/expirada por HTTP, ausência de usuário persistido e repetição de saída; reexecutar
os mesmos cenários em SQLite e PostgreSQL descartável e revisar respostas para não expor
identificadores alheios. Fazer apenas correções pequenas demonstradas por esses testes.

Esse ciclo pode usar código e dados fictícios sem alterar esquema, ativar usuários reais,
ler credenciais ou publicar mudanças. O acesso ao Docker continua sujeito às permissões
da sessão; qualquer nova elevação exige autorização específica pelas regras do projeto.
Vínculo persistido de tenant/proprietário, políticas RLS e alteração estrutural do banco
permanecem uma etapa posterior, com aprovação própria antes da implementação.
