# Meu Assessor v2 — Diagnóstico e plano (Fase 0)

Resposta ao PROMPT MESTRE de 24/10/2026. Plano aprovado pelo pastor em 24/10/2026 ("fase 1 — pode cruzar tudo
com ACMS e Power BI").

### Andamento

**Fase 1 enxuta — entregue em 24/10/2026** (179 testes):
- Consultas cruzadas por voz/texto: ficha da igreja ("como está Sertaneja"), visão do distrito, índice por igreja
  ou distrito ("quantos dizimistas em Uraí", "como estão os batismos"), boletim ("meus pontos"). Toda resposta
  termina com a data de referência de cada fonte. Módulo `assessor/indicadores/painel.py`.
- Cruzamento ACMS × Power BI: frequentes no ACMS × engajados no Power BI (quem é frequente mas não dizima 4 vezes)
  e alerta de Comunhão/Missão em 0% com frequentes (chamada da ES não lançada).
- `lote_importacao` (data de referência de cada importação), `membro_historico` (diferenças a cada reimportação do
  ACMS, nada se perde) e `log_auditoria` (cada consulta: ação e escopo, sem conteúdo).
- Hierarquia DSA → USB → ANP → distrito Cornélio Procópio, com as 7 igrejas ligadas.
- Ajuste do plano: em vez de `org_id` em cada tabela, o isolamento usa a hierarquia já existente
  (membro → igreja → distrito → associação), que basta enquanto o assessor é de um pastor só.

**Depois da Fase 1 (24 a 25/10/2026):**
- Fidelidade no dízimo e na oferta (ACMS), por igreja, classificação e pessoa (🔒, auditada, sem valores), com as
  categorias do Power BI: recorrente (8–12 meses), sazonal (4–7), pontual (1–3) e não dizimista.
- Escola Sabatina: lista por pessoa do Minha ES (Cornélio Procópio) e presença/participação de todas as igrejas
  pelo Power BI; "quem devo reclassificar" cruzando ES, dízimo e classificação.
- Tudo por igreja (regra do pastor): ficha da igreja e visão do distrito com uma coluna por igreja.
- Indicadores do C1S1 e do Integrados unificados: o que se repete vale o boletim mais atualizado.

**Consolidação (25/10/2026), sem mudar o que o pastor vê** (214 testes; respostas reais comparadas antes e depois):
1. Porta de entrada segura: código secreto no webhook e portas só para este computador.
2. Peças comuns (`assessor/comum.py`): meses, porcentagens, nomes, buscas de igreja e de pessoa.
3. Dados separados do texto: funções `dados_*` (prontas para o aplicativo) e `*_whatsapp.py` (texto do grupo).
4. Indicadores ligados à igreja do cadastro (`indicador_valor.igreja_id`), preparando a mudança de distrito.
5. Arrumação: uma pasta de dados só e cópia diária automática do banco (restauração testada).
6. Documentação em dia (README, Arquitetura e este andamento).

**Próximos passos:** aplicativo visual sobre os `dados_*` (mantendo o WhatsApp como canal de comando); na
mudança de distrito em 2027, registrar o "distrito atual" para as igrejas novas terem prioridade e as antigas
virarem histórico.

**Informações do pastor (24/10/2026):** os dados da Escola Sabatina e do 7Mount virão em breve. Dízimos e ofertas:
o pastor tem acesso e permissão (relatórios do ACMS e Power BI). A Fase 4 pode começar quando os relatórios
chegarem, mantendo as regras de proteção (valores individuais nunca vão para a IA externa, acesso restrito e
auditado, valores em `Numeric`).

---

## A. Diagnóstico do repositório atual

### O que existe e funciona (testado, 172 testes automatizados)

| Área | O que tem | Onde |
|---|---|---|
| Canal | WhatsApp (Evolution/Baileys), grupo privado único, texto e áudio (Whisper), deduplicação, sem loop | `canais/`, `processamento.py` |
| IA | Coordenador com intenções, atalhos, comandos em linguagem livre, instruções ensinadas, temperatura 0 | `agentes/coordenador.py`, `comandos.py` |
| Agenda | Google Calendar (OAuth, PKCE), 4 categorias, rotina adaptada ao itinerário, pausas, conflitos, resumo das 06:30 | `agenda/`, `google/` |
| Documentos | PDF da agenda ANP e itinerário (texto + visão gpt-4o), versões, revisão humana, sincronização sem duplicar | `anp/`, `agentes/institucional.py` |
| Membros | Importação ACMS (291 pessoas, 261 cargos), busca por nome, cargo, igreja, classificação | `pastoral/importar_acms.py`, `agentes/membros.py` |
| Aniversários | Lista diária, felicitação no modelo do pastor, envio só com aprovação, conferência de WhatsApp | `pastoral/aniversarios.py`, `contatos.py` |
| Visitas e estudos | Registro por frase livre, detalhes sensíveis cifrados, quem está sem visita, estudos com lição e status, relatório do mês | `agentes/acompanhamento.py` |
| Indicadores oficiais | Catálogo C1S1/BIM, fórmula 7Mount, gravação mensal, resumo no grupo, lembrete dia 9/16 | `indicadores/` |
| Finanças **pessoais** do pastor | Ganhos/gastos dele (não é mordomia da igreja), planilha Google | `agentes/registro.py` |
| Segurança | Segredos no `.env`, tokens e dados sensíveis cifrados (Fernet), confirmação para ações sensíveis | `seguranca.py`, `confirmacoes.py` |

### Banco atual (Postgres, 22 tabelas)
`org_unidade`, `igreja`, `membro`, `lider`, `visita`, `estudo_biblico`, `envio_aniversario`, `sugestao_contato`,
`indicador_valor`, `calendario`, `rotina_item`, `pausa_rotina`, `evento_anp`, `agenda_fonte`, `documento`,
`registro` (finanças pessoais), `mensagem`, `execucao_agente`, `confirmacao_pendente`, `preferencia`,
`credencial_google`, `credencial_microsoft`.

### O que falta para o PROMPT MESTRE

- **Usuários, papéis, permissões e login.** Hoje existe um único usuário implícito: quem escreve no grupo
  autorizado. Não há painel web.
- **Multi-instituição (tenant).** `org_unidade` já modela Divisão → União → Associação → Distrito → Igreja, mas
  nenhuma tabela tem isolamento por instituição.
- **Histórico temporal do membro.** A reimportação do ACMS atualiza o registro; não guarda a versão anterior nem
  transferências.
- **Participação** (presença em culto/ES, pequenos grupos), **unidades da ES**, **discipulador × acompanhado**,
  **interessados separados de membros**, **batismos como registro próprio**, **integração 30/90/180/365**,
  **metas**, **alertas configuráveis**, **trilha de auditoria completa**.
- **Mordomia (dízimos e ofertas por membro):** nada existe, e é bom que não exista sem autorização formal.

### Riscos

1. **Hospedagem:** tudo roda no PC do pastor (Docker). PC desligado = assessor parado. Sem backup automático
   (só cópias manuais em `app/dados/backups`). A VPS no Brasil está planejada.
2. **IA externa (OpenAI):** hoje nomes de membros e trechos de conversa vão no prompt para entender o pedido. Para
   dados financeiros individuais isso **não pode** acontecer. É preciso uma regra de minimização: a IA só entende
   o pedido; a resposta é montada pelo código com o banco.
3. **Dados da instituição:** o ACMS, o Power BI e o 7Mount pertencem à Associação/União. Importar dados de
   dízimo por pessoa exige autorização formal e base legal (LGPD, dado religioso e financeiro).
4. **Escopo:** multi-instituição com papéis para várias igrejas, distritos e associações é o desenho de um
   produto institucional (aproxima-se do Pastor One). Se o Meu Assessor continuar sendo o assistente de um
   pastor, a recomendação é deixá-lo **pronto para multi-instituição no banco**, sem construir agora a
   administração completa de vários tenants.
5. **Fontes externas sem API:** Power BI (leitura junto com o pastor), 7Mount (acesso bloqueado no momento), ACMS
   (exportação CSV manual). Os dados são tão atuais quanto a última exportação ou leitura.

### Reaproveitamento

`org_unidade`/`igreja` (hierarquia), `membro`/`lider` (cadastro e cargos), `visita`/`estudo_biblico`
(cuidado e discipulado), `indicador_valor` (vira `metric_snapshots`), `confirmacao_pendente` (aprovação de ações),
`execucao_agente`/`mensagem` (base da auditoria), pipeline de leitura de PDF/imagem, agendador, coordenador de IA.

---

## B. Matriz de funcionalidades: existentes × novas

Legenda: ✅ existe · 🟡 parcial · ⬜ novo · 🔒 depende de autorização externa

| Módulo | Situação | O que já existe | O que entra |
|---|---|---|---|
| 1 Cadastro de membros | 🟡 | ACMS importado, contatos, igreja, batismo, classificação, deduplicação por nome+nascimento | ID interno imutável exposto, histórico temporal, transferências, ingresso/modalidade, endereço, núcleo familiar, responsável pelo registro |
| 2 Vida espiritual e participação | ⬜ | — | registros de presença (culto, ES, PG, eventos), "ausência confirmada" ≠ "sem dado", evolução mensal |
| 3 Discipulado e missão | 🟡 | estudos bíblicos com lição/status | vínculo discipulador×acompanhado, duplas missionárias, PGs, ações e projetos |
| 4 Liderança e departamentos | 🟡 | 261 cargos do ACMS por pessoa e igreja | mandatos e histórico, treinamentos, cargos vagos, painel de cobertura |
| 5 Escola Sabatina | ⬜ | (só os % oficiais do Power BI) | unidades, professores, presenças, projetos |
| 6 Mordomia cristã | ⬜ 🔒 | — (o `registro` atual é finança **pessoal** do pastor e continua separado) | lançamentos em BRL (Decimal), importação, conciliação, regularidade, agregados, acesso restrito |
| 7 Cuidado e visitação | 🟡 | visitas feitas, sigilo, quem está sem visita | solicitações, status, prioridade, retorno agendado, encaminhamentos, pendentes |
| 8 Famílias e ciclos de vida | 🟡 | aniversários com aprovação | núcleos familiares consentidos, aniversário de casamento, proteção de menores |
| 9 Integração e retenção | ⬜ | — | trilha pós-batismo 30/90/180/365 dias |
| 10 Evangelismo e batismos | 🟡 | estudo com status "batismo" | cadastro de interessados, etapas, batismos previstos/realizados, pós-batismo |
| 11 Indicadores 7Mount/ACMS/Cada Salvando | 🟡 | catálogo C1S1/BIM, fórmula oficial, gravação mensal, resumo, lembrete | metodologia versionada por ano/fonte, metas, importação CSV/XLSX, projeção separada, **Cada Salvando (sem documentação ainda)** |
| 12 Alertas e automações | 🟡 | resumo diário, aniversários, pausas, lembrete de indicadores | alertas configuráveis: integração pendente, visitas vencidas, estudos parados, metas, cadastro desatualizado |
| 13 Painel executivo | ⬜ | (resumos no WhatsApp) | painel web com visões geral, operacional, estratégica e financeira agregada |
| 14 Relatórios | 🟡 | relatório pastoral do mês, resumos de indicadores | diário/semanal/mensal, exportação CSV/XLSX/PDF com permissões |
| 15 Arquitetura, LGPD, governança | 🟡 | cifragem, segredos fora do Git, confirmação de ações | usuários/papéis/escopos, auditoria completa, backup, retenção, base legal por categoria |
| 16 Integrações e calendários | ✅/🟡 | Google Calendar e Planilhas, PDF ANP, WhatsApp | conectores desacoplados, trilha de alterações, outras agendas institucionais |

---

## C. Esquema de banco e migrações propostas

Princípios: **só migrações aditivas** (nenhuma tabela apagada ou renomeada; nomes em português, como o resto do
projeto), toda migração com `downgrade`, chaves estrangeiras e índices, `org_id` (instituição) nas tabelas novas.

### Estrutura e acesso (Fase 1)
| Tabela nova | Campos principais | Observação |
|---|---|---|
| `usuario` | id, nome, email, telefone_wa, ativo, criado_em | o pastor é o usuário 1; o grupo do WhatsApp fica ligado a ele |
| `papel` / `permissao` / `papel_permissao` | código do papel, código da permissão (ex.: `membros.ler`, `financas.individual.ler`) | papéis na seção D |
| `atribuicao_papel` | usuario_id, papel_id, escopo_tipo (igreja/distrito/associação), escopo_id, início, fim, concedido_por, justificativa | escopo hierárquico |
| `concessao_acesso_dado` | usuario_id, categoria (financeiro_individual…), escopo, base_legal, documento, validade | para dados restritos |
| `log_auditoria` | quando, usuario_id, ação, entidade, entidade_id, escopo, justificativa, ip/canal | sem conteúdo sensível |
| `org_id` em `igreja`, `membro`, `lider`, `visita`, `estudo_biblico`, `indicador_valor` | coluna nova com padrão = distrito atual | migração aditiva, preenchida com o distrito de Cornélio Procópio |

### Membros e participação (Fases 1–2)
| Tabela nova | Campos principais |
|---|---|
| `membro_historico` | membro_id, campo, valor_antigo, valor_novo, fonte, responsável, quando (cada reimportação do ACMS grava diferenças) |
| `vinculo_membro` | membro_id, igreja_id, tipo (batismo, profissão de fé, carta), entrada, saída, motivo, status |
| `transferencia` | membro_id, origem, destino, data, status |
| `familia` / `familia_membro` | núcleo, papel na família, consentimento |
| `registro_presenca` | membro_id ou interessado_id, atividade (culto, ES, PG, evento), data, presente/ausente_confirmado, responsável |
| `unidade_es` / `unidade_es_membro` | classe, professor, membros, período |
| `departamento` e `mandato` (estende `lider`) | início/fim, histórico; `treinamento` e `treinamento_participante` |
| `vinculo_discipulado` | discipulador_id, acompanhado (membro ou interessado), início, fim, tipo |
| `solicitacao_visita` (estende `visita`) | pedido, prioridade, status, retorno agendado, encaminhamento |
| `etapa_integracao` | membro_id, marco (30/90/180/365), previsto, concluído, responsável |

### Evangelismo e indicadores (Fase 3)
| Tabela nova | Campos principais |
|---|---|
| `interessado` | nome, contato, origem, responsável, igreja, consentimento (separado de `membro`) |
| `registro_batismo` | pessoa, data, modalidade, igreja, oficiante, estudo de origem |
| `definicao_indicador` | código, nome, fonte (C1S1, BIM, ACMS, Cada Salvando, interno), **ano da metodologia**, fórmula, piso/teto, base, documento de origem, status (oficial/pendente de documentação) |
| `meta` | indicador, ano, escopo, valor, fonte |
| `indicador_valor` (existente) | ganha `definicao_id` e `tipo` = oficial / manual / projeção / estimativa |
| `lote_importacao` | arquivo, fonte, data de referência, responsável, linhas lidas/aceitas/recusadas, relatório de inconsistências |

### Mordomia (Fase 4, só com autorização)
| Tabela nova | Campos principais |
|---|---|
| `contribuicao` | id único, membro_id, igreja_id, data_efetiva, competência, tipo (dízimo/oferta) e subtipo, **valor `Numeric(14,2)`**, moeda BRL, canal, referência externa, status (confirmado/pendente/estornado/cancelado), lote_id |
| `contribuicao_historico` | alterações e estornos sem apagar o original |
| `lote_contribuicao` / `conciliacao_contribuicao` | importação, duplicidades, não conciliados |

Os valores ficam **cifrados ou em schema separado**, com acesso só por permissão; o perfil pastoral comum não
consulta essas tabelas.

### Alertas (Fase 5)
`regra_alerta` (tipo, parâmetros, usuário, frequência, canal) e `alerta_emitido` (quando, para quem, status).

---

## D. Matriz de permissões

| Papel | Membros e pastoral | Visitas (sigilo) | Indicadores oficiais | Mordomia agregada | Mordomia individual | Exportar |
|---|---|---|---|---|---|---|
| Pastor distrital | ler/editar no distrito | ler; detalhes cifrados só com pedido explícito | ler | ler, se autorizado pela Associação | **não**, salvo concessão formal registrada | sim, com registro |
| Secretário(a) da igreja | ler/editar na igreja | não | ler da igreja | não | não | só cadastro |
| Tesoureiro(a) da igreja | ler básico na igreja | não | ler da igreja | ler da igreja | **ler da igreja, com concessão formal** | só financeiro, com registro |
| Ancião / líder de departamento | ler na igreja ou departamento (contato e cargo) | não | ler agregados da igreja | não | não | não |
| Associação (departamental/administração) | agregados dos distritos | não | ler todos os distritos | ler agregados | conforme política da Associação | sim, com registro |
| Auditor | — | — | — | — | — | lê `log_auditoria` |

Regras para finanças individuais:
- acesso só com `concessao_acesso_dado` válida (quem autorizou, base legal, validade);
- toda consulta grava `log_auditoria` com justificativa;
- nunca enviar valores individuais para a IA externa: a IA só entende a pergunta e o código responde;
- agregados com menos de **5 pessoas** são suprimidos ("grupo pequeno demais"), para impedir inferência individual;
- exportação financeira só pelo papel autorizado, com marca d'água de quem exportou e quando.

---

## E. Fórmulas, definições e fontes dos indicadores

### Oficiais já documentados (fonte: Power BI da USB, lido em 24/10/2026; detalhes em `docs/indicadores/`)
- **7Mount (C1S1):** `pontos = 1000 × (valor − piso) ÷ (teto − piso)` limitado a 0–1000; geral = média simples
  dos 12; distrito = média simples das congregações. Faixas publicadas no próprio relatório:
  B. Quantidade 3–10%, B. Qualidade 20–50%, Engajados 20–60%, Líderes 60–95%, Novas Gerações 10–50%,
  Dizimistas 20–50%, Ofertantes 10–40%, Comunhão 50–80%, Missão 40–70%, Estudos 10–50%, Batizando 10–30%,
  Ensinando 15–50%. Conferida com os números reais (diferença constante de ~0,6 p.p.).
- **Boletim Integrados na Missão:** definições oficiais dos 6 indicadores com pontos e das medidas de apoio
  (códigos BIM-00 a BIM-16). **Faixas de pontuação não publicadas → pendente de documentação.**
- **Montes/níveis:** observado Sinai(1) ~300s, Nebo(2) ~400s, Moriá(3) ~500s, Carmelo(4) ~600s.
  **Hipótese, não confirmada.**
- **Cada Salvando:** **sem documentação.** Fica pendente até recebermos a definição oficial.
- **Metodologia por ano:** as faixas e definições de 2026 ficam gravadas como versão 2026. Se 2027 mudar,
  entra como nova versão, sem misturar.

### Internos (calculados pelo assessor, sempre rotulados como "cálculo interno")
| Indicador | Fórmula |
|---|---|
| Regularidade de dízimos | meses com ≥1 dízimo confirmado ÷ meses elegíveis avaliados × 100 |
| Regularidade de ofertas | meses com ≥1 oferta confirmada ÷ meses elegíveis avaliados × 100 |
| Frequência de contribuições | nº de lançamentos confirmados (diferente de meses com participação) |
| Média mensal | total ÷ meses do período, dizendo se inclui meses sem registro |
| Crescimento líquido | (batismos + profissões de fé + cartas recebidas) − (cartas enviadas + falecimentos + exclusões) |
| Retenção de novos membros | batizados no período ainda ativos após 12 meses ÷ batizados no período |
| Cobertura de visitas | membros visitados no período ÷ membros ativos |
| Cobertura de integração | marcos 30/90/180/365 concluídos ÷ previstos |
| Projeção de pontos 7Mount | fórmula oficial aplicada a números internos → rótulo **projeção** |

Nenhum índice será chamado de "fidelidade" a não ser o oficial (Fidelidade Institucional da USB, com a definição
dela). O resto é "participação registrada" ou "regularidade de registros".

---

## F. Plano por fases, esforço e testes

Esforço em **sessões de trabalho** (uma sessão ≈ uma tarde de trabalho conjunto).

| Fase | Entrega | Esforço | Testes |
|---|---|---|---|
| **0** | Este diagnóstico e plano | feito | — |
| **1** | Usuários, papéis e escopos; `org_id`; auditoria; histórico do membro (ACMS reimportado gera diferenças); vínculos e transferências; **consultas rápidas por voz/texto** sobre membros e indicadores com "data de referência" em toda resposta | 3–4 | migração sobe e desce; autorização por papel e escopo; reimportação sem perda; perguntas de exemplo |
| **2** | Presença, ES, liderança com mandatos e treinamentos, discipulado, solicitações de visita, integração 30/90/180/365 | 4–5 | ausência confirmada × sem dado; cobertura; sigilo das visitas |
| **3** | Interessados, batismos, metodologia versionada, metas, importação CSV/XLSX com relatório de inconsistências, projeção 7Mount | 3–4 | importação com dados fictícios, reconciliação, oficial × projeção nunca misturados |
| **4** 🔒 | Mordomia restrita: lançamentos Decimal, estornos, duplicidades, regularidade, agregados com supressão de grupos pequenos | 4–5 (só após autorização) | valores exatos, estorno, duplicidade, contagem × meses, permissão negada, sem envio à IA |
| **5** | Painel web (login), relatórios e exportações, alertas configuráveis, integrações desacopladas | 5–7 (precisa da VPS) | interface, exportação respeita permissão, alertas sem dado sensível |
| **6** | Segurança, backup automático, piloto e preparação para escala | 2–3 | restauração de backup, testes de acesso, revisão LGPD |

**Recomendação de ordem:** fazer primeiro a **Fase 1 enxuta** (consultas rápidas, histórico do ACMS, `org_id` e
auditoria) e a **Fase 3** dos indicadores, porque atendem já o seu pedido de dados rápidos por comando. O painel
web (Fase 5) depende da VPS. A mordomia (Fase 4) só depois da autorização.

---

## G. Autorizações, documentos e dados necessários

| # | Item | Quem fornece | Para quê |
|---|---|---|---|
| 1 | **Aprovação deste plano** e da ordem das fases | Pastor | começar a Fase 1 |
| 2 | Decisão: Meu Assessor fica **pessoal do pastor (pronto para multi-instituição)** ou já vira **plataforma para outros usuários** | Pastor | define o tamanho da Fase 1 e da Fase 5 |
| 3 | **Exportação completa do ACMS** (CSV) com todos os campos disponíveis: ingresso, modalidade, transferências, unidade da ES, família; e a rotina de exportação (semanal ou mensal) | Pastor / secretaria | cadastro, histórico, crescimento líquido |
| 4 | Permissão de **"Exportar dados"** no Power BI, ou exportações dos boletins | Pastor / USB | importação automática em vez de leitura na tela |
| 5 | **Desbloqueio do 7Mount** (aguardar o tempo ou pedir à RDORVAL/secretaria) | Pastor | cruzar com o Power BI |
| 6 | **Documentação oficial** das faixas do BIM, das regras dos montes e do **Cada Salvando** | Associação/USB | indicadores sem chute |
| 7 | **Autorização formal da Associação** para dados de dízimos/ofertas por membro: quem é o controlador, base legal (LGPD), quais perfis podem ver, retenção | ANP (tesouraria/jurídico) | só então a Fase 4 |
| 8 | Fonte dos **dados de dízimo** (relatório da tesouraria, ACMS financeiro ou Power BI "Análise Doações") e formato | Tesouraria | importação |
| 9 | Fonte da **chamada da ES** (quiz, cartão ou app) | Associação | módulo 5 |
| 10 | **VPS no Brasil** (escolha e contratação) | Pastor | sistema ligado 24h, painel web, backup |
| 11 | Pedido de aprovação do app Microsoft (`docs/indicadores/04-pedido-ti-microsoft.md`), se quiser leitura automática dos e-mails do Power BI | TI da Associação | automação dos boletins |

Nada de migração, importação de dado real novo, integração externa, envio de mensagem ou publicação será feito
sem a sua aprovação explícita para aquele item.
