# ACMS — catálogo de consultas e cobertura do Meu Assessor

Levantado em 16/11/2026, na sessão do próprio pastor (perfil Pastor Distrital, ACMS 2.754.0), só com leitura de
**menus, formulários, filtros e opções**. Nenhum relatório foi gerado, nenhum arquivo foi baixado, nenhuma ficha
pessoal, dado disciplinar ou financeiro foi lido ou copiado. A sessão do ACMS abre numa igreja por vez (no
levantamento estava em "Vila Independência"); os relatórios têm a opção "Listar todo Distrito".

> Este catálogo descreve o que a tela oferece. O que **não** foi aberto aparece como "não verificado".

## 1. "Novo na fé" no ACMS

O ACMS **não tem um relatório nem um campo chamado "novo na fé"**. Não existe filtro salvo com esse nome (os
filtros salvos estão na seção 4). O que ele guarda é a **Data de Batismo** de cada membro, mais o tipo de entrada
no relatório de Movimento (Batismo, Rebatismo, Profissão de Fé).

Os boletins oficiais (Power BI, Integrados na Missão) usam o mesmo critério: *"batismos, rebatismos e profissões de
fé nos últimos 12 meses"* e "Novos Conversos" (17 no distrito em outubro/2026). O Meu Assessor adota a mesma regra:

> **Novo na fé = membro com Data de Batismo nos últimos 12 meses** (janela de `meses`, padrão 12, dia inicial
> incluído).

Diferenças conhecidas em relação ao Power BI: o Power BI fecha por **mês**; o Meu Assessor conta de **hoje para
trás**. Os números podem diferir em quem foi batizado no mês em curso ou no mês limite.

Para comparar uma igreja com o ACMS, a forma oficial é: Relatórios → Membro → Filtro temporário → *Data de Batismo*
(ou *Ano de batismo*), ou Relatórios → Movimento → tipos Batismo/Rebatismo/Profissão de Fé no período
(variante "Tempo de Batismo").

## 2. Catálogo de menus e relatórios

Formatos: **PDF** = "Arquivo .pdf" (abrir em nova aba ou baixar); **Excel** = opção "Excel" no formulário.
"Distrito" = marca "Listar todo Distrito". "Por igreja" = marca "Nova página por igreja".

### 2.1 Membros e igrejas

| Tela (rota) | O que oferece | Formatos / abrangência |
|---|---|---|
| Painel inicial (`/Dashboard`) | Membros ativos, entradas no ano, transferências (entrada, saída, solicitadas pelo membro no 7me), publicações (desaparecimento, expiradas), Classificação (GER). **Também mostra saldos de caixa e bancos (🔒 não copiar).** | Só tela, da igreja aberta |
| Membro → Pesquisar / Novo (`/Membership/Member`) | Busca e ficha do membro. | Só tela |
| Membro → Edição em Lote (`/Membership/BatchUpdatePerson`) | **Escrita.** Fora do escopo do Meu Assessor. | — |
| Membro → Transferências (`/Membership/TransferMemberPanel`) | Painel de transferências. Não verificado em detalhe. | Tela |
| Membro → Desaparecidos (`/Membership/Missing`) | Publicações de desaparecimento. Não verificado em detalhe. | Tela |
| Membro → Classificação GER (`/Membership/Memberclassification`) | Lista Nome, Filiação, Classificação atual; filtro por classificação (inclui "Sem classificação"); 50/100/200 por página; botão "Iniciar classificação" (**escrita**, não usado). | Tela e PDF |
| Igreja → Pesquisar / Novo (`/Church`) | Cadastro de igrejas. Não verificado em detalhe. | Tela |
| Igreja → Oficiais Igreja/Grupo (`/RoleMember`) | Cargos e oficiais. | Tela |
| Igreja → Escola Sabatina / Pequenos Grupos (`/persongrouping/...`) | Cadastro de classes e pequenos grupos. Não verificado em detalhe. | Tela |
| Igreja → Agenda 7me (`/agenda/agenda`), Contatos (`/Contacts`) | Não verificados. | — |
| Auditoria (`/Auditing/...`) | Assinar auditoria, status de auditoria (tesouraria). **Escrita/assinatura**: fora do escopo. | — |

