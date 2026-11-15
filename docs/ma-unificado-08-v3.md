# MA-UNIFICADO-08 — unidade v3: composição reproduzível, validação bloqueada

13/11/2026. **NO-GO para preparação da implantação. Nenhuma implantação executada.**

## Estado encontrado

Preflight pelo ma.py, com inicialização mínima explícita da MATRIX-ENV-03:
diagnostico, validar, git identidade e git status retornaram 0.
Raiz física/Git `/Users/Windows/Documents/Meu assessor/Projetos/meu-assessor`, branch
`dev/python-3.14.10`, HEAD `da9bc30747ed62cc83717620f72b4d4d0afc5d3c`.
Árvore de colaboração: apenas o agente raiz. Isso não monitora todas as aplicações
ou possíveis editores externos.

Foram encontrados os checkpoints v2, patches base-producao e unidade-minima,
PRODUCAO-4-ARQUIVOS.sha256 e as admissões MATRIX-GUARD-04. A v3 anterior não continha
a correção TOTP e seu filtro deixava de fora seis arquivos da v2. As evidências
históricas do Claude não foram interpretadas como aprovação desta composição nova.
Nenhuma alteração pendente foi descartada ou atribuída a um autor sem prova.

Leitura do manifesto da v2 e dos seus 174 arquivos na unidade local existente:
**174/174 correspondentes**, sem alteração. Unidade v1, v2, backups, montador legado,
patches antigos, manifesto v2 e overrides anteriores permanecem intocados.

## Reconciliação da autenticação

Foi criado `seguranca-totp-v3.patch`, separado dos patches anteriores. Sua origem
foi conferida contra o acesso.py da composição protegida anterior: hash exatamente
igual ao arquivo de produção registrado. A comparação com o working tree confirmou
que a alteração de implementação se limita a:

- Importações SQLAlchemy: update e object_session.
- codigo_valido: consumo por UPDATE condicional, validação de uma linha afetada
  e expiração do campo ORM; commit/rollback continuam a cargo do chamador.
- Teste antigo de replay: reutilização do payload fixo, em vez de recalcular TOTP.
- Inclusão dos cinco testes sintéticos de consumo da MATRIX-GUARD-05.

O arquivo final acesso.py tem os mesmos bytes da versão corrigida e testada na
MATRIX-GUARD-05. Uma validação final obrigatória impede a montagem de substituí-lo
pela implementação antiga. Os outros três arquivos de produção permanecem idênticos.

| Arquivo | Hash final SHA-256 |
|---|---|
| app/assessor/api/acesso.py | 57a0c62423b7e12468e4bbc9ec7279df9878e70f6774d16d5fafac03a039330b |
| app/assessor/autorizacao.py | 28826ea519ff176c4f45e110cee0e88cab98e1a6fd97cbda08bf2ff30322890e |
| app/assessor/confirmacoes.py | 471a9fce426d6ef63294a263ee6f2851f536e16243aaaa2cd4fe6a2b6513fab2 |
| app/assessor/seguranca.py | a18bdf6599e3aae14cd52e7e87001706ac2d74413c8e621365889e95c7d3e9ec |

O hash histórico de acesso.py continua registrado, sem alteração, em
PRODUCAO-4-ARQUIVOS.sha256. Ele é exigido antes da aplicação da exceção de segurança.
Não foi alterado um hash histórico para fazer uma versão diferente parecer igual.

## Montagem e contratos

Interface oficial: `ma.py --ambiente testes unidade-v3 ACAO`.
Mantém validação de contexto, hook obrigatório, gramática fechada e ausência de
parâmetros livres de fonte/destino/comando. Git é lido somente pelo ma.py.

Ordem da v3: cea874f → base-producao.patch → quatro hashes históricos →
unidade-minima.patch → quatro hashes históricos → seguranca-totp-v3.patch →
três hashes preservados e acesso.py seguro → validacao-v3.patch → manifesto fixo.

Rollback usa a mesma sequência, omitindo somente unidade-minima.patch e selecionando
seu teste específico. Portanto, **o rollback mantém a correção de autenticação**,
mas retira a rota unificada e a conversa por sessão. Voltar ao rollback legado
cea874f não equivale a esse rollback e reintroduziria o consumo TOTP antigo.

O montador protegido agora inclui também seis arquivos fixos antes omitidos:
.dockerignore, Dockerfile, alembic/versions/.gitkeep, assessor/web/icone.svg,
assessor/web/manifest.webmanifest e requirements.lock, todos sob app/.
Não se abre caminho livre para extensões ou arquivos arbitrários.

`montar` e `rollback` materializam artefatos em diretórios novos e exclusivos sob
/private/tmp; não sobrescrevem unidades anteriores. Cada artefato contém MANIFESTO.json
e ORIGEM.json com ordem e hashes dos patches. `conferir` reconstrói em temporário e
confere também o manifesto de referência fixado. Metadados adulterados são recusados.

`testes` seleciona a suíte da cópia v3. A ação adicional fechada `testes-rollback`
seleciona a composição de rollback e sua suíte. Ambas exigem o mesmo sandbox nativo,
sem fallback. A classificação sanitizada dos erros publica somente códigos constantes,
retorno do filho e IDs públicos de testes, nunca stdout/stderr ou valores de fixtures.

## Manifestos e artefatos

