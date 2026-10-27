# Meu Assessor + Pastor One — plano de evolução

Proposta de 25/10/2026, a partir da visão do pastor (prompt "Evolução para aplicativo inteligente", prompt mestre
unificado e as imagens de arquitetura). **Só planejamento:** nada foi implementado. Substitui o
`plano-aplicativo.md` anterior (as decisões tomadas nele continuam valendo e estão na seção 11).

---

> **Princípios permanentes dos dois projetos** (cérebro e corpo, regras do pastor, independência de distrito,
> vários pastores, aprendizado contínuo): ver `docs/PRINCIPIOS.md`.

## 1. A visão em uma frase

O **Meu Assessor** é o **cérebro**: IA, automações, cruzamento de dados, segurança; e continua sendo o assistente
pessoal do pastor pelo WhatsApp. O **Pastor One** é o **aplicativo visual de gestão pastoral**: dashboards,
gráficos, membros, agenda, relatórios e PDFs, alimentado pelos serviços do Meu Assessor. Ele nasce para o pastor
e é desenhado desde o início para virar **produto** para pastores, distritos, associações e uniões.

| | Meu Assessor | Pastor One |
|---|---|---|
| Interface principal | WhatsApp (texto e áudio) | Aplicativo web e celular (PWA) |
| Inteligência | Núcleo de IA, automações, regras | Usa os serviços do Meu Assessor (não tem IA própria) |
| Indicadores | Consulta e cruza | Mostra dashboards e gráficos |
| Relatórios | Pede e automatiza | Visualiza, organiza e exporta (PDF) |
| Público | O pastor | Primeiro o pastor; depois pastores e líderes autorizados |
| Expansão | Assistente pessoal | Associações e uniões (produto) |

**Ordem de construção** (a mesma da visão do pastor): 1) estabilizar o Meu Assessor; 2) Pastor One sobre os
serviços dele; 3) integração completa (WhatsApp atualiza o que o app mostra; o app pede análises ao assessor).

---

## 2. O que já existe e pode ser reaproveitado (análise do código)

| Peça | Situação | Evidência | Reuso no Pastor One |
|---|---|---|---|
| Consultas com dados prontos (`dados_*`) | ✅ testado | `painel.dados_distrito`, `dados_ficha_igreja`, `dados_indicador`; `fidelidade.dados_*`; `escola_sabatina.dados_*`; `leituras.dados_resumo`; testes em `tests/test_dados.py` | **Direto**: viram as rotas da API |
| Regras de negócio (por igreja, unificação dos boletins, categorias de dizimista, cruzamentos) | ✅ testado | `catalogo.py`, `painel._unificados`, `fidelidade.categoria`; 214 testes | Direto: o app não recalcula nada |
| Banco (27 tabelas, migrações com volta) | ✅ | `app/alembic/versions`, backup diário restaurado com sucesso | Mesmo banco na fase pessoal |
| Membros/ACMS com histórico e lotes de importação | ✅ | `importar_acms.py`, `membro_historico`, `lote_importacao` | Tela Membros |
| Auditoria e marca de dado restrito 🔒 | ✅ | `auditoria.py`, `comum.MARCA_RESTRITA`, `log_auditoria` | Mesma regra no app |
| Criptografia (Fernet) | ✅ | `seguranca.py` (tokens Google/Microsoft, visitas sigilosas) | Mesmo cofre |
| Agenda Google, rotina, pausas, agenda ANP | ✅ | `agenda/`, `anp/`, testes `test_agenda`, `test_anp`, `test_pausas` | Tela Agenda (falta separar dados do texto) |
| Agendador (resumo, aniversários, lembretes) | ✅ funciona, ⚠️ sem histórico de execução | `agendador.py` (só log; "já feito hoje" em `preferencia`) | Central de automações precisa do controle operacional |
| Coordenador de IA (intenções → agentes) | ✅ | `coordenador.py`, `membros.py` | Assistente de IA do app usa o mesmo coordenador |
| Membros (pessoa, cargo, listas), visitas/estudos, aniversários, agenda, registros, lembretes, status | ✅ separados em `dados_*` (etapa B, 25/10/2026) | `membros.dados_*`, `acompanhamento.dados_*`, `aniversarios.dados_*`, `agenda.dados_*`, `registro.dados_*` | **Direto** |
| Geração de PDF | ❌ não existe | só leitura de PDF (`pdfplumber`) | Peça nova |
| Custo da IA | ❌ não registrado | `ia/provedor.py` não guarda `usage` | Peça nova (monitorar custos) |
| API para app e login | ❌ não existe | rotas atuais: `/health`, `/webhook/evolution`, OAuth | Peça nova (fase pessoal) |
| Isolamento por instituição (multi-cliente) | ❌ não existe | sem `org_id` nas tabelas (decisão de 24/10: um pastor só) | Necessário só no produto |