### 2.2 Relatórios de membros

| Relatório (rota) | Variantes, filtros e campos | Formatos / abrangência |
|---|---|---|
| **Membro** (`/Membership/MemberReport`) | 17 variantes: Lista de Membros; Data de Nascimento; Dados Básicos; Endereço e Dados Pessoais; Endereço e Contato; Endereços de e-mail; Ficha de Inscrição; Aniversariantes; Aniversariantes com Contato; Nomes com Fotos; Ficha em Branco; Membros por Igreja/Situação Atual; Etiqueta; País de Nascimento; **Por Tag**; Ficha Reduzida; Ficha em Branco Reduzida; **Último Movimento**. Opções: ordenar (Aniversário, Bairro, CEP, Data anivers. de batismo, **Data de Batismo**, Data de Nascimento, Endereço, Nome, Sobrenome), Tipo de Pessoa, **Status** (Em Censura, Em Transferência, Publicados em Desaparecimento, Já passaram pela igreja, Removidos por desaparecimento, Removidos por disciplina), filtros salvos e filtro temporário (seção 3). | PDF (Excel não visto). Distrito e por igreja |
| **Famílias** (`/Membership/FamilyReport`) | Lista de famílias; total de famílias por entidade. | PDF ou Excel. Distrito e por igreja |
| **Estatísticas** (`/report/StatisticsMember`) | Origem "Membros" ou "Movimentos"; escolha do relatório estatístico. | PDF ou Excel. Distrito |
| **Atualização de Membros** (`/Report/PersonRecordChanges`) | Registros criados, editados ou ambos, num período. | PDF ou Excel |
| **Movimento** (`/Report/Movement/MovementMember`) | Período inicial e final; "Considerar apenas o último movimento"; **entradas**: Batismo, Rebatismo, Profissão de Fé, Transferência Entrada, Ajuste Entrada; **saídas**: Desaparecimento, Remoção, Falecimento, Transferência Saída, Ajuste de Saída. 8 variantes: Movimentos no Período, **Batizado Por**, Cadastrado por, Endereço, **Instrutor Bíblico**, Nomes/Endereços/Contatos, Ordem Alfabética Geral, **Tempo de Batismo**. | PDF ou Excel. Distrito |
| **Análise de Movimentos** (`/Membership/MovementAnalysisReport`) | Abre direto, sem formulário. Conteúdo não verificado. | PDF |
| **Oficiais de Igreja** (`/Membership/ChurchOfficialReport`) | Sem filtros. | PDF |
| **Relatório Integrado** (`/Report/IntegratedReport`) | "Relatório" ou "em branco"; período inicial e final; todos os departamentos; distrito. | PDF. Distrito |
| Escola Sabatina, Estatística de ES, Cartão de Apontamentos, Pequenos Grupos, Estatística de PG | Não abertos em detalhe. A presença da ES vem hoje do Minha ES. | — |

### 2.3 Financeiro (🔒 sensível: só nomes de menu, nada foi aberto)

Movimento Financeiro; Resumo Mensal; Saldo dos Departamentos; Extrato de Departamento; Recibos de Dízimos e
Ofertas; Relatório Anual de Dizimistas e Ofertantes; Entradas Distritais; Comparativo de Entradas; Despesa; Guia de
Remessa; Extrato do Dizimista e Ofertante; **Fidelidade da Igreja**; Etiqueta para Envelope; Classificação Contábil.
Só o módulo restrito de mordomia pode usar (regra do pastor); não entra no cérebro nem em documento do projeto.

## 3. Campos do filtro temporário (relatório Membro)

