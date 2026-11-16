# Auditoria da atualização mensal por e-mail (16/11/2026)

Escopo: só código, documentação e **metadados** (remetente, assunto, data) do Outlook institucional do pastor, pelas
buscas "Subscription for Boletim", "Power BI" e "BI Informativo". Nenhum e-mail foi baixado, nenhum anexo aberto,
nenhuma regra alterada. (Um clique abriu no painel de leitura o e-mail de teste de 24/10, que já estava lido.)

## 1. O que existe no código e na documentação

| Peça | Evidência | Estado |
|---|---|---|
| Lembrete por calendário (C1S1 ~dia 9, Integrados ~dia 16) | `indicadores/lembrete.py`, rotina `lembrete_indicadores` no agendador, "✅ em uso" em `docs/AUTOMACOES.md` | Funciona, **sem ler e-mail**; repete a cada 2 dias até a leitura do mês ser gravada |
| Login Microsoft (OAuth, `Mail.Read`) | `microsoft/oauth.py` (autorização, troca de código, token); `CredencialMicrosoft` | Só o login. **Nenhum código chama o Graph** (`/me/messages` não existe no repositório) |
| Leitura do e-mail | `docs/AUTOMACOES.md`: "E-mail das assinaturas do Power BI … ⏳ depende da TI" | **Não implementada**; app sem aprovação do administrador (`docs/indicadores/04-pedido-ti-microsoft.md`) |
| Encaminhamento automático ao Gmail | `docs/indicadores/03…` §4.1 | **Recusado** pelo Microsoft 365 ("Permissões insuficientes"); nenhuma regra criada |
| Monitoramento de anexos / pasta de entrada | `app/dados/entrada` existe; nenhum código a vigia (`glob` só em backups); "Importação de arquivos exportados … 📝 planejada" | **Não existe** |
| Regra do Outlook "Meu Assessor - destacar boletins Power BI" | Citada na skill `ler-indicadores` (criada em 24/10/2026) | Só destaca e marca importância; **não verificada nesta auditoria** (não alterei nem li regras) |

## 2. O que realmente chega por e-mail (Outlook, metadados)

**Assinaturas do Power BI (imagem da página):** a busca "Subscription for Boletim" achou **um único e-mail em toda a
caixa**: "Subscription for Boletim Estratégico (Visão Geral)", sáb. 24/10/2026 (o teste, dados de setembro).
Não achei nenhum de "Boletim Integrados na Missão" e nenhum depois de 24/10. O BIM foi atualizado em 11/11/2026
(visto no Power BI) e **não gerou e-mail de assinatura**. Causa **não verificada** (assinatura pausada, expirada ou
outra): exige olhar "Gerenciar minhas assinaturas" no Power BI.

**Informativo oficial "USB - BI Informativo …":** 6 e-mails listados, todos de antes de julho/2026:

| Boletim (período) | Recebido |
|---|---|
| C1S1 Outubro/2025 | 12/11/2025 |
| C1S1 December/2025 | 15/01/2026 |
| C1S1 January/2026 | 18/02/2026 |
| C1S1 March/2026 | 10/04/2026 |
| Integrados Abril/2026 | 12/05/2026 |
| Integrados Maio/2026 | 15/06/2026 |

Pelo trecho visível, são **avisos** ("os dados … estão atualizados para o período de …", "recursos que o Power BI lhe
oferece") e não trazem os números. Servem de **gatilho**, não de fonte. Lacunas: faltam meses no meio (por exemplo,
C1S1 de novembro/2025 e fevereiro/2026), e **não há nenhum depois de 15/06/2026** na busca. Não sei se o envio parou
ou se a busca não mostrou todos; **não dá para contar com esse informativo para outubro/2026**.

