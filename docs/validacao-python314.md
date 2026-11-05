# Preparação para Python 3.14.10

Validação de desenvolvimento em 05/11/2026. Branch `dev/python-3.14.10`, criada a partir de
`a70b713a1a61731a36441a42e94635f6a99e4022`. A branch `fix/contencao-acesso-s1-s3` e a `main` foram preservadas.
Na preparação original não houve commit, publicação ou alteração de serviço ativo.

## Consolidação local em 05/11/2026

Na continuidade solicitada pelo proprietário, o diff e os arquivos novos foram revisados e o roteiro
`python3 scripts/validar-python314.py` foi repetido: build e `pip check` aprovados, **421 testes aprovados**
na suíte geral (seis integrações puladas) e **seis integrações PostgreSQL aprovadas** na execução específica.
Todos os recursos descartáveis criados pelo roteiro foram removidos. Nenhuma migração ou integração real
foi executada. A auditoria de dependências abaixo é a evidência da preparação anterior; não foi repetida
nesta consolidação. As alterações de ambiente e testes foram selecionadas para commit local separado do
plano técnico para 100 pastores; não houve push, merge ou deploy.

## Ambiente e dependências

CPython convencional 3.14.10, imagem oficial `python:3.14.10-slim`, Linux/ARM64. Não habilita JIT nem
free-threading. PostgreSQL 16.15 (`postgres:16-alpine`) nos testes descartáveis.

| Dependência direta | Antes | Candidata validada |
|---|---|---|
| FastAPI | 0.115.6 | 0.162.0 |
| SQLAlchemy | 2.0.36 | 2.0.54 |
| Psycopg + binário | 3.2.3 | 3.3.8 |
| cryptography | 44.0.0 | 50.0.2 |
| pdfplumber | 0.11.4 | 0.11.10 |
| fpdf2 | 2.7.9 | 2.8.8 |
| pytest | 8.3.4 | 9.0.3 |

Demais dependências diretas mantidas. O conjunto inclui Starlette 1.10.0, Pydantic 2.14.2 e
pdfminer.six 20260107. `requirements.txt` declara as dependências diretas; `requirements.lock` fixa também
as transitivas para Linux com hashes SHA-256, conferidos pelo Docker com `--require-hashes`.
O lock foi gerado com pip-tools 7.6.2 a partir do conjunto completo validado. Para uma atualização futura,
usar `pip-compile --generate-hashes --output-file=app/requirements.lock app/requirements.txt` em ambiente
limpo Python 3.14.10, revisar as versões resolvidas e repetir a validação.
Mudanças no arquivo direto exigem regenerar o lock em ambiente limpo Python 3.14.10
e repetir testes e auditoria; instalar só o arquivo direto não reproduz o ambiente homologado.

## Repetir a validação

Na raiz do repositório, com Python, Git e Docker disponíveis:

```powershell
python scripts/validar-python314.py
```

O roteiro:

1. Copia somente fontes de aplicação, testes, Alembic e arquivos de build para uma pasta temporária. Não envia
   `app/dados`, `.env`, credenciais, backups ou o restante do computador ao Docker.
2. Constrói uma imagem com o Dockerfile da branch e executa `pip check`.
3. Substitui explicitamente o comando de inicialização por `python -B tests/executar_isolado.py tests`,
   em container somente leitura, sem rede, sem privilégios e com escrita apenas em `/tmp`.
4. Cria rede Docker **interna** com nome único e PostgreSQL novo, sem portas publicadas. O banco reside em tmpfs.
   A autenticação `trust` é exclusiva desse banco fictício, inacessível pela rede do host e pela internet.
5. Executa `tests/integracao` com URL fixa de teste, aceita somente dentro do container. As tabelas são criadas
   por `Base.metadata.create_all`; nenhuma migração Alembic é executada. Cada teste reverte sua transação externa.
