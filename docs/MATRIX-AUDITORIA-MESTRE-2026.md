# MATRIX-AUDITORIA-MESTRE-2026 — Auditoria integral do Meu Assessor/MATRIX (PLAN, somente leitura)

Data: 14/11/2026. Fontes: código, logs, Git, Docker e documentos de `~/Developer/dev-manager` e
`~/Documents/Meu assessor/Projetos/meu-assessor` (+ `Pastor-One`, referenciado). Nada foi alterado.
Escala: PLANEJADA · IMPLEMENTADA · TESTADA (máquina) · INTEGRADA (ligada e usada) · HOMOLOGADA (teste humano registrado) · IMPLANTADA.
"Atual" = conferido hoje; "histórico" = só declarado em documento antigo.

## Context
O pastor pediu um diagnóstico independente e verificável de tudo o que existe, antes de decidir e construir. Motivação:
o Voice "responde, mas não executa" no Mac. Resultado esperado: saber o que temos, o que funciona, o que falta testar,
conectar e construir, e qual é a menor missão BUILD que gera avanço real.

---

## 1. Resumo executivo

- **Temos muito código e pouca homologação.** Nenhum relatório traz homologação humana registrada como fato; vários se
  autodeclaram "homologados" (ex.: `matrix-core-bridge-21D02/ENTREGA_FINAL.md:136`, `RELATORIO_FIX21.md:75`) sem teste humano.
- **Funciona hoje (uso real nos logs):** ouvir "Meu Assessor", abrir 7 apps e sites, pesquisar e tocar no YouTube, ler
  agenda, dados do Meu Assessor via backend v3, projetos e Mentalista.
- **Não funcionava até hoje à tarde:** pausar/rolar/tela cheia, por erro de liberação da sessão (`mac.controlar` fora de
  `CoreLink.sessionTools`). Corrigido e testado por máquina; **reteste humano NÃO VERIFICADO** (nenhuma sessão aberta
  após o build das 13:16).
- **Por que ainda não opera o Mac universalmente:** porque **não existe código** para clicar em qualquer app, digitar,
  apagar, rolar fora do YouTube, ler a janela ativa ou capturar a tela. Só o YouTube no Chrome tem percurso de Acessibilidade.
- **Produção:** a v3 unificada está **implantada no Docker local** (`meu-assessor-app-1`, compose `docker-compose.yml` +
  `docker-compose.unificado-v3.yml`), mas **não é reproduzível pela branch** (pacote externo + 94 arquivos sem commit).
- **AWS e Cloudflare:** só planejados. Nenhuma infraestrutura remota encontrada.
- **Maior risco operacional:** 390 arquivos sem commit no dev-manager (todo o Voice) e 94 no meu-assessor.

## 2. Inventário dos módulos

