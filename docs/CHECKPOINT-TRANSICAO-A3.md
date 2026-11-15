# CHECKPOINT DE TRANSIÇÃO — A3 (MA-UNIFICADO-15, parcial) — 13/11/2026

Sem segredos, credenciais ou dados pastorais. **MA-UNIFICADO-15 NÃO está concluída:** a verificação de estabilidade posterior a 22h40 ficou PENDENTE
(a espera programada foi interrompida pelo proprietário; nenhum `sleep` adicional foi executado). Nada foi alterado em produção, nenhum commit, push,
deploy ou migração foi feito, `maUnificado` segue DESLIGADO e A3 NÃO foi autorizada nem iniciada. Este registro não contém testes novos.

## 1. Trabalho concluído (evidências coletadas entre 22:07 e 22:09)
- **Guardião (22:07):** `diagnostico`, `validar` e `git verificar` = 0; HEAD `da9bc30747ed…`; branch `dev/python-3.14.10`; `git status` = 92 entradas
  (27 modificadas pelo proprietário + 65 não rastreadas), sem alteração nossa em arquivos de código além dos já registrados.
- **Estado da v3 às 22:07:** `meu-assessor-app-1` `running`, `RestartCount` 0, início 22:02:41 (UTC 01:02:41), `/health` 200, `/api/v1/assistente` sem credencial = 401.
  Esse é o último estado medido; NÃO há medição posterior.
- **Origem exata da v3 implantada:** base = commit `cea874f` ("Consolida Python 3.14.10…", pai direto do HEAD `da9bc30`, ou seja, alcançável na história) +
  4 patches fixados por hash em `implantacao/unificado-min/` (`base-producao`, `unidade-minima`, `seguranca-totp-v3`, `validacao-v3`), materializados por
  `ma.py --ambiente testes unidade-v3` (`scripts/protecao/unidade_v3.py`). Pacote em `~/meu-assessor-implantacao/unificado-v3/` (177 arquivos + `MANIFESTO.json` +
  `ORIGEM.json`) e rollback em `~/meu-assessor-rollback/rollback-v3/` (175). Manifestos de referência no repositório: `MANIFESTO.v3.json` (`f83e1a8f88b35d40…`) e
  `MANIFESTO.rollback-v3.json` (`56ac4ca99b3a3160…`). Diferença v3×rollback: só a rota/`conversas.py`, `test_assistente_unificado.py`, `test_v3_integracao.py` (v3) e `test_v3_rollback.py` (rollback).
- **Comparação dos 177 arquivos da v3 com a branch (somente leitura, via `ma git status/diff` + hash de blob):**

| Situação | Qtde | Observação |
|---|---|---|
| Idênticos ao HEAD (árvore limpa) | 147 | já versionados |
| Idênticos ao HEAD; o trabalho do proprietário os modificou depois | 19 | a v3 == HEAD; a árvore atual avançou (ex.: `main.py`, `processamento.py`, `cerebro.py`, `config.py`) |
| Idênticos ao trabalho NÃO commitado | 3 + 3 | modificados: `api/acesso.py` (TOTP atômico), `confirmacoes.py`, `seguranca.py`; não rastreados: `api/conversas.py`, `autorizacao.py`, `tests/test_totp_consumo.py` |
| Diferem do HEAD E da árvore atual | 3 | `agentes/coordenador.py`, `api/rotas.py`, `tests/test_api.py` (conteúdo próprio da v3: perfil somente leitura e rota `/assistente`) |
| Só reconstruíveis pelos patches | 2 | `tests/test_assistente_unificado.py` (difere do arquivo não rastreado atual) e `tests/test_v3_integracao.py` (gerado pelo patch; ausente na árvore) |

## 2. Pendências de rastreabilidade Git (nada executado)
- **Risco central:** a v3 em produção NÃO é reproduzível só pela branch. Os 3 arquivos que diferem de HEAD e da árvore atual e os 2 de teste só existem no pacote externo
  e nos patches; os patches, manifestos, overrides, scripts e documentos desta frente estão todos NÃO rastreados.
- **Proposta de commit local isolado (NÃO executada; só o proprietário decide e executa; sem push):** conjunto A de 41 arquivos (≈388 KB), sem tocar nas 27 modificações do proprietário:
  `implantacao/unificado-min/**` (patches, manifestos, `LEIA-ME.md`, `testes-v3/`); `docker-compose.unificado-v3.yml`; `docker-compose.rollback-v3.yml`;
  `scripts/validar-imagem-producao.py`; `scripts/validar-montagens-v3.py`; `scripts/protecao/unidade_v3.py`; `tests/protecao/test_unidade_v3.py`;
  `docs/procedimento-atualizacao-backend-unificado.md`; `docs/ma-unificado-08…10-*-v3.md`; `docs/CHECKPOINT-MA-UNIFICADO-10/11/13.md`; `docs/CHECKPOINT-TRANSICAO-A3.md`;
  `docs/matrix-guard-05.md`; `docs/meu-assessor-unificado-fase1.md`; `docs/matrix-env-03-validacao.md`; `scripts/montar-unidade-minima.py`.
  `scripts/ma.py` e `scripts/protecao/politica.json` aparecem na lista de varredura porque a montagem da v3 passa por eles, mas o Guardião inteiro (`ma.py`, `scripts/protecao/`,
  `tests/protecao/`, `AGENTS.md`, `.vscode/`, `.github/`) merece um commit SEPARADO, por decisão do proprietário.
- **Fora do commit proposto:** os arquivos históricos `docker-compose.unificado.yml` (v2, sem a correção TOTP) e `docker-compose.rollback.yml` (legado, reintroduz o TOTP antigo);
  `.ma/` (cadastro local); `app/dados` e backups; e os arquivos de código modificados pelo proprietário (`app/assessor/**`, `app/tests/**`, `README.md`, `docs/SEGURANCA.md`).