6. Remove somente o container, a rede e a referência de imagem criados por essa execução, inclusive em falhas.
   Não usa `prune`, não inicia o Compose e não altera serviços existentes.

O executor limpa variáveis herdadas antes de importar a aplicação; usa SQLite em memória como banco padrão,
credenciais fictícias geradas pelos testes e bloqueia conexões Python fora do PostgreSQL permitido. A rede
Docker interna também contém as conexões do driver nativo. Não montar o `.env` ou volumes de produção nos testes.

Na execução geral, os seis testes PostgreSQL são pulados por não existir uma URL de teste. Eles rodam na segunda
execução, com o banco descartável. Isso não é falta de execução da integração.

## Evidências

- Build da imagem da branch e instalação do conjunto fixado: aprovados.
- `pip check`: nenhum conflito declarado.
- Suíte geral: **421 aprovados**, seis integrações puladas nessa primeira execução. Inclui leitura, pela nova
  cryptography, de um token inteiramente fictício gerado com cryptography 44.0.0 e chave pública de teste.
- PostgreSQL descartável: **seis aprovados**. Cobrem restrição única, JSON e fuso, confirmação, login e expiração,
  autorização e auditoria de consulta individual, proteção do histórico e contribuição financeira fictícia cifrada.
- Nenhuma mudança no código funcional da aplicação ou nas correções S1, S2 e S3 foi necessária.

## Auditoria de dependências

Foi usado pip-audit 2.10.1, em ambiente de ferramentas separado, consultando a base pública do PyPI.
Somente nomes e versões de pacotes foram enviados, sem código, credenciais ou dados do pastor.

O conjunto inicial do experimento Python 3.14 (já com Psycopg e SQLAlchemy atualizados) apresentou 34 ocorrências,
19 identificadores distintos, em cinco pacotes: cryptography, fpdf2, pdfminer-six, pytest e Starlette.
O relatório contém aliases e repetições; esses números não equivalem a 34 vulnerabilidades independentes.
Esses achados motivaram as atualizações acima. Nenhum alerta foi suprimido.

O conjunto final teve **59 pacotes auditados e nenhuma vulnerabilidade conhecida reportada** na data da consulta.
Isso não comprova ausência de vulnerabilidades desconhecidas nem audita o sistema operacional da imagem.

Para repetir com pip-audit em ambiente de ferramentas separado, usando somente o lock:

```powershell
pip-audit -r app/requirements.lock --disable-pip --require-hashes
```

## Limites e próximos passos

- Não foram usadas APIs reais de IA, Google, Microsoft, Evolution ou n8n. Os testes utilizam substitutos locais.
- Esta execução validou Linux/ARM64; Linux/AMD64 deve ser homologado antes de escolher infraestrutura nessa arquitetura.
- Não houve teste de carga, migração ou restauração. A cadeia Alembic e suas reversões não foram homologadas nesta etapa.
- O Dockerfile mantém o comando original que executa migrações ao iniciar normalmente. O roteiro de testes o
  substitui; não usar `docker compose up` para reproduzir esta validação.
- A versão exata do Python está fixada, mas a tag Docker pode receber reconstruções. O digest de imagem deve
  ser registrado na homologação de implantação, junto com nova auditoria de sistema operacional.
- Os riscos fora de S1–S3, como tratamento das entradas/transcrições e retomada durável de mensagens, continuam
  fora do escopo desta atualização de ambiente.

## Reversão

Nenhum banco ou serviço real foi alterado; não há reversão de dados a executar. Antes de descartar trabalho,
preservar o diff **e os arquivos novos**, pois um patch Git comum não inclui arquivos ainda não rastreados.
Para voltar ao ambiente anterior, limpar ou guardar as alterações desta branch e selecionar
`fix/contencao-acesso-s1-s3`, que continua no commit de segurança `a70b713` e no ambiente Python 3.12 original.
Não trocar de branch com alterações pendentes esperando que o Git as mantenha isoladas: elas podem acompanhar a troca.