---

## 3. Arquitetura recomendada

### 3.1 Agora (uso pessoal do pastor)

```
WhatsApp ── webhook + código ──┐
                               ├──► Meu Assessor (FastAPI, mesmo container)
Pastor One (PWA) ── /api/v1 ───┘        ├─ serviços dados_* ──► PostgreSQL (o banco atual)
   login: senha + código 6 dígitos      ├─ coordenador de IA (um só)
   só neste PC; depois celular          ├─ automações (com controle operacional)
   por rede privada                     └─ gerador de PDF (novo, no servidor)
```

- **Um núcleo só.** O Pastor One não tem banco, IA nem regras próprias: chama a API `/api/v1`, que chama os
  mesmos `dados_*` do WhatsApp. Número igual nos dois lugares, por desenho.
- **Código separado, identidade separada.** O front-end do Pastor One fica numa pasta própria
  (`pastor-one/`), com nome, marca e design próprios. O núcleo continua em `app/`. Quando virar produto, a pasta
  vira um repositório independente sem reescrever nada.
- **PDF no servidor** (HTML → PDF), a partir dos mesmos dados: o mesmo relatório pode sair no app e ser enviado
  pelo WhatsApp.
- **Assistente de IA no app** = o mesmo coordenador, com o canal "app". Respostas trazem dados + texto. Dado 🔒
  individual não vai para a IA externa (regra atual mantida).

### 3.2 Depois (Pastor One como produto)

O que muda quando outros pastores entrarem, e por que **não** se faz agora:

| Necessidade do produto | Por que é diferente do uso pessoal |
|---|---|
| Isolamento por instituição (`org_id` em todas as tabelas, ou um banco por cliente) | Um pastor nunca pode ver dados de outro distrito |
| Login próprio, perfis (pastor, secretário, ancião, departamental, associação) | Hoje só existe o pastor |
| Servidor na nuvem, no Brasil, com cópias fora do PC | O PC do pastor não pode hospedar dados de outros |
| WhatsApp oficial (Cloud API) por cliente | O número pessoal do pastor não pode servir a terceiros |
| Importação de dados por cliente (cada pastor exporta do ACMS/Power BI) | Não há API oficial; nenhum robô com senha |
| Contratos e LGPD (a igreja é controladora; o Pastor One, operadora) | Dados de membros revelam religião: dado sensível |
| **Autorização institucional** (associação/união) para tratar dados do ACMS num produto de terceiros | Os dados são da organização, não do pastor |

Recomendação: construir a fase pessoal **já preparada** (serviços sem dependência do WhatsApp, permissões por
perfil na API, identificação da igreja em cada dado), mas só ligar o multi-cliente quando houver a decisão de
comercializar e a conversa institucional.

---

## 4. Mapa de telas e módulos

Os 14 módulos da visão, organizados no menu lateral. Fase indicada na seção 7.