| Composição | Arquivos | SHA-256 do manifesto JSON canônico |
|---|---|---|
| v3 | 177 | f83e1a8f88b35d408dc7f043fedd20f4ba2054bac02a666872ab3612045aa6b8 |
| rollback v3 | 175 | 56ac4ca99b3a3160cf99d3b5b04e15681a5c5ac20fdd78b1c237cb8fa9489c54 |

Referências novas no repositório: implantacao/unificado-min/MANIFESTO.v3.json e
MANIFESTO.rollback-v3.json. Os próprios hashes desses arquivos estão fixados no
contrato. Adulteração de fontes, manifesto ou inventário interrompe a montagem.

SHA-256 dos patches novos:

```text
e8ae9eec589822bbb2e4a9992374b26b07deb536093daa00e7f57533b969d8d9  seguranca-totp-v3.patch
9fe21a4c12cc3358101b107ea6017fd3d44083c8e60d1ab9bfa23907ae5e04df  validacao-v3.patch
```

Montagem e conferência pelo executor, código 0. Duas montagens independentes de
cada composição conferiram com os mesmos hashes. Artefatos finais preservados:

- /private/tmp/ma-v3-artefato-c4yikbas — v3.
- /private/tmp/ma-v3-artefato-u63nfcep — rollback corrigido.

São artefatos locais de revisão, não publicação em /app ou instalação permanente.
Diretórios temporários podem ser removidos futuramente pelo sistema; as entradas
fixadas e manifestos no repositório permitem reproduzi-los pelo executor.

## Testes e bloqueios

| Verificação | Resultado |
|---|---|
| Suíte protegida intermediária | 114 aprovados, código 0, 24,717 s |
| Suíte protegida final | 116 aprovados, código 0, 24,479 s |
| Ponte da aplicação na suíte final | 530 aprovados, 19 ignorados, 11,58 s |
| Montar, rollback e conferir contra as referências fixas | código 0 |
| unidade-v3 testes | código 2; filho -6; E06_INDETERMINADO; nenhum teste falho identificado |
| unidade-v3 testes-rollback | código 2; filho -6; E06_INDETERMINADO; nenhum teste falho identificado |
| unidade-v3 dry-run | código 2; filho -6; E06_INDETERMINADO; nenhum teste falho identificado |

A tentativa inicial de testes fornecia apenas V3_ISOLADO. Foi acrescentado
diagnóstico sanitizado e repetida uma vez a ação para obter a classificação acima,
sem mudar o perfil ou reduzir isolamento. A causa do sinal -6 não foi comprovada.
Não houve execução alternativa fora do sandbox, mudança do socket ou acesso ao
daemon operacional após a recusa.

Os 116 testes incluem as recusas anteriores, as sete ações fechadas, a exceção
única de acesso.py, adulteração de manifestos, inventário e metadados, rollback
e sandbox sem fallback. Os testes de subprocessos dessa camada são simulados.
As contagens das pontes não devem ser somadas novamente como testes internos.

A suíte geral testa o working tree, não substitui a execução da suíte da composição
fixa. Por isso, **não se declara equivalência WhatsApp × Voice validada nesta v3**.
O patch de validação inclui testes para consultas locais nos dois canais, contexto
de somente leitura sem elevação pelo payload, usuário inativo, saúde ASGI e ausência
de criação automática de IA paga. Inclui ainda o teste de saúde e ausência da rota
no rollback. Esses novos testes da composição ficaram pendentes por causa do bloqueio.

O ensaio planejado usa ASGI local e banco sintético, sem iniciar serviços reais;
não equivaleria à homologação da imagem operacional. Nenhum ensaio de subida/saúde
da composição ou rollback foi aprovado nesta missão.

O dry-run admitido é sintético e usa projeto/socket exclusivos. Ele não consulta o
estado de meu-assessor-app-1. Como terminou bloqueado, não há plano aprovado nem
prova de que somente o container operacional seria recriado. Mesmo um resultado
sintético positivo não substituiria uma verificação fiel do plano de atualização.

Nenhuma chave paga foi fornecida aos ensaios; os testes gerais usam clientes falsos.
Não se habilitou maUnificado ou IA paga. Não se promete ausência de chamadas futuras
por configurações ou rotinas reais que não foram acessadas nesta missão.

## Arquivos criados e modificados

Modificados: scripts/ma.py, scripts/protecao/unidade_v3.py,
tests/protecao/test_unidade_v3.py.

Criados sob implantacao/unificado-min/: seguranca-totp-v3.patch,
validacao-v3.patch, MANIFESTO.v3.json, MANIFESTO.rollback-v3.json,
testes-v3/integracao.py e testes-v3/rollback.py. Criado também este relatório.
Os patches são as entradas autoritativas; os arquivos-fonte dos testes servem para
revisão e alterações neles não entram silenciosamente na montagem fixada.

## Decisão e próximo passo

Composição reproduzível e hashes: aprovados. Segurança integrada nos bytes:
aprovada. Testes funcionais da composição, subida, rollback e plano de recriação:
**pendentes/bloqueados**. Assim, os critérios D, E e F da missão não estão cumpridos.

**NO-GO para preparação da implantação.** Diagnosticar o sinal -6 no processo
protegido, mantendo o sandbox e sem fallback; depois executar e aprovar as duas
suítes de composição e os ensaios ASGI. Para o requisito de recriação exclusiva do
app, preparar uma validação fiel e isolada da composição, sem usar o daemon ou os
dados reais. Não alterar os overrides antigos para apontar a esta unidade ainda
não homologada. Nada foi reiniciado, implantado ou enviado ao remoto.