**Botão "Enviar agora" da assinatura BIM:** Em 16/11/2026, o pastor clicou no botão "Enviar agora" na assinatura BIM "Meu Assessor - BIM Visao Geral" no Power BI, confirmando na tela "Assinatura enviada". Nenhum e-mail chegou em 18/11/2026 (tentativa sem êxito). Causa **não verificada** (possivelmente migração da plataforma ou problema de configuração do Power BI).

## 3. O que exige exportação humana

| Fonte | Chega por e-mail? | Como entra hoje |
|---|---|---|
| ACMS | Nenhuma evidência | Exportação pelo pastor (PDF/Excel/CSV) → `importar_acms` (tem prévia), `igrejas`, `fidelidade`, `contribuicoes` |
| Minha ES | Nenhuma evidência | Excel de presença baixado pelo pastor → `escola_sabatina` |
| 7Mount | Nenhuma evidência | Leitura na tela com o pastor, para conferir o Power BI |
| Power BI (C1S1, BIM) | Só aviso/imagem, com falhas (seção 2) | Leitura na tela com o pastor → JSON → `leituras` |

Regra do projeto mantida: nenhum robô entra nos sistemas com a senha do pastor (`docs/AUTOMACOES.md`).

## 4. Importadores e a prévia

| Importador | Modo prévia (não grava)? |
|---|---|
| `pastoral/importar_acms.py` | **Sim**: só mostra os totais; grava com `--gravar` (usa `rollback`) |
| `indicadores/leituras.py` | **Não**: grava na hora ("N números gravados") e só depois mostra o resumo; `--enviar` é separado |
| `mordomia/fidelidade.py`, `mordomia/contribuicoes.py`, `pastoral/escola_sabatina.py`, `pastoral/igrejas.py` | Sem opção de prévia nos argumentos (não confirmei o `commit` de cada um) |

A skill diz "mostrar o resumo ao pastor e, **com o ok dele, gravar**", mas o `leituras.py` não tem esse passo no código.

## 5. Como poderia ser automático até a prévia (sem recriar nada)

1. **Aviso no dia certo** (já existe): `lembrete_indicadores`.
2. **Gatilho melhor que o calendário:** o próprio Power BI mostra "Dados atualizados em", e o e-mail informativo ou
   a assinatura ajudam quando chegam. Hoje, nenhum dos dois é confiável.
3. **Leitura:** continua com o pastor na tela (ou, se a TI aprovar o app, o `Mail.Read` leria só o aviso/imagem).
4. **Prévia automática:** a leitura monta o JSON e o assessor mostra o resumo **sem gravar**.
5. **Gravação e envio só com a aprovação do pastor** (`--gravar`, depois `--enviar`).

## 6. Menor correção necessária

> **Item 1 implementado em 16/11/2026** (prévia por padrão; `--gravar`; `--enviar` só com `--gravar`), com 11 testes
> sintéticos; ver `PROGRESSO.md`. **Item 2 concluído em 16/11/2026 (resultado na seção 7); o texto a seguir é o registro anterior:** no relatório do aplicativo, os menus Arquivo,
> Compartilhar, Exportar e "…" não têm "Assinar", e `app.powerbi.com/settings/subscriptions` não existe. Falta achar
> onde as assinaturas foram criadas em 24/10 (o botão "Assinar" não aparece nessa tela).

1. **Dar ao `leituras.py` o mesmo contrato do `importar_acms.py`:** sem `--gravar`, executa tudo numa transação,
   mostra o resumo e faz `rollback`; com `--gravar`, grava; `--enviar` só com `--gravar`. É a única lacuna que
   contradiz a regra "gravar só com a aprovação". Pequena, com teste fictício, reaproveitando o padrão existente.
2. Conferir no Power BI se as duas assinaturas ("Meu Assessor - C1S1 Visao Geral" e "… BIM Visao Geral") estão
   ativas; sem isso, o e-mail de assinatura não serve nem de gatilho.
3. **Não** criar leitura de e-mail, vigia de pasta nem robô agora: dependem da TI ou do e-mail confiável, que hoje
   não existe. Registrar no `IDEIAS.md` para quando a TI responder.