| Módulo | Caminho | Função real | Como inicia | Ligado ao Voice | Estado |
|---|---|---|---|---|---|
| MatrixVoice (app) | `dev-manager/matrix-core-bridge-21D02/matrix_voice.swift` | microfone, "Meu Assessor", fala, ações no Mac, Guardião local (`enum Guardian`:170) | `MatrixVoice.app` (build `build_matrix_voice.sh`) | é o Voice | INTEGRADA, usada diariamente |
| Ponte 8767 (cérebro reserva) | `matrix-core-bridge-21D02/bridge.py`, `matrix_core.py`, `mentalista.py` | cérebro antigo + Mentalista | processo Python na porta 8767 | reserva (cai nela se mmcore falhar) | INTEGRADA (reserva) |
| VoiceBridge | `matrix-voice-bridge-21D17/mmbridge/` (`bridge.py`, `compose.py`, `controle.py`, `tarefas.py`, `project_tools.py`, `recursos.py`, `knowledge_index.py`) | liga app ↔ núcleo; turnos, tarefas, projetos | `run_stdio.py --general-agent` (aberto pelo app) | sim (`cerebro = mmcore`) | INTEGRADA; 882 testes OK hoje |
| mmcore (núcleo) | `matrix-multimodal-core-21D11/mmcore/` (38 módulos) | orquestrador, autorização, memória, ferramentas, coordenador | importado pela VoiceBridge | sim | INTEGRADA; 353 testes OK hoje |
| Coordenador (AgentReasoner) | `mmcore/agent.py` | regras fixas (`preroute`) → ranqueador → planejador → conversa | dentro do mmcore | sim (modo agente geral) | INTEGRADA |
| Ferramentas do Mac | `mmcore/tools_mac.py` + Swift `MacActions`/`MacPolicy`/`ChromeYouTube` | abrir, consultar, controlar YouTube | — | sim | INTEGRADA parcial |
| Dados do Meu Assessor | `mmcore/tools_backend.py`, `ma_gateway.py` → `POST /api/v1/assistente` | mesmo cérebro do WhatsApp | login + TOTP no app | sim | INTEGRADA; 11 consultas no log |
| Backend v3 | `meu-assessor/app/assessor/` (45 rotas `/api/v1`) | WhatsApp, dados, IA, automações | Docker `meu-assessor-app-1` | sim (API) | IMPLANTADA (local) |
| Guardião do repositório | `meu-assessor/scripts/ma.py` | ambiente limpo, branch, hook, operações fechadas | manual | não | IMPLEMENTADA, usada |
| Guardian Matrix v2 + orquestradores | `dev-manager/guardian-matrix-v2.mjs`, `mission-orchestrator-v1.mjs`, `autonomous-orchestrator.mjs`, `qwen-planner-fase15.mjs` | missões do DEV Control Center | `npm run menu` (`unified-menu.mjs`) | **não** | IMPLEMENTADA, isolada |
| Controle de acesso | `matrix-rca-21D23/` | decisões de acesso determinísticas | biblioteca | referência | TESTADA |
| HoloVision MVP | `matrix-holovision-mvp/` (`HoloTimeline*.swift`) | linha do tempo visual | `run_tests.sh` | **não** (fora do build) | TESTADA isolada |
| Captura de tela | `matrix-screen-21C40/`, `voice-prototype-21D03-SCREEN/` | ScreenCaptureKit | protótipo | **não** | IMPLEMENTADA isolada |
| Visão | `mmcore/vision.py`, `consent.py` | filtro de privacidade, resumo de quadros | — | não | TESTADA com quadros sintéticos |
| Migration Hub | `matrix-migration-hub-21D40/` | importar conversas ChatGPT/Claude | testes | não | TESTADA sintética |
| Programa 21D40 | `programa-21D40/` | ranqueador, planejador, recuperação | — | parte no mmcore | TESTADA ("Nada homologado") |
| Pastor One | `Projetos/Pastor-One/` | app visual (PWA), `/conexao/` para a API | `npm run dev` (4180); demo em Docker `pastorone-demo-*` | não | IMPLEMENTADA; só dados fictícios |
| Protótipos antigos | 19 `voice-prototype-*`, `voice-activation-*`, cópias `*_backup_*` | histórico | — | não | arquivo morto |
| IA local | Ollama (11434): `qwen2.5-coder:7b`, `qwen3:4b/8b`, `qwen3-lab-8k`; `llama-server` | conversa e planejador | serviço | sim (conversa) | INTEGRADA |
| Nuvem (Claude/OpenAI) | `mmcore/cloud_chat.py`, `brain.py`, `pricing.py` | raciocínio difícil com teto | `defaults nuvem` | **desligada** (`nuvem = off`) | TESTADA, desligada |

## 3–5. Construído, testado, integrado e homologado (matriz com evidências)