| Menu | Telas | Fonte dos dados | Pronto no núcleo? |
|---|---|---|---|
| **Visão geral** | Dashboard executivo: cartões (membros, frequentes, 7Mount, dizimistas, presença ES, visitas pendentes), alertas, agenda de hoje | `dados_distrito` + agenda + alertas | parcial |
| **Igrejas** | Lista por igreja; ficha da igreja | `dados_distrito`, `dados_ficha_igreja` | ✅ |
| **Indicadores** | 7Mount C1S1 e Integrados, cada indicador por igreja, boletim do mês, evolução mês a mês | `dados_indicador`, `leituras.dados_resumo` | ✅ (histórico só desde set/2026) |
| **Metas e resultados** | Meta × resultado, abaixo da meta, crescimento/queda, comparativo anual | `indicador_valor.meta`, `crescimento` | parcial |
| **Membros** | Busca, ficha, classificação, líderes por cargo, aniversariantes, histórico de mudanças | `membro`, `lider`, `membro_historico` | precisa `dados_*` |
| **Mordomia** 🔒 | Recorrentes, sazonais, pontuais, não dizimistas por igreja e classificação; pessoa | `fidelidade.dados_*` | ✅ (regularidade; valores: decisão 11) |
| **Escola Sabatina e discipulado** | Presença/participação por igreja, lista do Minha ES, reclassificar, discipulado | `escola_sabatina.dados_*` | ✅ |
| **Pastoral** | Visitas (feitas, pendentes, sem visita há 90 dias), estudos bíblicos, liderança | `visita`, `estudo_biblico`, `lider` | precisa `dados_*` |
| **Evangelismo** | Interessados, estudos, batismos, pós-batismo | parte em `estudo_biblico`; interessados não existem | futuro (Fase 3 do plano mestre) |
| **Agenda** | Semana (rotina + ANP + Google), pausas do itinerário, conflitos | `agenda/`, Google | precisa `dados_*` |
| **Relatórios** | Relatório mensal do distrito, por igreja, comparativos; exportar PDF | todos os `dados_*` + gerador de PDF | PDF novo |
| **Automações e alertas** | Lista das automações, última execução, falhas, pausar/reexecutar; alertas | controle operacional (novo) | novo |
| **Assistente** | Perguntas em linguagem natural, com fonte e data | coordenador | ✅ (canal app novo) |
| **Fontes e integrações** | ACMS, Power BI, 7Mount, Minha ES, Google, WhatsApp: última leitura, próxima atualização, situação | `lote_importacao`, `dados_referencias`, `/health` | parcial |
| Configurações | Perfil, segurança (código de 6 dígitos), aparência | novo | novo |

---

## 5. Navegação

```
┌──────────────┬──────────────────────────────────────────────────────────┐
│ PASTOR ONE   │  [Distrito ▾]  [Setembro/2026 ▾]   🔎 Pergunte ao assessor │
│              ├──────────────────────────────────────────────────────────┤
│ ▣ Visão geral│                                                          │
│ ⛪ Igrejas    │      conteúdo da tela                                     │
│ 📊 Indicadores│                                                          │
│ 🎯 Metas      │                                                          │
│ 👥 Membros    │                                                          │
│ 🔒 Mordomia   │                                                          │
│ 📖 ES e disc. │                                                          │
│ 🏠 Pastoral   │                                                          │
│ 📅 Agenda     │                                                          │
│ 📄 Relatórios │                                                          │
│ ⚙ Automações │  rodapé: Fontes — ACMS 24/10/2026 · Power BI set/2026      │
│ 🔌 Fontes     │  (oficial / importado / estimado / indisponível)           │
└──────────────┴──────────────────────────────────────────────────────────┘
```

- **Barra superior fixa**: seletor de igreja (Distrito, Congonhas, Cornélio Procópio, …), seletor de período e a
  busca/pergunta ao assessor. A escolha vale para todas as telas (regra "por igreja").
- **Celular**: o menu lateral vira uma barra inferior com 5 atalhos (Visão geral, Igrejas, Indicadores, Agenda,
  Assistente) + "Mais".
- **Rodapé de fontes** em todas as telas, com o selo de origem de cada número.
- Toda tela de detalhe tem "Exportar PDF" e "Enviar ao grupo".

---

## 6. Design system (proposta)

| Elemento | Proposta |
|---|---|
| Nome e marca | **Pastor One**; ícone simples (monograma) — conferir disponibilidade do nome e do domínio antes de publicar; não usar marcas da IASD sem autorização |
| Cor principal | Azul-marinho `#1F2A44` (já usado pelo Meu Assessor), com um tom de destaque a definir com o pastor |
| Cores de estado | verde = meta atingida, âmbar = atenção, vermelho = abaixo do piso; nunca cor sozinha (sempre com texto/ícone) |
| Selos de origem | **Oficial** (Power BI/ACMS), **Importado** (planilha), **Estimado** (cálculo do assessor), **Indisponível** |
| Tipografia | Inter (arquivo local, sem buscar no Google), números tabulares nos indicadores |
| Componentes | Cartão de indicador (valor, meta, variação, fonte), tabela por igreja, gráfico de barras por igreja, linha mês a mês, selo 🔒, alerta, seletor de igreja/período |
| Modos | Claro e escuro; contraste adequado (WCAG AA); textos grandes no celular |
| Gráficos | Biblioteca instalada no próprio app (sem CDN), paleta acessível, sempre com a fonte e o período |

---

## 7. Roteiro em etapas

Cada etapa termina com testes, commit, conferência no grupo (o WhatsApp continua igual) e aprovação do pastor.