## 7. Assinaturas do Power BI: verificação em 16/11/2026 (só leitura)

Como chegar: no e-mail de 24/10/2026 (Outlook, "Manage subscription", que aponta para `app.powerbi.com`), que abre a
página oficial de assinaturas do Power BI (Configurações → Notificações → Assinaturas do Power BI).

| Item | "Meu Assessor - C1S1 Visao Geral" | "Meu Assessor - BIM Visao Geral" |
|---|---|---|
| Existe | Sim | Sim |
| Status | **Ativado** | **Ativado** |
| Relatório de origem | Boletim Estratégico | Boletim Integrados na Missão |
| Página | Visão Geral | Visão Geral (pela lista; detalhe não expandido) |
| Frequência | "Sempre que os dados forem atualizados, no máximo uma vez por dia, começando em sábado, 24/10/2026" | Idem |
| Destinatário | O próprio pastor (assinante); como visualizador, não adiciona outras pessoas | Idem |
| Proprietário / local | Eduardo Montanha de Mello / workspace "USB - Eclesiástico" | Idem |
| Estado | "Estado a partir de 24/10/2026, 19:27" (estado do relatório guardado na criação) | "Padrão" |
| Resumo do Copilot | Ativado | **Desativado** |
| Anexo do relatório completo | Nenhum | Nenhum |

Aviso do Power BI: "As assinaturas estão migrando para uma nova plataforma… nenhuma ação é necessária"; os e-mails
passarão a mostrar o proprietário como remetente.

**"Última execução":** o Power BI **não mostra** esse campo. A única evidência de envio é o e-mail de 24/10/2026
19:29 (C1S1). Do BIM **não há nenhum e-mail na caixa**.

**Leitura dos fatos:**
- **C1S1:** a ausência de e-mails novos é esperada. O relatório continua com "Dados atualizados em 09/10/26", anterior
  à criação da assinatura; não houve atualização depois, logo, nada a enviar.
- **BIM:** o relatório mostra "Dados atualizados em 11/11/26", depois da criação (24/10), e a assinatura estava
  ativa, mas **não chegou e-mail**. É a única falha **não explicada**. Causas possíveis, **nenhuma verificada**: o
  "Dados atualizados em" do aplicativo não é o evento de atualização do modelo que dispara a assinatura; a migração
  de plataforma; entrega em outro lugar (a busca cobriu "Todas as pastas").

**Registros do projeto (sem alterar):** `docs/indicadores/03…` §4.1 cita as duas assinaturas, criadas em 24/10, com
envio "após a atualização dos dados, no máximo 1 por dia" (confere com a tela). `lembrete.py` guarda o assunto esperado
do e-mail. O app Microsoft (`microsoft_client_id`) existe na configuração, mas sem aprovação da TI e sem leitura de e-mail.
Nenhum registro do projeto guarda "última execução" das assinaturas.

**Como restaurar a atualização mensal, se falhar** (nada foi feito):
1. **Hoje, sem depender de e-mail:** o fluxo atual continua valendo (lembrete do assessor → leitura com o pastor →
   prévia → `--gravar`). Para outubro/2026, o BIM já pode ser lido; o C1S1 depende do Power BI publicar outubro.
2. **Testar a assinatura do BIM:** o botão "Enviar agora" da própria assinatura manda **um** e-mail ao pastor e mostra
   se a entrega funciona. Não foi usado (envia e-mail); precisa de autorização.
3. Se o teste funcionar mas o envio automático não vier: perguntar à equipe do BI da USB qual atualização dispara as
   assinaturas (o relatório do aplicativo pode não refletir o modelo do workspace "USB - Eclesiástico").
4. Se o teste falhar: recriar/ajustar a assinatura (com autorização) ou voltar ao encaminhamento manual para o Gmail.
5. Mesmo com e-mail funcionando, ele só serve de **gatilho/imagem**; o assessor não lê e-mail sem aprovação da TI.
