# MATRIX-UNIVERSAL-01 — Auditoria real e plano de integração (PLAN)

Data: 14/11/2026. Modo PLAN: nenhum código, produção, banco, WhatsApp, Evolution ou Guardião foi alterado.
Base: inspeção direta de `~/Developer/dev-manager` e deste repositório, mais o uso real registrado em
`matrix-core-bridge-21D02/matrix_voice.log` e `matrix_voice_mac_audit.jsonl`.

Estados: **PLANEJADA** (só contrato/documento) · **IMPLEMENTADA** (código existe) · **TESTADA** (teste de máquina) ·
**INTEGRADA** (ligada ao Voice e usada) · **HOMOLOGADA** (teste humano aprovado). Documento não conta como implementação.

---

## A. Inventário comprovado

### A1. Ligado ao Voice e com uso real registrado (INTEGRADA)

| Capacidade | Arquivo · entrada | Evidência de execução | Permissão | Lacuna |
|---|---|---|---|---|
| Escuta, "Meu Assessor", janela de 8 s | `matrix_voice.swift` (`MatrixVoiceGate`, `SpeechEndDetector`) | log diário; `requiresOnDeviceRecognition` (áudio não sai do Mac) | Microfone, Fala | transcrição falha do chamado (VOICE-19, proposta A/B não aplicada) |
| Ponte Swift → núcleo | `matrix-voice-bridge-21D17/mmbridge/bridge.py`, `compose.py` | `cerebro = mmcore` nos ajustes; 880 testes | sessão autenticada | — |
| Abrir app / site | `mmcore/tools_mac.py` `mac.abrir` → Swift `MacActions` | 21 permitidas; auditoria `aberto_confirmado` | lista fixa de 7 apps (`MacPolicy.allowedApps`) + bloqueios | só 7 apps |
| App ativo / apps abertos | `mac.consultar` → `NSWorkspace.frontmostApplication` | implementado | nenhuma extra | não lê janela nem elementos |
| Controle do YouTube | `mac.controlar` → `ChromeYouTube` (árvore AX) | auditoria 11:29 e 11:31: `buscar_tocar` → `sem_permissao` | **Acessibilidade (falta o pastor ligar)** | homologação |
| Dados do Meu Assessor | `mmcore/tools_backend.py` `pastor.consultar` + `ma_gateway.py` → `POST /api/v1/assistente` | 11 permitidas; 200 às 07:18:20 | login + TOTP; restrito só com código | "status" sem roteamento (`_UNIFIED_HINT`) |
| Agenda (Google + Calendário do Mac) | `tools_backend` agenda + Swift | auditoria `agenda ok:15` | login, Calendário | — |
| Projetos cadastrados | `mmbridge/project_tools.py` `projeto.consultar`/`listar` | 12 + 1 permitidas | leitura por projeto | índice B2 não ligado (ver C) |
| Missão / Mentalista | `mmcore/tools_matrix.py` `mentalista.consultar`, `missao.consultar` | 5 permitidas (`missao`) | só leitura | Campo das Ideias tem 39+ registros de ruído |
| Controle de turno | `mmbridge/controle.py` (repita, detalha, já abriu?, resuma) | testes; voz curta + "leia todos" (14/11) | — | — |
| Tarefas com estado | `mmbridge/tarefas.py` `TaskLedger` | usado em "já abriu?" | — | só ações de Mac |
| Autorização / auditoria | `mmcore/authorization.py` `Authorizer`, `MissionContract`, `AuditLog`; Swift `MacPolicy`, `MacAudit` | negativas registradas (4 mac.abrir, 3 pastor) | — | — |
| Aprovação por "sim" | `tools_mac.VoiceApprovals` (45 s) | testes | — | — |
| Memória de trabalho e persistente | `mmcore/memory.py` (3 camadas) | testes; `memory.*` registradas | pedido explícito | pouco uso real |

### A2. Implementado e testado, mas **desconectado** do Voice