| Etapa | Entrega | Critério de aceitação | Complexidade |
|---|---|---|---|
| **A. Meu Assessor estável** (itens 1 e 2 ✅ em 25/10/2026; item 3 aguarda sessão com o pastor) | (1) controle operacional das automações (tabela de execuções, falhas, nova tentativa, sem duplicidade, pausar/reexecutar) e a matriz de automações; (2) registro do custo da IA; (3) gravar com o pastor os 12 meses anteriores do Power BI | cada rotina com histórico consultável; custo por dia/mês; indicadores de out/2025 a set/2026 no banco | média |
| **B. Separar o resto em `dados_*`** ✅ | membros, visitas/estudos, aniversários, agenda, registros, lembretes, saúde | respostas reais idênticas antes e depois (mesma prova da etapa 3) — **concluída em 25/10/2026** | média |
| **C. API v1 + login** ✅ (25/10/2026; falta o pastor criar o próprio acesso) | `/api/v1` só leitura, login senha + código de 6 dígitos, auditoria do 🔒, só neste PC | cada rota = mesmo dado do WhatsApp; sem login = 401; 🔒 auditado | média |
| **D. Pastor One v0 com dados de teste** ✅ (25/10/2026, telas da Fase 2; aguarda conferência do pastor) | PWA com Visão geral, Igrejas, Indicadores, Mordomia, ES; banco de demonstração separado, com dados fictícios marcados | validação da seção 9 | média/alta |
| **E. Conectar dados reais** | o mesmo app apontado para o banco real (só o pastor, neste PC) | números iguais ao grupo; nenhum dado fictício visível | baixa |
| **F. Relatórios e PDF** ✅ (26/10/2026) | relatório mensal do distrito e por igreja, PDF no servidor, enviar ao grupo | PDF com fonte/período em cada número; mesmo PDF no app e no WhatsApp | média |
| **G. Automações e alertas no app** ✅ (26/10/2026) | central de automações; alertas (abaixo da meta, queda, leitura atrasada, falha) conforme preferências | alerta só quando configurado; nada novo roda sem aprovação | média |
| **H. Assistente no app + demais telas** | perguntas em linguagem natural; Membros, Pastoral, Agenda, Fontes | resposta com fonte e data; dado 🔒 nunca vai à IA externa | média |
| **I. Celular** | acesso fora de casa por rede privada | portas fechadas para a internet | baixa |
| **J. Integração completa** | ação no WhatsApp aparece no app; app pede análise ao assessor e recebe gráficos/PDF | fluxo ponta a ponta testado | média |
| **K. Pastor One produto** (decisão futura) | multi-cliente, perfis, nuvem no Brasil, WhatsApp oficial, LGPD/contratos, autorização institucional | auditoria de segurança externa antes do primeiro cliente | alta |

---

## 8. Dependências, custos e riscos

**Dependências técnicas:** React + Vite + TypeScript (front), biblioteca de gráficos local, gerador de PDF no
servidor (HTML → PDF), biblioteca de código de 6 dígitos (TOTP). Nada disso exige serviço pago.

**Custos (estimativas a confirmar na hora de contratar):**

| Item | Fase pessoal | Produto |
|---|---|---|
| Servidor | R$ 0 (este PC) | VPS no Brasil, da ordem de R$ 50 a 300/mês conforme o porte |
| IA (OpenAI) | o que já se gasta hoje (será medido na etapa A) | proporcional ao uso de cada cliente |
| Rede privada para o celular | gratuita no uso pessoal | — |
| Domínio | opcional | da ordem de R$ 40/ano |
| WhatsApp | número atual | WhatsApp oficial, cobrado por conversa |
| Power BI dentro do app | não recomendado agora | exige licença de incorporação (cara) e autorização da organização |

**Riscos:**

1. **Dados sensíveis (LGPD):** membros + religião + dízimo. Mitigação: login forte, 🔒, auditoria, sem terceiros,
   começa só no PC.
2. **Fontes sem API:** ACMS, Power BI, 7Mount e Minha ES não têm API liberada. A atualização continua
   **semi-automática** (aviso + leitura com o pastor + importação de arquivo). Nenhum robô entra com a senha do
   pastor. O e-mail de assinatura do Power BI depende do pedido à TI.
3. **Histórico curto:** só set/2026 hoje. "Evolução de cinco anos" depende de relatórios antigos exportados.
4. **PC desligado:** app e assessor param juntos até existir servidor.
5. **Produto x dados institucionais:** comercializar exige autorização da associação/união; sem isso, o Pastor
   One vende só a ferramenta, e cada cliente traz os próprios dados.