| Capacidade | Estado | Evidência (atual salvo nota) |
|---|---|---|
| Escuta + "Meu Assessor" + janela 8 s | INTEGRADA, não homologada | `matrix_voice.log` (turnos "ativação válida"; falas descartadas); `[STT] reconhecimento: no próprio Mac` |
| Abrir app (7 da lista) / site | INTEGRADA, não homologada | auditoria `matrix_voice_mac_audit.jsonl`: `aberto_confirmado`, `ja_aberto_confirmado` (14/11) |
| Abrir app fora da lista com "sim" | TESTADA (simulação da pilha inteira hoje) | simulação: "abra o Spotify" → pergunta → "sim" → `abrir_app` |
| Pesquisar e tocar no YouTube | INTEGRADA (uso real) | auditoria `buscar_tocar → ok` 15:59, 16:11, 16:12 |
| Pausar/continuar/rolar/tela cheia/próximo/som/anúncio | TESTADA, **reteste NÃO VERIFICADO** | correção da sessão; `tests/test_sessao_app_voice20.py`; autoteste 0 falhas |
| Dados do Meu Assessor (unificado v3) | INTEGRADA | log: `pastor.consultar → permitida` (11×); `POST /api/v1/assistente` 200 (07:18:20) |
| Voz curta + "leia todos" | TESTADA | `tests/test_voz_curta_voice20.py` |
| Agenda Google + Calendário | INTEGRADA | auditoria `agenda ok:15` |
| Projetos e missões | INTEGRADA | log `projeto.consultar` 12×, `missao.consultar` 5× |
| Mentalista | INTEGRADA (leitura) | `mentalista.consultar` registrada; `--mentalista` no app (`matrix_voice.swift:1645`) |
| Proteção contra instruções em conteúdo lido | IMPLEMENTADA no mmcore | `tools.py:51` (`output_untrusted`), `stages.py:49` (`tainted`), `authorization.py:292` bloqueia efeito colateral; **ponte 8767 NÃO VERIFICADA** |
| Latência por turno | IMPLEMENTADA, gravando | `latencia_matrix_voice.jsonl` (154 linhas, último 16:13 de 14/11) |
| Conversa natural (13/11) | TESTADA, "NÃO HOMOLOGADA" | `dev-manager/CHECKPOINT-CONVERSA-NATURAL-20261113.md:4` |
| Meu Assessor unificado fase 1 | IMPLANTADA local, "NÃO HOMOLOGADA" | `CHECKPOINT-MEU-ASSESSOR-UNIFICADO-FASE1.md:3`; `docs/CHECKPOINT-MA-UNIFICADO-13.md` |
| DEV Control Center (fases 8–14) | autodeclarado "COMPLETO" | `CHECKPOINT-FASE-14-FINAL.md:3-5` assinado pela própria IA; sem teste humano |

**Homologada por teste humano registrado: nenhuma.** O teste mais próximo é o de hoje (o pastor confirmou que abre e toca).

## 6. Parcialmente pronto
- YouTube: falta reteste humano depois da correção da sessão.
- HoloVision: o app grava `holovision-outbox.jsonl` (3 eventos); o MVP não lê.
- Memória: 3 camadas no mmcore (`memory.py`), pouco uso real; "aprender com o pastor" só em sessão.
- Arquivos autorizados: `mmbridge/recursos.py` existe, desligado por 2 travas.
- Busca dentro dos projetos: `knowledge_index.py` B1/B2 prontos, B3 (ligação com `projeto.consultar`) não feito.
- Pastor One: cliente `/conexao/` testado só com respostas sintéticas.

## 7. Falhas e impedimentos atuais (comprovados)
1. Controle do Mac fora do YouTube: **não existe código** (ver §8).
2. "status" por voz não roteia (`_UNIFIED_HINT` sem `status`) — histórico da A3.
3. Frase de ativação mal transcrita (VOICE-19) — proposta A/B não aplicada.
4. Respostas genéricas longas do coordenador: "Não consigo fazer isso agora: … Nada foi executado." (`agent.py:392,440`).
5. Nuvem desligada: raciocínio fica no modelo local de 7B (conversa 6–12 s).
6. Documentos desatualizados: `docs/CHECKPOINT-MA-UNIFICADO-10/11.md` dizem "v3 não implantada"; `MATRIX-UNIVERSAL-01-PLANO.md`
   lacuna 9 (latência "parou") está **errada** — o registro segue gravando.