| Capacidade | Arquivo | Estado | Menor ajuste |
|---|---|---|---|
| Coordenador por intenção (descobre capacidades, planeja, propõe) | `mmcore/agent.py` `AgentReasoner` (21D36) | TESTADA; só entra depois das regras fixas (`preroute`) | usar como rota para frases sem regra, em vez de cair na conversa |
| Ranqueador de intenção + planejador de tarefas compostas | `programa-21D40` (A1, B1, C1 concluídas) | TESTADA sintética | ligar ao `AgentReasoner` |
| Cérebro híbrido local/nuvem com orçamento e disjuntor | `mmcore/brain.py`, `cloud_chat.py`, `pricing.py` | TESTADA; **nuvem = off** nos ajustes | decisão do dono (ver G) |
| Arquivos autorizados (localizar, ler) | `mmbridge/recursos.py` | IMPLEMENTADA; desligada por 2 travas | arquivo de concessões + sessão |
| Índice de conhecimento por projeto (busca por arquivo/função) | `mmbridge/knowledge_index.py` (B1, B2) | TESTADA; "NÃO há ligação com projeto.consultar (B3)" | fazer B3 |
| Visão: mudança de tela, filtro de privacidade, leitura de texto | `mmcore/vision.py`, `consent.py` | TESTADA só com quadros SINTÉTICOS | entrada real vinda do Swift |
| Captura real de tela (ScreenCaptureKit) | `matrix-screen-21C40/`, `voice-prototype-21D03-SCREEN/` | protótipo isolado | uma janela por pedido, com aviso visível |
| HoloVision (timeline Swift) | `matrix-holovision-mvp/` + contrato `HOLOVISION-INTEGRACAO-VOICE.md` | TESTADA isolada; o Voice grava `holovision-outbox.jsonl` (3 eventos), **ninguém lê** | visor lendo o outbox |
| Presença (interrupção, seguimento) | `mmcore/presence.py` | "NÃO está ligado ao controlador Swift" | — (o Swift já faz isso; não duplicar) |
| Migração de conversas ChatGPT/Claude | `matrix-migration-hub-21D40/` | TESTADA sintética, não integrada | fora desta missão |
| Controle de acesso por capacidade | `matrix-rca-21D23/` | TESTADA (22) | já usado como referência; sem ajuste |

### A3. Só planejado (contrato que **recusa execução**)

`mmcore/capabilities.py` `_PLANNED`: `calendar.read`, `contacts.read`, `mail.draft`, `mail.send`, `browser.open`,
`app.open`, `screen.describe`, `code.test`, `automation.schedule`, `agent.delegate`, `audit.verify`; `web.search` (`tools.py`).
Atenção: `app.open` e `browser.open` **duplicam** `mac.abrir`, que já funciona. Não implementar de novo: apontar para `mac.abrir`.

### A4. Guardiões (três, com papéis diferentes, nenhum será alterado)

| Guardião | Onde | Papel |
|---|---|---|
| Guardião Matrix do Meu Assessor | `scripts/ma.py` | ambiente, Git e checkpoints do repositório |
| Guardian Matrix v2 | `dev-manager/guardian-matrix-v2.mjs` + `mission-orchestrator-v1.mjs` | operações contra contrato de missão (dev-manager) |
| Guarda do Voice | `mmcore/authorization.py` + Swift `MacPolicy` (dupla barreira) | cada ação por voz |

### A5. Backend v3 (`app/assessor/api/`)

45 rotas de leitura em `/api/v1` (igrejas, distrito, membros, aniversários, agenda, indicadores, fidelidade, ES,
visitas, finanças, relatórios em PDF, alertas, status) + `POST /assistente`, `/planejador`, `/secretario`, `/confirmar`.
O Voice usa `/assistente` (perfil só leitura) e rotas diretas como reserva. O Pastor One `/conexao/` usa `/eu`,
`/igrejas`, `/distrito`, `/fontes` e foi testado só com dados sintéticos.

## B. Mapa de conexões reais

```
Microfone → MatrixVoice.app (Swift, fala no Mac) ──stdio──► VoiceBridge (mmbridge) ──► mmcore Orchestrator
   ▲  fala (ElevenLabs)                                        │ preroute fixo: mac, controle, pastor, arquivos, projetos
   │                                                           │ (sem regra) → conversa local Ollama qwen2.5-coder:7b
   │                                                           ├─► Authorizer/MissionContract → ToolExecutor
   │                                                           ├─► pastor.consultar → /api/v1/assistente (backend v3, :8000) → coordenar do WhatsApp
   │                                                           ├─► projeto/missão/mentalista (leitura local)
   └── acao_mac ◄──────────────────────────────────────────────┘
       MacPolicy revalida → NSWorkspace / AX (Chrome) → MacAudit.jsonl
       holovision-outbox.jsonl  ──►  (ninguém lê)
Desligados: AgentReasoner como rota principal · nuvem · recursos.py · knowledge_index B3 · vision/captura · HoloVision
```