Ano de batismo · Ano de nascimento · Autenticação de 2 fatores · **Batizado por** · CEP · Cidade · **Classificação
(GER)** · Como conheceu a IASD · Como estudou a Bíblia · Complemento · Consentimento · CPF · **Data de Batismo** ·
Data de Casamento · Data de Nascimento · Deficiência ou condição especial · E-mail · Endereço · UF do endereço · UF
do nascimento · Estado civil · Ficha de Registro de Candidato · Foto · Grau de instrução · Idade · **Igreja de
Batismo** · **Instrutor bíblico** · Local de nascimento · Mês de nascimento · Nome · Nome da mãe · Nome de usuário ·
Nome do pai · O que mais contribuiu para a decisão · Observações · Oficiais de Igreja · País de nascimento ·
Profissão · Proteção · Religião anterior · RG · Sexo · Tags · Telefone celular · Último nome · Usuários da aplicação.

Campos **sensíveis** (o Meu Assessor não deve importar sem autorização específica): CPF, RG, nome da mãe e do pai,
observações, proteção, deficiência, consentimento, religião anterior, status de censura/disciplina/desaparecimento.

## 4. Filtros salvos disponíveis ao perfil

- Meus filtros: A Resgatar · A Transferir · CPF · Frequente · Não Frequente.
- Compartilhados: 0 a 12 anos · Até 16 anos · Até 65 anos · Consentimento (não aceitou ou não respondeu) · GER
  exceto sem dados · Sexo Feminino · Sexo Masculino · Membros no 7me app.

## 5. Cobertura atual do Meu Assessor × ACMS

| Informação do ACMS | Meu Assessor hoje | Situação |
|---|---|---|
| Cadastro de membros (igreja, nome, nascimento, **batismo**, contatos, classificação, sexo, estado civil, profissão) | `pastoral/importar_acms.py`, a partir do CSV `contatos-acms.csv` (reimportar atualiza, não duplica; prévia sem `--gravar`; histórico em `MembroHistorico`) | ✅ Coberto. Atualização é manual, por arquivo |
| Classificação (GER) | Campo `classificacao`; "revisar classificação" | ✅ |
| Oficiais e cargos | `pastoral/igrejas.py` (Excel de oficiais) e cargos no CSV | ✅ |
| Aniversariantes | Derivado do cadastro | ✅ |
| Fidelidade e contribuições | `mordomia/fidelidade.py`, `mordomia/contribuicoes.py` (🔒) | ✅ restrito |
| **Novos na fé por igreja** | **Novo: `pastoral/novos_na_fe.py`**, sobre a Data de Batismo já importada | ✅ implementado nesta entrega (seção 7) |
| Tipo do movimento (batismo × rebatismo × profissão de fé) e data exata do movimento | Não importado | ❌ Lacuna: a Data de Batismo não diz o tipo |
| Instrutor bíblico, "batizado por", igreja de batismo, "como conheceu" | Não importado | ❌ Lacuna (útil para acompanhar quem estudou com quem) |
| Movimento de saída: transferência, remoção, falecimento, desaparecimento | Não importado | ❌ Lacuna (cadastro só mostra quem está hoje) |
| Transferências pendentes e publicações de desaparecimento | Não importado | ❌ Lacuna |
| Famílias (famílias por entidade, vínculos) | Não importado | ❌ Lacuna |
| Atualização de Membros (registros criados/editados) | Não importado | ❌ Lacuna: serviria de gatilho para "atualização assistida" |
| Estatísticas e Análise de Movimentos | Não importado | ❌ Lacuna: serviria para conferir os totais do cadastro |
| Tags e filtros salvos | Não importado | ❌ Lacuna menor |
| ACMS Escola Sabatina / Pequenos Grupos | A ES vem do Minha ES (`pastoral/escola_sabatina.py`) | ⚠️ Parcial; Pequenos Grupos sem cobertura |
| Censura, disciplina, CPF, RG, filiação, observações | Nenhuma | ⛔ Deliberado: sensível, só com autorização específica |
| Saldos, extratos, recibos, despesas | Só mordomia restrita | ⛔ Fora do cérebro |
| Edição em lote, classificação, assinatura de auditoria | Nenhuma | ⛔ Escrita no ACMS: fora do escopo |