7. Divergência Cloudflare: `Pastor-One/docs/pastor-one-cloud-fase1.md` diz `workers.dev` desativado; `wrangler.json` tem `"workers_dev": true`.

## 8. Ainda não construído (verdadeiramente inexistente)
Conferido em `matrix_voice.swift` (despacho `MacActions.run` 2974-2992):
| Capacidade | Existe? |
|---|---|
| Clicar em elemento de qualquer app | não (AXPress só no Chrome/YouTube) |
| Digitar texto em campo | não |
| Apagar texto | não |
| Rolar em qualquer app | não (só Page Down/Up no YouTube) |
| Ler elementos da janela ativa | parcial (só árvore do Chrome; demais apps só nome) |
| Capturar tela no Voice | não (só protótipo isolado) |
| Verificar resultado após ação | só abrir app (`AppOpenVerifier` 2812-2884) e parte do YouTube |
| Missão por voz com vários passos sob uma autorização | não no Voice (`MissionContract` existe no núcleo) |
| Modos CONVERSAR/CONSULTAR/DITAR/EXECUTAR | não (DITAR inexistente) |
| Multiusuário (isolamento por cliente) | não (decisão de 24/10: um pastor) |
| AWS | não (só `preparation/lightsail-24h/`, "NÃO APTO PARA PRODUÇÃO") |

## 9. Ideias originais e futuras (fonte: Campo das Ideias `campo_das_ideias.jsonl` = CI; docs)
| Tema | Fonte | Estágio declarado | Estágio real | Próxima ação |
|---|---|---|---|---|
| Assistente operacional contínuo | CI IDEA-001 | aprovada | parcial | concluir H1 |
| Controle do Mac por voz | CI ideia-008 (bloqueada) × CLAUDE.md Fase 5 (decidido) | contraditório | YouTube só | H2 (AX genérico) |
| Media Controller | CI IDEA-011 | proposta | YouTube cobre parte | — |
| Voice Action Router / intenção natural | CI IDEA-013 | proposta | coordenador + ranqueador existem | H2 |
| Dialogue Manager | CI IDEA-012 | proposta | `controle.py` cobre parte | H2 |
| Orquestração de agentes | CI ideia-012, IDEA-002 | parcial/aprovada | mmcore + dev-manager separados | H3 ligar |
| Guardião fiscal / PLAN×BUILD | CI IDEA-003, IDEA-006 | aprovada | três guardiões em uso | manter |
| Memória em camadas (5) | CI fix21-memory-001 | aprovada | 3 camadas no mmcore | H3 |
| Aprender com o pastor | `docs/PRINCIPIOS.md` §6 | princípio | no backend (regras); Voice só sessão | H3 |
| Percepção de tela com consentimento | CI ideia-009, proposta-…-006 | proposta | protótipo isolado | H2 |
| HoloVision / AlloVision / Presenter | CI IDEA-008/009/010, ideia-010 | aprovada/proposta | MVP isolado | H3 |
| MATRIX Architect / programação assistida | CI IDEA-004 | proposta | planejador 21D40 + `code.edit` recusado | H3 |
| Residência permanente / iOS | CI proposta-…-001/007 | proposta | não iniciado | H3 |
| Núcleo AWS / 24h na nuvem | CI ideia-013; `docs/plano-nuvem.md` §6 | proposta/recomendada | só preparação Lightsail | H3 (autorização) |
| Produto multi-pastor / comercial | `docs/plano-pastor-one.md` §1; `plano-tecnico-100-pastores.md` | decisão futura | não existe | H3 |
| Voz premium, Daniel, voz local | CI ideia-004; CLAUDE.md | proposta/decidido | ElevenLabs em uso | conferir `vozId` |
| Meu Secretário (Manual da Igreja) | `docs/PRINCIPIOS.md` §6.6 | pedido | rota `/secretario` existe | — |
| Batch/Cache Anthropic | `docs/checkpoints/MATRIX-21D09-C1-*.md` | C1-A concluída | — | — |
Contradições registradas: controle do Mac (bloqueada × decidida), integração do núcleo (implementada × proposta),
HoloVision (aprovada × proposta), uso de "homologada" para teste de máquina, **duas cópias divergentes** de
`plano-pastor-one.md` e `PRINCIPIOS.md` (`Documents/Meu assessor/docs/` × `Projetos/meu-assessor/docs/`),
dois `dev-manager` (`~/Developer/` e `Documents/Meu assessor/Projetos/`).