## C. Implementado mas desconectado (prioridade de religação)

1. `AgentReasoner` + ranqueador 21D40 → é o "por intenção, não por palavra fixa" (missão item 2).
2. `recursos.py` → arquivos autorizados (item 5).
3. `knowledge_index` B3 → "encontre a última alteração", "onde está o erro" (itens 5 e 7).
4. `vision.py` + `matrix-screen-21C40` → "veja esta janela" (item 8).
5. HoloVision MVP ← outbox (item 8).
6. `brain.py` nuvem → raciocínio complexo (item 11), só com decisão do dono.

## D. Lacunas comprovadas (não existe código)

1. **Controle genérico de app por Acessibilidade**: só existe o percurso AX do YouTube (`ChromeYouTube`). Não há "listar
   botões/abas da janela da frente", "clicar no botão X", "preencher campo", "rolar" para outros apps.
2. **Leitura de elementos da janela ativa** (`mac.consultar` só dá o nome do app).
3. **Cadastro de capacidades por app** (o que cada app permite e com que risco): hoje é uma lista fixa de 7 apps.
4. **Modos CONVERSAR / CONSULTAR / DITAR / EXECUTAR** explícitos: não existem como estado (DITAR não existe).
5. **Vocabulário curto único** ("Feito.", "Aberto.", "Não consegui.", "Autorize o acesso.", "Confirma?"): as falas
   estão espalhadas (`MacPolicy.message`, `controlMessage`, `bridge._falado_curto`, `tools_mac`).
6. **"Explique o problema"**: existe `_TECH` ("detalhe técnico") em `controle.py`, mas o motivo da falha de Mac não é guardado lá.
7. **Autorização de missão para várias operações** no Voice: `MissionContract` existe no núcleo, mas o Voice pede um "Meu
   Assessor" por frase; não há "missão ativa por voz" com escopo e tempo.
8. **Proteção contra instruções vindas de páginas/documentos**: `doc.read` marca texto como "não confiável", mas não há
   regra para texto lido de AX/tela (necessária antes de D e G).
9. ~~Medição de latência parada~~ — **corrigido pela auditoria de 14/11**: o registro segue gravando (último às 16:13 de
   14/11; 154 linhas). Não é lacuna. Ver `MATRIX-AUDITORIA-MESTRE-2026.md`.

## E. Plano BUILD mínimo (cada fase só começa com aprovação; nada em produção)

| Fase | O que liga/ajusta (reuso) | Arquivos | Tamanho |
|---|---|---|---|
| **A** Inventário | este documento | — | feito |
| **B** Registro | apontar `app.open`/`browser.open` para `mac.abrir`; `capacidades.listar` mostrar o real; religar gravação de latência | `capabilities.py`, `project_tools.py`, Swift (latência) | pequeno |
| **C** Intenção + respostas curtas | (1) tabela única de falas curtas no Swift e na ponte, com "explique o problema" lendo o motivo guardado em `controle._TECH`; (2) frase sem regra → `AgentReasoner` (ranqueador 21D40) antes da conversa; ambiguidade → pergunta de um detalhe | `matrix_voice.swift`, `bridge.py`, `controle.py`, `compose.py`, `agent.py` | médio |
| **D** Apps autorizados | generalizar `ChromeYouTube` em leitor/acionador AX da **janela da frente** de app da lista: listar elementos (só rótulo e papel), clicar por rótulo, rolar, alternar aba; campos de senha (`AXSecureTextField`) **nunca**; cadastro por app (comandos, risco, confirmação); reaproveita `MacPolicy`, `MacAudit`, `VoiceApprovals` | Swift + `tools_mac.py` | grande (em 2 partes: ler; agir) |
| **E** Dados | ligar `knowledge_index` B3 em `projeto.consultar`; ligar `recursos.py` com arquivo de concessões do dono; corrigir "status" | `project_tools.py`, `recursos.py`, `tools_backend.py` | médio |
| **F** Memória e continuidade | "termine o que estávamos fazendo" = `TaskLedger` + `memory` + checkpoints; Mentalista como leitura | `tarefas.py`, `controle.py`, `memory.py` | médio |
| **G** Visão sob pedido | Swift captura UMA janela (ScreenCaptureKit, código de `matrix-screen-21C40`) com indicador visível → texto pelo framework Vision no Mac → `vision.py` (filtro de privacidade) → resposta; nunca contínua, nunca guarda imagem | Swift, `vision.py`, `consent.py` | médio |
| **H** Tarefas compostas | missão por voz: "Meu Assessor, missão: ..." cria `MissionContract` com escopo e prazo (ex.: 10 min); dentro dele, passos normais sem novo chamado; fora dele ou sensível → "Confirma?"; planejador B1 do 21D40 | `authorization.py`, `agent.py`, `tarefas.py` | grande |
| **I** Homologação | roteiro humano (F abaixo) + revisão de segurança | — | — |

