# Cruzamento ACMS × Power BI × 7Mount e plano de sincronização

Levantamento de 24/10/2026. 7Mount ainda sem acesso (conta bloqueada por tentativas; aguardando o pastor entrar).

## 1. Quando cada fonte atualiza (o que foi observado)

| Fonte | Última atualização vista | Período dos dados | Ciclo real |
|---|---|---|---|
| **ACMS** (secretaria das igrejas) | contínuo; nossa exportação é de 24/10 | o dia em que foi exportado | **tempo real**: muda quando a secretaria lança |
| Power BI — Boletim C1S1 / Estratégico | **09/10/2026** | setembro/2026 (mês fechado) | **mensal**: fecha o mês e atualiza na 1ª quinzena do mês seguinte |
| Power BI — Boletim Integrados na Missão | **16/10/2026** | setembro/2026 (mês fechado) | **mensal**: o filtro só oferece "mês fechado" e os 12 meses anteriores; não há mês parcial |
| Power BI — DSA Ranking 7me | **24/10/2026** (hoje) | setembro/2026 | conjunto de dados **diário**, números do mês fechado |
| 7Mount | — | — | a confirmar (deve espelhar o Power BI, segundo o pastor) |

Por dentro dos indicadores há janelas móveis: Dizimistas e Ofertantes = **média de 3 meses**; Instrutores, Participação
na ES = **últimos 3 meses**; Batismos, Engajados, Estudos, Batizando, Ensinando = **últimos 12 meses**.

Conclusão: **nada disso é tempo real na origem.** Os indicadores oficiais mudam uma vez por mês (C1S1 por volta do
dia 9, BIM por volta do dia 16). O que dá para ter é: **saber no mesmo dia em que a fonte atualizar** e, entre um
fechamento e outro, **projetar** os pontos com os dados do ACMS.

⚠️ Como espectador, o pastor vê só a data da última atualização, não a agenda de atualização do conjunto de dados.
Para cravar o dia exato do ciclo, o assessor deve anotar essa data todos os dias durante 2 ou 3 meses.

## 2. Os dados estão cruzando? (ACMS local × Power BI)

| Medida | ACMS (exportação de 24/10) | Power BI C1S1 (09/10) | Power BI BIM (setembro fechado) | Leitura |
|---|---|---|---|---|
| Membros | **290** | **290** | 287 | ✅ C1S1 bate exatamente; BIM é a foto de 30/09 |
| Cornélio Procópio | 137 | — (fora da tabela) | 135 | +2 entre o fechamento e hoje |
| Santa Mariana / Sertaneja / Nova Fátima / Uraí / Congonhas | 53 / 43 / 25 / 14 / 9 | 53 / 43 / 25 / 14 / 9 | iguais | ✅ |
| Vila Independência | 9 | 9 | 8 | +1 depois do fechamento |
| Novas Gerações (10–30 anos) | 57 | — | 53 | idade calculada em 30/09; diferença provável de regra de idade ou data de corte |
| Batizados nos últimos 12 meses | 14 | — | 15 admissões (inclui profissão de fé) | ✅ próximo |
| Líderes | 110 (107 com 17+) | — | 103 | ACMS conta todo cargo; o Power BI deve contar só "oficiais" |
| Frequente + Não frequente | 201 + 36 = **237** | Atualização **240** | Atualização ~238 | hipótese: "Atualização Estimada" ≈ membros fora de "A resgatar"/"A transferir" |

**Resposta: sim, as três bases se alimentam do mesmo cadastro (ACMS).** O Power BI é uma foto do ACMS no fim do
mês; as diferenças são só o que mudou depois da foto, ou regras de contagem (idade, cargo) que ainda vamos fechar.

## 3. Hoje o assessor tem os dados em tempo real?

**Não.** Hoje:
- **ACMS**: importado **uma vez** (CSV de 24/10). Reimportar é seguro (o importador não duplica), mas depende de o
  pastor exportar e mandar.
- **Power BI**: lido **à mão** hoje, no navegador do app do Claude, com o login do pastor. O robô do WhatsApp não
  tem acesso a isso.
- **7Mount**: ainda sem leitura.

## 4. Como sincronizar (recomendação)

### Caminho recomendado: canais oficiais, sem guardar senha

1. **Assinatura de e-mail do Power BI** (botão "Assinar" nos relatórios). O Power BI manda um e-mail com a foto das
   páginas **logo depois de cada atualização dos dados**. O assessor lê só esses e-mails (Gmail com permissão de
   leitura, filtrado pelo remetente do Power BI), extrai os números com a IA de visão (a mesma que já lê o PDF da
   agenda) e grava no banco. Resultado: o assessor fica sabendo **no mesmo dia** em que a USB atualizar, e avisa no
   grupo: "Os indicadores de outubro saíram: distrito subiu para 541 pontos, Monte Moriá…".
   - Precisa: o pastor criar as assinaturas (ou autorizar que eu crie com ele) e autorizar a leitura do Gmail.
2. **ACMS**: exportação do CSV pelo pastor (ou pela secretaria) **toda semana ou a cada fechamento**, enviada no
   grupo. O assessor importa sozinho e recalcula.
3. **Pedido formal à USB/ANP** (o caminho que dá dados de verdade em tempo real):
   - acesso de leitura por API ao conjunto de dados do Power BI, ou permissão de "Exportar dados" / "Analisar no
     Excel" para o distrito;
   - perguntar à RDORVAL (7Mount) se há exportação ou API para pastores;
   - perguntar ao ACMS se há API ou exportação agendada.

### Projeção entre os fechamentos (dá para fazer já)