## 10. Mapa da arquitetura real
```
[Microfone] → MatrixVoice.app ── reconhecimento no Mac ── "Meu Assessor"/janela 8 s (MatrixVoiceGate)      ✅
      │ stdio
      ▼
 VoiceBridge (mmbridge) ── sessão local (CoreLink.sessionTools) ── AccessGate                              ✅ (corrigido hoje)
      ▼
 mmcore Orchestrator → AgentReasoner: preroute fixo (Mac, controle, dados, arquivos, projetos)             ✅
                                     → ranqueador/planejador (21D40)                                       ✅
                                     → conversa: Ollama local  |  nuvem Claude/OpenAI                      ✅ | ⛔ desligada
      ▼ Authorizer + MissionContract (+ "tainted" contra injeção) → ToolExecutor                           ✅
      ├─ pastor.consultar → /api/v1/assistente → backend v3 (Docker local :8000) → coordenar do WhatsApp   ✅
      ├─ projeto/missão/mentalista (leitura de arquivos locais)                                            ✅
      ├─ memória (mmcore/memory.py)                                                                        ✅ pouco uso
      ├─ recursos.py (arquivos)  · knowledge_index B3                                                      ⛔ desligados
      └─ acao_mac → app: MacPolicy (2ª barreira) → NSWorkspace / AX só Chrome-YouTube → MacAudit.jsonl     ✅ parcial
 Verificação: AppOpenVerifier, player/aba do YouTube                                                        ✅ parcial
 holovision-outbox.jsonl → (ninguém lê) → HoloTimeline MVP                                                  ❌ quebrada
 matrix-screen / vision.py                                                                                  ❌ desconectados
 Ponte 8767 (reserva)                                                                                       ✅
 dev-manager: unified-menu → guardian-matrix-v2 / orquestradores / qwen-planner                            isolado (sem Voice)
 AWS (Lightsail) · Cloudflare Worker                                                                        📄 só planejado
```

## 11. Duplicidades (usar o que está em uso; não reconstruir)
| Componentes | Em uso | Recomendação |
|---|---|---|
| `app.open`/`browser.open` (planejados) × `mac.abrir` | `mac.abrir` | já removidos no `compose.py`; tirar de `_PLANNED` |
| `presence.py` × `MatrixVoiceGate` (Swift) | Swift | não ligar `presence.py` |
| `mentalista.py` (8767) × `mentalista.consultar` (mmcore) | ambos, mesmo JSONL | manter; um por cérebro |
| Guardião Swift × `guardian-matrix-v2.mjs` × `scripts/ma.py` × `Authorizer` | todos, papéis diferentes | documentar papéis; não fundir |
| Orquestradores dev-manager × AgentReasoner | cada um no seu sistema | ligar só se "programar sozinho" for aprovado |
| 19 protótipos + cópias `*_backup_*` | nenhum | arquivar após versionar |
| Dois dev-manager; documentos duplicados | NÃO VERIFICADO qual é canônico | decidir |