- Decisão aberta: commitar também as versões atuais de `acesso.py`, `confirmacoes.py`, `seguranca.py`, `conversas.py`, `autorizacao.py` e `test_totp_consumo.py`. Elas são idênticas à v3, mas
  dependem de outras edições ainda não commitadas (ex.: `rotas.py`, `main.py`); sem os patches, a v3 não se reconstrói só com elas.
- **Varredura de dados sensíveis (41 arquivos candidatos, leitura somente, sem imprimir valores):** nenhuma chave `sk-`, AWS, bloco PEM, JWT, atribuição de segredo ou CPF.
  Os acertos de e-mail eram decoradores (`@pytest`, `@router`, `@pytest.mark`) e os de telefone eram trechos de hash/carimbo de tempo: falsos positivos. Resultado: nenhum dado sensível encontrado.
  Revisar de novo imediatamente antes de qualquer commit real (a lista pode mudar).

## 3. Estabilidade da v3 — PENDENTE
- **NÃO comprovada:** não há evidência posterior a 22h40 de `/health`, `RestartCount`, erros no log, nem de mensagem nova chegando ao webhook após a reconexão automática do Evolution
  (pareado às 21:50:16; próxima reconexão estimada ~22:40). A verificação foi interrompida; nenhuma conclusão sobre estabilidade pós-reconexão deve ser tirada daqui.
- Para fechar: depois de 22:40, ler `meu-assessor-app-1` (RestartCount, StartedAt, erros), `/health`, `/assistente` sem credencial (401), os 10 outros containers contra a linha de base,
  e confirmar 1 mensagem nova do grupo → Evolution → webhook 200 → resposta (pedir ao proprietário uma mensagem nova; sem respostas a mensagens antigas).

## 4. Preparação A3 (plano; NÃO autorizada)
- Mecanismo do Voice (lido no código, sem alterar): o MatrixVoice abre uma janela de login (usuário, senha, código TOTP de 6 dígitos), faz `POST /api/v1/entrar` em `http://127.0.0.1:8000`
  (somente loopback), guarda o token só em memória e consulta `POST /api/v1/assistente` com `Authorization: Bearer`; dado restrito exige `/api/v1/confirmar` (válido 10 min). A preferência
  `maUnificado` é lida pela ponte Python (`matrix-voice-bridge-21D17/run_stdio.py`) no plist `br.matrix.meuassessor.voice`; não exige recompilar o app. Reversão: `maUnificado` = false e reabrir o Voice (não toca o backend).
- Rota autenticada NÃO foi verificada por nós (sem mecanismo autorizado de credencial no Guardião; só o proprietário digita as credenciais).
- Pré-requisitos A3: estabilidade pós-22h40 comprovada; autorização expressa do proprietário; proprietário presente com iPhone e MacBook (microfone, reconhecimento de fala, Keychain, Python e Ollama já presentes);
  pares de perguntas equivalentes WhatsApp × Voice (poucas, por causa do teto de IA de US$ 25/mês); testes de borda (sem login, dado restrito sem código, pedido de ação recusado, mensagem antiga sem resposta).
- Riscos: TOTP é de uso único (aguardar o próximo código entre login e confirmação); 5 erros bloqueiam o acesso por 15 min; agenda no Voice segue caminho local (não equivalente por desenho);
  equivalência WhatsApp × Voice só testada com dados sintéticos; backup do banco `assessor` das 21:08 deixa de ser "recente" às 23:08 e a restauração nunca foi testada; nada commitado.

## 5. Verificação final de estabilidade (22:53, somente leitura, autorizada) — MA-UNIFICADO-16
- **Reconexão COMPROVADA:** o log do Evolution registra "Baileys version … CONNECTED TO WHATSAPP" às **22:50:02** (1 ocorrência desde 22:00) e a instância ficou `open` com
  `updatedAt` 22:50:04. Entre o pareamento (21:50) e 22:50 não houve outra reconexão; a de 22:50 é a primeira comprovada após o novo QR. (Conexão `open` isolada não foi usada como prova.)
- **Mensagens novas após a reconexão:** recebidas às 22:50:45 e 22:51:06 (e outras às 22:44–22:49); 2 `POST /webhook/evolution` 200 desde 22:50:00 (5 desde 22:41), 0 respostas diferentes de 200.
  Nenhuma resposta do assessor a mensagem histórica (0 linhas `webhook: respondido` desde 22:41; as únicas 2 respostas do dia foram aos `status` do proprietário às 22:03/22:04).
  Observação: não houve um novo `status` do proprietário depois da reconexão; o fluxo "mensagem no grupo → resposta" só foi provado às 22:03–22:04. Mensagens recebidas depois são de outros chats.
- **v3:** `running`, `RestartCount` 0, início 22:02:41 (inalterado), `/health` 200, `/assistente` sem credencial = 401, 0 erros no log desde 22:41; os 10 outros containers idênticos à linha de base.
- **Decisão:** **GO TÉCNICO para A3** (estabilidade comprovada por ~50 min de v3 incluindo a reconexão do Evolution). **A3 continua NÃO autorizada:** exige autorização expressa do proprietário, presença com iPhone e
  MacBook e a decisão sobre o versionamento (seção 2: commit do Guardião antes/junto, depois o conjunto A de ~40 arquivos). Antes de A3, recomenda-se um novo `status` no grupo (confirma resposta pós-reconexão).
  `maUnificado` DESLIGADO; Voice não ativado; nenhum commit; nenhuma alteração de produção.