Observações de verificação: os PDFs `membros-dados-basicos-*.pdf` e `membros-endereco-contato-*.pdf` existem em
`app/dados/acms/`, mas **não encontrei importador deles no código**; o CSV do cadastro é a entrada oficial hoje.
**Origem do `contatos-acms.csv` (investigado em 16/11/2026, sem abrir dados):**
- Nenhum código do repositório escreve esse arquivo (não há `csv.writer`, `DictWriter` nem exportador). O
  `importar_acms.py` só o **lê** (`;`, UTF-8) e o README só diz "coloque a exportação em `app/dados/acms/`".
- O cabeçalho tem 14 colunas: `igreja, nome, nascimento, celular, outros_telefones, email, whatsapp, cargos,
  classificacao, batismo, sexo, estado_civil, profissao, so_oficial`. Duas delas (`cargos`, `so_oficial`) não
  existem como campo simples nos relatórios do ACMS vistos; indicam um arquivo **consolidado fora do repositório**
  (junção de relatórios ou conversão), junto com o `contatos-acms.vcf`, gravados no mesmo minuto em 24/10/2026.
- **Metadados do dia 24/10/2026 (só data e hora de criação, sem ler conteúdo):** 12:53
  `membros-dados-basicos-2026-10-24.pdf`; 12:55 `oficiais-igreja-2026-10-24.xlsx`; 13:01
  `membros-endereco-contato-2026-10-24.pdf`; 13:03 `contatos-acms.csv` e `contatos-acms.vcf` (mesmo segundo).
  Os nomes dos três primeiros coincidem com opções reais do ACMS: relatório Membro "3- Lista de Membros — Dados
  Básicos", "4- Lista de Membros — Endereço e Contato" e a lista de oficiais. O histórico de decisões registra, em
  24/10/2026, "Cadastro ACMS importado (291 pessoas, 261 cargos); reimportação idempotente".
- **Conclusão comprovada:** nenhum código, documento ou commit do repositório registra como o CSV foi feito, e o
  `.vcf` também não tem gerador no código. **Indício (não prova):** o CSV foi montado às 13:03, logo depois
  de exportar esses três arquivos, em um passo não preservado no repositório (as colunas `cargos` e `so_oficial`
  seriam a parte vinda dos oficiais). **O que falta para fechar:** o relato do pastor sobre como foi feito, ou
  comparar uma igreja com os relatórios (exige gerar lista nominal: autorização específica).

**Identificador oficial do membro:** nada documentado. `Membro.id_oficial` existe no modelo e na migração inicial,
mas **nenhum código o preenche** (o CSV não tem coluna de identificador). O `docs/plano-mestre-v2.md` lista "ID
interno imutável exposto" como lacuna. **Achado de 16/11/2026:** a tela de pesquisa de
membros do ACMS (`/Membership/Member`) tem o campo **"Nome, Código ou E-mail"**: portanto **existe um "Código" de
membro no ACMS**, pesquisável pelo pastor. Não pesquisei ninguém, então **não sei o formato, se é único no
distrito, nem se é estável** (por exemplo, em transferência). Esse Código **não aparece** entre os campos do filtro
do relatório Membro (seção 3) nem nas variantes inspecionadas; se algum relatório o imprime, não foi verificado.
Hoje a identidade real no Meu Assessor é o `id` interno e a `chave` (nome normalizado + nascimento).

**Documentação do Código (verificada em 16/11/2026):** não encontrei. As "Notas de lançamento" do ACMS têm uma única
entrada (05/11/2026), sobre as próprias notas de versão. A tela de pesquisa só exibe o rótulo "Nome, Código ou
E-mail". O "Material de Apoio" é um vídeo externo, que não foi assistido. Portanto **formato, unicidade e estabilidade
do Código seguem não comprovados**, e `id_oficial` **não deve ser preenchido por suposição**. Para comprovar seria
preciso ver o Código em fichas reais (autorização específica) ou perguntar à secretaria da associação.

## 6. Desenho das consultas

- **Por igreja, categoria e membro.** Igreja: `novos_na_fe(igreja)`; categoria: janela e critério (novos na fé,
  frequentes, a resgatar…); membro: `id` interno. No distrito, uma linha por igreja e o total, e a lista de nomes só
  quando se pede uma igreja (WhatsApp curto; "📱 detalhes no app").