## 12. Auditoria de segurança
- **Guardiões:** `scripts/ma.py` recusa variáveis herdadas, exige branch cadastrada (nunca main), hook íntegro; Voice com dupla
  barreira (núcleo + `MacPolicy`) e auditoria sem conteúdo (0600).
- **Permissões do macOS:** microfone, fala, calendário e **Acessibilidade concedidos** (uso `ok` confirma). A Acessibilidade
  vale para o Mac inteiro; o limite é o código (só Chrome/YouTube; nunca campo de senha).
- **Autenticação:** login com TOTP no app; token só em memória; 5 erros bloqueiam 15 min.
- **Injeção de instruções:** coberta no mmcore; **ponte 8767 NÃO VERIFICADA**; texto lido por AX/tela ainda não existe — exigir
  marcação `tainted` antes de H2.
- **Credenciais:** Keychain para a voz e a nuvem; `~/.aws` existe (não lido).
- **Rede:** serviços do Docker em 127.0.0.1; ControlCenter/rapportd em `*` são do macOS; processo "2.1.325" na 57668 NÃO VERIFICADO.
- **Versionamento:** dev-manager 390 alterações (branch `voice/matrix-voice-08-preservacao`), meu-assessor 94 (`dev/python-3.14.10`),
  Pastor-One 3. Subprojetos do Voice não são repositórios próprios.
- **Produção × código:** v3 implantada a partir de pacote externo `~/meu-assessor-implantacao/unificado-v3` (+4 patches);
  rollback pronto `docker-compose.rollback-v3.yml`. Backups do banco até 13/11 (`app/dados/backups/`).

## 13. Riscos
1. Perda de trabalho: Voice inteiro sem commit. 2. Produção não reproduzível pela branch. 3. Autodeclarações de "homologado"
geram falsa confiança. 4. AX amplo sem regra de "dado não confiável" pode obedecer texto de página. 5. Dois dev-manager e
documentos duplicados divergentes. 6. Containers de restauração e demo ligados há dias (consumo, confusão de bancos).

## 14. Próximos testes humanos (checklist de homologação)
- [ ] Reabrir o MatrixVoice; "Meu Assessor, toque louvor Aleluia"; "pausa esse vídeo aí"; "continue o vídeo"; "tela cheia";
      "sai da tela cheia"; "rola pra baixo"; "volte"; "feche a aba". Aprovado se cada linha da auditoria der `ok`/`enviado`.
- [ ] "Meu Assessor, abra o Spotify" → "sim". Aprovado se `abrir_app` confirmado (ou "não instalado" correto).
- [ ] "Meu Assessor, aniversariantes da semana" → curto → "leia todos" → lista completa.
- [ ] "Meu Assessor, status" (falha conhecida; registrar).
- [ ] Recusas: Safari na frente + "pause" → "Deixe o Chrome na frente."; "feche a janela" → só com "sim".
Cada item aprovado vira registro de HOMOLOGADA no checkpoint `MATRIX-VOICE-20-ESTADO-DAS-ETAPAS.md`.

## 15. Roadmap (ordem por dependência, impacto, segurança e esforço)
**Horizonte 1 — concluir o que existe (dias)**
1. Homologar YouTube + abrir apps + voz curta (só teste humano).
2. Ponto de recuperação do código (decisão do dono: commit local nas branches atuais, sem push).
3. Correções pequenas: "status"; frase curta no lugar de "Não consigo… Nada foi executado"; ativação VOICE-19;
   corrigir docs desatualizados.