Com a fórmula descoberta (piso e teto de cada indicador) e o cadastro do ACMS, o assessor **calcula uma prévia
dos pontos** de cada igreja a qualquer momento, sem esperar o fechamento. Os indicadores que dependem só do
cadastro (membros, Frequentes, batismos, idade, cargos) dão para calcular direto. Os que dependem de dízimo,
chamada da ES e relatos precisam do Power BI ou de uma exportação dessas fontes.

### O que eu não recomendo

**Um robô no servidor entrando no Power BI, 7Mount e ACMS com o usuário e a senha do pastor.** Tecnicamente é
possível, mas:
- a senha institucional ficaria guardada num servidor de terceiros;
- esses sistemas têm bloqueio por tentativas e confirmação em dois fatores (o 7Mount acabou de bloquear);
- os dados são do distrito e da Associação inteira (membros, dízimos): automatizar a coleta sem autorização da
  USB/ANP pode ferir os termos de uso desses sistemas e a responsabilidade pela LGPD;
- qualquer mudança de tela quebra o robô.

Só faria sentido com autorização por escrito da USB/ANP, e mesmo assim a API oficial seria melhor.

## 4.1 O que já foi feito (24/10/2026)

- **Assinaturas criadas no Power BI do pastor** (envio "após a atualização de dados", no máximo 1 por dia):
  "Meu Assessor - C1S1 Visao Geral" (Boletim Estratégico) e "Meu Assessor - BIM Visao Geral" (Integrados na Missão).
- **E-mail de teste recebido** no Outlook institucional (eduardo.montanha@adventistas.org). Assunto: "Subscription for
  Boletim Estratégico (Visão Geral)". Traz a imagem da página em **2560×1460** (legível para a IA) e um resumo do
  Copilot. ⚠️ O resumo do Copilot troca nomes de indicadores (chamou Engajados de "comunhão"): usar a imagem, não o resumo.
- **Regra de encaminhamento para o Gmail: recusada pelo Microsoft 365 da organização** ("Permissões insuficientes").
  A política da Adventistas bloqueia encaminhamento automático para fora. Nenhuma regra ficou criada.

Próximas opções:
1. **TI da Associação/União** libera um aplicativo com permissão de leitura da caixa do pastor (Microsoft Graph,
   `Mail.Read`, só para os e-mails das assinaturas) ou libera o encaminhamento só desse remetente. É o caminho
   automático de verdade.
2. **Enquanto isso:** o pastor encaminha à mão os e-mails das assinaturas para o Gmail (cerca de 2 por mês;
   encaminhamento manual costuma ser permitido) e o assessor lê o Gmail sozinho.

- **Aplicativo "Meu Assessor" registrado** no Azure pessoal do pastor (cliente público, só Mail.Read/User.Read
  delegadas, retorno `http://127.0.0.1:8000/microsoft/retorno`) e login Microsoft pronto no assessor.
  **Resultado com a conta da igreja: "precisa de aprovação do administrador".** Pedido à TI redigido em
  `04-pedido-ti-microsoft.md`.

### Decisão do pastor (24/10/2026)

Seguir com a **conta da igreja** e a **leitura feita junto** no navegador do Claude, como na primeira vez. O caminho
da conta pessoal/Azure fica parado (o app registrado não lê nada sem aprovação da TI; o pedido fica pronto, se um dia
quiserem usar).

**Lembrete automático** (`assessor/indicadores/lembrete.py`, no agendador): no dia em que cada boletim costuma
atualizar — **C1S1 dia 9, Integrados na Missão dia 16** — o assessor avisa no grupo, uma vez por mês (ou no primeiro
dia em que o PC estiver ligado), qual mês fechado saiu e o que é preciso: abrir o Claude, Power BI logado e, se
possível, o CSV de membros do ACMS. Outubro/2026 já marcado como feito (setembro foi lido em 24/10).

### Gravação e resumo (implementado em 24/10/2026)

- Tabela `indicador_valor` (um número por mês, boletim, indicador, distrito/igreja, fonte oficial/projeção).
- Catálogo `assessor/indicadores/catalogo.py` com piso e teto do C1S1 (fórmula oficial).
- Depois de cada leitura: JSON em `app/dados/indicadores/AAAA-MM-boletim.json` e
  `python -m assessor.indicadores.leituras <json>` mostra a prévia (não grava); `... --gravar` grava e
  `... --gravar --enviar` grava e manda o resumo no grupo (desde 16/11/2026; antes gravava na hora)
  (distrito, cada indicador com meta ✅/⚠️, variação contra o mês anterior, onde há mais pontos a ganhar, igrejas,
  alerta de chamada da ES não lançada).
- No WhatsApp: "meus pontos", "7mount", "boletim", "indicadores do Power BI" mostram o último resumo.
- Setembro/2026 gravado (C1S1: 91 números; BIM: 56) e enviado ao grupo.

## 5. Estrutura no banco (desenho original) (no PC hoje, no servidor alugado depois)

| Tabela | Para quê |
|---|---|
| `indicador` | código (BIM-04, C1S1-10…), nome, definição oficial, piso, teto, fonte, boletim |
| `indicador_meta` | meta por ano (2026, 2027) e nível (distrito/igreja) |
| `indicador_valor` | período (mês), igreja, indicador, valor %, pessoas, crescimento, pontos, **fonte** (oficial/projeção), coletado em |
| `fonte_atualizacao` | fonte, data "dados atualizados em" vista, coletado em (para descobrir o ciclo real) |

Separação que o comando mestre pede: **oficial** (Power BI/7Mount) × **projeção** (cálculo do assessor) × **local**
(visitas e estudos lançados no grupo).