- **Identidade estável.** Hoje: `id` interno da tabela `membro` e `chave` = nome normalizado + nascimento (a
  reimportação atualiza, não duplica). Fragilidade: troca de nome por casamento ou correção de data cria outra
  chave. O campo `id_oficial` existe e está vazio: **não confirmei se o ACMS expõe um identificador numérico do
  membro nos relatórios**; se expuser, ele vira a identidade principal. Enquanto isso, mudança de chave deve virar
  uma sugestão "possível mesma pessoa", decidida pelo pastor, nunca fusão automática.
- **Atualização assistida.** O pastor exporta o relatório; o Meu Assessor mostra a **prévia** (novos, alterados,
  quem saiu) e só grava com `--gravar`, registrando o lote (`LoteImportacao`) e as diferenças (`MembroHistorico`).
  Esse fluxo já existe para o CSV; estender com um importador de **Movimento** (período) seguiria o mesmo molde.
  O assessor deve avisar quando o cadastro estiver velho ("💡 faz X dias que o ACMS não é importado"), sem agir
  sozinho.
- **Controle de acesso.** Mesma regra do cadastro atual: nomes de quem foi batizado seguem o nível de
  `listar_membros`; **sem** telefone, e-mail, endereço, CPF/RG, filiação, observações ou disciplina na resposta.
  Dados sensíveis só no módulo 🔒, com código e auditoria. Cada pastor enxerga só o próprio distrito (princípio de
  independência do distrito).
- **Origem em toda resposta.** Sistema (ACMS), campo (Data de Batismo), data da foto (última importação) e
  **lacunas**: igrejas sem membros importados, membros sem Data de Batismo, datas no futuro.

## 7. O que foi implementado (menor passo)

Responde "quais são os novos na fé desta igreja?" sem acessar o ACMS e sem gravar nada.

| Peça | Arquivo |
|---|---|
| Dados (por igreja, janela, fonte, lacunas) | `app/assessor/pastoral/novos_na_fe.py` |
| Texto do WhatsApp (≤ 15 linhas, "•", resumo + "📱") | `app/assessor/pastoral/novos_na_fe_whatsapp.py` |
| Ferramenta `novos_na_fe` do cérebro (igreja citada ou distrito) | `app/assessor/ia/ferramentas.py` |
| Rota `GET /api/v1/novos-na-fe?igreja_id=&meses=` | `app/assessor/api/rotas.py` |
| Ficha da igreja (`novos_na_fe`) e coluna da visão do distrito | `app/assessor/indicadores/painel.py` |
| Testes com dados fictícios (Alfa/Beta/Gama) | `app/tests/test_novos_na_fe.py` |

Limites conhecidos: usa só a Data de Batismo (não separa batismo, rebatismo e profissão de fé); a janela é "de hoje
para trás", não "mês fechado"; o texto do WhatsApp da ficha da igreja não foi alterado (o número aparece nos dados
do app e na consulta própria); a resposta no WhatsApp depende do cérebro escolher a ferramenta (verificar com uso
real).

## 8. Pendências e próximos passos

1. ~~Rodar os testes~~ **Feito em 16/11/2026** (`testes python314`): 579 aprovados, 19 pulados, 0 falhas; 19
   integrações PostgreSQL aprovadas.
2. **Validar com o ACMS**, numa igreja, comparando a lista do Meu Assessor com o relatório Membro/Movimento
   filtrado por Data de Batismo (exige gerar um relatório com nomes: autorização específica).
3. Documentar como o `contatos-acms.csv` é gerado e quais colunas do ACMS o alimentam.
4. Priorizar lacunas: (a) Movimento (batismo × rebatismo × profissão de fé, saídas, transferências); (b) instrutor
   bíblico e "batizado por"; (c) Atualização de Membros como gatilho; (d) famílias.
5. Abrir uma pergunta ao pastor: o ACMS expõe um identificador numérico de membro nos relatórios?