4. Ligar o que está pronto: `knowledge_index` B3; `recursos.py` com concessões do dono.
**Horizonte 2 — assistente universal (semanas)**
5. AX genérico — ler: elementos da janela da frente dos apps da lista (rótulo e papel, nunca senha), marcados como não confiáveis.
6. AX genérico — agir: clicar por rótulo, rolar, alternar aba, digitar só em campo comum com confirmação; verificar depois.
7. Visão sob pedido (uma janela, indicador visível, OCR local) reaproveitando `matrix-screen-21C40` + `vision.py`.
8. Missão por voz com escopo e prazo (`MissionContract`), sem novo chamado a cada passo.
9. Nuvem opcional (Claude Haiku com teto), se o dono aprovar o custo.
**Horizonte 3 — ecossistema (meses)**
10. HoloVision lendo o outbox; 11. memória/aprendizagem; 12. Pastor One com dados reais (autorização própria);
13. orquestradores do dev-manager ligados ao Voice ("programar sozinho"); 14. AWS Lightsail 24h; 15. multiusuário/produto.

## 16. Primeira missão BUILD recomendada
**MATRIX-MAC-AX-01 — "veja o que está aberto" e "clique em …" na janela da frente** (depois do reteste humano do item 1).
- Reaproveita: percurso AX de `ChromeYouTube` (`walk`, `label`, `role`, limite de nós), `MacPolicy` (lista de apps),
  `MacAudit`, `VoiceApprovals`, `TaskLedger`, marcação `tainted` do mmcore.
- Arquivos: `matrix_voice.swift` (novo `enum FrontWindowAX` a partir do código do YouTube), `mmcore/tools_mac.py`
  (comandos `ler_janela`, `clicar` com rótulo), `mmcore/capabilities.py`, testes `tests/test_mac_tools.py` + autoteste Swift.
- Limites: só apps da lista; só a janela da frente; nunca `AXSecureTextField`; sem digitar nesta missão; texto lido = não confiável;
  confirmação para botões de risco (Enviar, Excluir, Comprar, Publicar).
- Verificação: testes do núcleo e da ponte; autoteste; teste humano em Notas e Finder ("veja o que está aberto",
  "clique em Nova Nota"); auditoria com `ok`.
- Rollback: cópia `backup-antes-ax-01-<data>`; tirar comandos da lista.

## Separação de ambientes
- **Local (Mac):** MatrixVoice, VoiceBridge, mmcore, Ollama, dev-manager, Pastor One dev (4180).
- **"Produção" (Docker local do mesmo Mac):** `meu-assessor-app-1` v3, postgres, redis, evolution (WhatsApp), backup.
- **Remoto:** nenhum encontrado (AWS e Cloudflare só planejados; contas NÃO VERIFICADAS).

## Lista priorizada de pendências
1. Reteste humano do YouTube (bloqueia tudo de H2). 2. Ponto de recuperação do código. 3. "status" e frase curta de falha.
4. Docs desatualizados e cópias divergentes. 5. B3 + recursos. 6. MATRIX-MAC-AX-01. 7. Decisão sobre nuvem.

## Referências usadas
`matrix_voice.log`, `matrix_voice_mac_audit.jsonl`, `latencia_matrix_voice.jsonl`, `campo_das_ideias.jsonl`,
`matrix_voice.swift` (1554, 2224, 2332, 2974-2992, 2812-2884), `mmcore/agent.py:377-441`, `mmcore/capabilities.py:80-102`,
`mmbridge/compose.py:93-200`, `scripts/ma.py`, `docs/CHECKPOINT-MA-UNIFICADO-13.md`, `docs/CHECKPOINT-TRANSICAO-A3.md`,
`dev-manager/CLAUDE.md`, `CHECKPOINT-CONVERSA-NATURAL-20261113.md`, `CHECKPOINT-FASE-14-FINAL.md`, `programa-21D40/FILA.md`,
`matrix-multimodal-core-21D11/docs/MATRIZ-PRONTIDAO.md`, `Pastor-One/docs/integracao-api.md`, `docker ps` (labels do compose).

## Verificação deste relatório
Nenhum arquivo do projeto foi alterado nesta auditoria. Itens marcados NÃO VERIFICADO dependem de acesso às contas
(AWS/Cloudflare) ou de teste humano. Ao aprovar, o primeiro passo é o checklist da seção 14 (sem código).