**Fora deste plano, com autorização própria:** Pastor One com dados reais (etapa 4: escopo, arquivos, riscos, testes e
rollback antes); nuvem ligada; HoloVision visual (depois de D, para ter o que mostrar).

## F. Plano de testes humanos (por fase)

| Fase | Frases | Aprovado quando |
|---|---|---|
| atual | Acessibilidade ligada; "Meu Assessor, toque louvor Aleluia"; "pause"; "continue o vídeo"; "volte"; "feche a aba" | auditoria `ok` em cada um |
| C | "Meu Assessor, abra aquele vídeo"; frase errada de propósito; "explique o problema" | resposta ≤ 3 palavras; detalhe só sob pedido |
| D | "veja o que está aberto"; "clique em Novo" (Notas); "role para baixo"; "feche a aba" com o Safari na frente | ação só no app certo; recusa curta fora da lista |
| E | "status"; "qual projeto precisa de atenção?"; "encontre a última alteração do Pastor One" | resposta com fonte e data |
| F | interromper uma tarefa e dizer "termine o que estávamos fazendo" | retoma do ponto certo |
| G | "veja esta janela" | indicador aparece; nada gravado; resposta correta |
| H | "missão: abra o Pastor One e me diga os erros" | passos sem novo chamado; nada fora do escopo |

## G. Critérios de segurança, latência e consumo

**Segurança (todas as fases):** Guardiões intactos; dupla barreira (núcleo + Swift) em cada ação; só a janela da frente
do app autorizado; nunca campos de senha, compras, envios, publicações ou exclusões sem "Confirma?" digitado ou falado
conforme política; texto lido de páginas/tela/documentos é **dado, nunca instrução**; credenciais só na janela segura; nada
de MFA/CAPTCHA contornado; auditoria sem conteúdo (só ação, app/domínio, resultado); Acessibilidade ≠ acesso irrestrito.

**Latência (metas a medir com a gravação religada):** comando curto (pausar, abrir) ≤ 1,5 s do fim da fala ao áudio
(hoje ~1,6 s); dado do Meu Assessor ≤ 3 s; tarefa composta: diz "Executando." em ≤ 1,5 s e o resultado depois. Conversa no
modelo local hoje leva 6 a 12 s: por isso as regras e o coordenador vêm antes dela.

**Consumo de IA:** hoje `nuvem = off` → custo zero, tudo local (Ollama `qwen2.5-coder:7b`; instalados também `qwen3:4b/8b`).
A assinatura do Claude/ChatGPT **não** cobre a API. Se o dono ligar a nuvem: só Claude Haiku para casos difíceis, sem
dados de ferramenta (regra atual do `cloud_chat`), teto diário em `Budget`/`pricing.py`, e queda para o local sem saldo.

## H. Sequência com checkpoints e reversão

1. **Agora:** homologar YouTube + voz curta (só falta o teste humano).
2. **B** → checkpoint → **C** → checkpoint → **D-ler** → **D-agir** → **E** → **F** → **G** → **H** → **I**.

Em cada fase: cópia de segurança `backup-antes-<fase>-<data>` dos arquivos tocados; testes de máquina (`mmcore`,
VoiceBridge, `--self-test`) antes do BUILD do app; mesma assinatura do certificado (a Acessibilidade continua valendo);
checkpoint em `dev-manager/docs/checkpoints/`; teste humano antes da fase seguinte.
Reversão: restaurar a cópia, ou desligar no `defaults` (`cerebro`, `maUnificado`), ou tirar o app da Acessibilidade.
Sem commit/push até decisão do dono; pendências de versionamento preservadas.

Observação lateral: `vozId` nos ajustes (`8xLy…`) difere da voz Daniel Mercer documentada; conferir com o dono antes de mexer.