6. **Manutenção:** poucas peças, testes em cada tela, sem bibliotecas buscadas na internet.

**Plano de reversão:** cada etapa num commit próprio; migrações com volta; cópia do banco antes de qualquer
migração; o app é uma camada a mais — desligá-lo não afeta o WhatsApp.

---

## 9. Primeira versão visual com dados de teste (etapa D) e validação

**Como construir:**
- Um **banco de demonstração separado** (`pastorone_demo`), nunca o banco real, preenchido por um gerador de dados
  **fictícios** (igrejas "Igreja Exemplo A/B/C", membros com nomes inventados, indicadores plausíveis). Assim a
  regra "não misturar dados fictícios e reais" é cumprida por desenho.
- O app mostra uma faixa fixa **"DADOS DE TESTE"** enquanto estiver no banco de demonstração.
- As telas usam a API real (`/api/v1`), só que apontada para o banco de demonstração: o que for validado é
  exatamente o que vai rodar depois.

**Como validar antes de ligar os dados reais:**
1. **Testes automáticos**: contrato da API (cada rota devolve o formato esperado), login (sem login = 401),
   🔒 auditado, telas renderizam com dados vazios, parciais e completos.
2. **Celular e computador**: conferir cada tela em 375 px (celular) e em tela cheia; modo escuro; acessibilidade.
3. **Revisão com o pastor**: navegar pelas telas, conferir se cada número aparece com fonte e período, ajustar
   cores, ordem e textos.
4. **Teste de igualdade**: no banco de demonstração, o número de cada tela tem de ser igual ao que o assessor
   responde no WhatsApp para o mesmo banco.
5. Só com o OK do pastor: apontar para o banco real (etapa E) e repetir o teste de igualdade com dados reais.

---

## 10. Próxima ação recomendada (uma só)

**Etapa A, item 1: controle operacional das automações.**

Por quê: é a base de tudo o que a visão quer de proativo (relatórios automáticos, alertas, central de automações
do Pastor One) e hoje não existe; tem risco baixo, porque mexe só nas rotinas que já funcionam; e dá visibilidade
imediata ("o resumo de hoje saiu?", "o lembrete falhou?").

Plano de implementação (para aprovar à parte):
1. Cópia de segurança do banco.
2. Migração que só acrescenta duas tabelas: `automacao` (identificador, nome, objetivo, fonte, frequência,
   ativa/pausada) e `execucao_automacao` (início, fim, situação, resultado, erro, tentativa, chave do dia para
   não duplicar).
3. Envolver as 4 rotinas atuais (pausas, resumo, aniversários, lembrete de indicadores) e registrar a cópia diária
   do banco, sem mudar o que elas fazem.
4. Nova tentativa automática em falha (limite e intervalo), proteção contra execução duplicada, pausar/reexecutar.
5. Comandos no grupo: "automações" (situação de cada uma), "pausar resumo", "reexecutar lembrete".
6. `docs/AUTOMACOES.md` com a matriz (nome, objetivo, fonte, frequência, dependências, permissões, resultado,
   critério de sucesso, prioridade, status).
7. Testes + migração testada numa cópia do banco + conferência no grupo.

---

## 11. Decisões

**Já tomadas pelo pastor (25/10/2026):** acesso só do pastor na fase pessoal; abre neste PC e depois no celular
por rede privada; login com senha + código de 6 dígitos; n8n continua ligado.

**A decidir:**
1. **Mordomia com valores em dinheiro?** — **Decidido (28/10/2026):** mês e valor de uma pessoa quando o pastor
   pedir, cifrado e com as travas de `docs/PRINCIPIOS.md`; totais por igreja continuam sem valores. Recomendação: totais por igreja e distrito sim; valor individual só se for
   realmente necessário, cifrado, nunca para a IA externa, nunca no WhatsApp, acesso só do pastor e auditado.
   Nunca usar valor para avaliar espiritualidade ou cargo; ausência de registro não é ausência de contribuição.
2. **Nome e marca "Pastor One":** confirmar o nome e a cor de destaque (etapa D).
3. **Produto:** quando decidir comercializar, iniciar a conversa institucional (associação/união) e a parte
   jurídica (LGPD, contratos) antes da etapa K.

**Documentação permanente:** em vez de 8 arquivos novos, acrescentar só `docs/AUTOMACOES.md` (etapa A),
`docs/INTEGRACOES.md` e `docs/SEGURANCA.md` (etapa C); o roteiro é este documento; módulos e testes já estão em
`docs/ARQUITETURA.md`.
