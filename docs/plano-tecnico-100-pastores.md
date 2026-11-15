# Plano técnico — até 100 pastores, beta com acesso exclusivo

Revisão local de 05/11/2026 na branch `dev/python-3.14.10`, sobre `a70b713`.
Este documento é uma proposta de arquitetura, não uma capacidade já homologada.
Nenhum usuário, integração, serviço ou banco real foi alterado nesta revisão.

## Decisão e limites da beta

Manter o monólito modular FastAPI e as funções `dados_*` compartilhadas pelo WhatsApp e Pastor One.
Preparar isolamento por inquilino (tenant), PostgreSQL com defesa no banco e processamento durável.
Não há necessidade demonstrada de microsserviços ou Kubernetes para esta escala.

Durante toda a beta, apenas o proprietário atual poderá ter acesso real. Testes de outros pastores usarão
identidades, distritos, credenciais e dados inteiramente fictícios em ambientes descartáveis, sem envio externo.
Não criar convites, cadastro público ou acessos de suporte. Demonstração não equivale a segundo usuário real.
Qualquer liberação futura será uma decisão separada do proprietário após os critérios deste plano.

## Diagnóstico baseado no código

| Área | Evidência atual | Lacuna para vários pastores |
|---|---|---|
| Persistência | `db.py`: engine e fábrica de sessões globais; `models.py`: igreja ligada a distrito | Distrito não é uma fronteira de autorização; tabelas operacionais e consultas não têm tenant |
| Identidade | `config.py`: um grupo, instância, distrito, chave e teto de IA | Trocar configuração não permite compartilhar a instalação com segurança |
| Autenticação | `api/acesso.py`: scrypt, TOTP, bloqueio, expiração e reconfirmação | Falta vínculo de sessão ao tenant e restrição explícita ao dono da beta; `sessao()` não revalida `UsuarioApp.ativo` |
| Entrada WhatsApp | `main.py`: token de webhook; `processamento.py`: filtro de grupo | `MensagemRecebida` não expõe remetente autorizado; pertencer ao grupo não comprova ser o pastor |
| Entrega | `BackgroundTasks`; `wa_id` único gravado antes de coordenar | Após o 200, queda pode perder execução; repetição é descartada mesmo se a primeira falhar |
| Automações | APScheduler iniciado no ciclo de vida da API; estado em PostgreSQL | Cada réplica iniciaria um agendador; falta posse atômica entre processos |
| IA | Ferramentas controladas, respostas restritas fora do histórico; `UsoIA` | Histórico e custo globais; entradas/transcrições ainda podem conter dados sensíveis; teto precisa abranger todos os provedores e rotas |
| Credenciais e arquivos | Fernet e diretório de dados; OAuth usa preferências globais | Uma chave e um espaço de arquivos; estado OAuth não está vinculado a uma sessão autenticada com prazo explícito |
| Infraestrutura | Compose local, portas loopback, app montado do host | Aplicação, Evolution e n8n usam o mesmo usuário PostgreSQL; falta segregação de privilégios |
| Recuperação | Dump diário local e conferência por tamanho/nome | Tamanho não prova restauração; pipeline `pg_dump \| gzip` pode ocultar falha do dump; falta recuperação comprovada fora do host |

As proteções S1–S3 e o desenho de dados restritos devem ser preservados. Documentos antigos descrevem uma
fotografia anterior: por exemplo, a arquitetura ainda cita 27 tabelas e 214 testes e a API possui também
POSTs de consulta com IA. O código e a evidência de validação prevalecem para esta revisão.

## Fronteira de dados

Adotar inicialmente um banco PostgreSQL do produto com esquema compartilhado e `tenant_id` obrigatório em
todas as tabelas privadas. Um tenant representa o espaço pastoral; distrito é uma entidade dentro desse
espaço. Mudança de distrito exige política explícita de arquivamento e autorização, sem herdar automaticamente
o histórico sensível do antecessor. Não usar nome de distrito, igreja ou e-mail como chave de segurança.

Inventariar todas as tabelas, consultas, importadores, comandos CLI, arquivos, caches e tarefas antes da mudança.
Separar catálogos institucionais públicos de dados pastorais privados. Abranger mensagens, confirmações,
preferências, credenciais, custos, auditoria, automações, membros, indicadores, relatórios e conhecimento privado.

- `Tenant`: UUID, estado e configuração pastoral; `UsuarioApp` ligado ao tenant; sessões ligadas ao usuário
  e ao tenant. Na beta, uma lista explícita permite somente o UUID do usuário e do tenant proprietários.
- `ContextoAutorizado` imutável: tenant, usuário, canal e permissões, construído pelo servidor após autenticação.
  A IA, o corpo HTTP e parâmetros livres nunca escolhem o tenant.
- Consultas e gravações exigem contexto; sem ele, negar. Índices começam pelo tenant quando apropriado.
  Restrições únicas atuais (mensagens, documentos, preferências, membros e calendários) precisam de revisão:
  unicidade privada por tenant; identidade do evento também inclui canal/instância.
- Chaves estrangeiras compostas `(tenant_id, id)` impedem ligar visita, membro ou igreja a outro tenant.
  Relacionamentos nulos legados serão classificados antes do preenchimento, sem atribuição por palpite.
- PostgreSQL RLS como segunda barreira, com políticas de leitura e escrita e `FORCE ROW LEVEL SECURITY`.
  Papel da aplicação sem superusuário, `BYPASSRLS` ou propriedade das tabelas; papel de migração separado.
  Contexto configurado localmente em **cada transação**, inclusive após `commit`, pois hoje os serviços
  confirmam transações internamente. Nunca deixar contexto persistir na conexão devolvida ao pool.
- Testar ausência de contexto, SQL direto, acesso por ID, junções, escrita cruzada e reutilização de conexão.
  Filtro ORM sozinho não é prova de isolamento. SQLite não homologa políticas PostgreSQL.
- Arquivos privados em namespace por tenant com metadados autorizados; sem acesso direto pelo caminho ou hash.
  Downloads temporários, expiração, limite de tamanho e conteúdo, proteção contra travessia de diretório.
  Backups e exportações também carregam a fronteira de autorização.

Banco por tenant oferece fronteira operacional mais forte, mas multiplica pools, migrações e restaurações.
É alternativa se contratos exigirem segregação física; não será introduzido silenciosamente junto com RLS.

## Autenticação e beta fechada

Primeira implementação recomendada: política central de acesso exclusivo ao proprietário, testada com dados
fictícios antes de introduzir tenants no banco. Revalidar usuário ativo em cada sessão e reconfirmação; impedir
criação/ativação de segundo acesso inclusive pela CLI. Preservar o acesso existente sem recriar senha ou TOTP.
Definir identificação inicial do dono por procedimento controlado, que recusa ambiguidade se houver mais de
um usuário; não escolher automaticamente o primeiro nome encontrado.

No WhatsApp, normalizar remetente, instância e destino no adaptador; conferir a identidade cadastrada do dono
antes de armazenar conteúdo, chamar IA, confirmar ações ou enviar dados. Rejeitar remetente ausente ou
desconhecido. Nunca associar automaticamente número/LID por semelhança; confirmar o vínculo explicitamente.
Dados restritos só podem sair por destino privado comprovadamente autorizado; o grupo não fornece sozinho
essa garantia. Manter o token do webhook e impedir que o conteúdo recebido substitua o vínculo da instância.

Adicionar limites por conta, origem e global, com tratamento de concorrência no contador de falhas e consumo
atômico de TOTP; reconfirmação também recebe bloqueio. Invalidar sessões na desativação e troca de credenciais.
Em futura hospedagem, exigir HTTPS e cookie Secure. Fluxos OAuth exigem sessão do dono, estado de uso único
com validade e vínculo a usuário/tenant, PKCE e retorno permitido. Separar saúde pública mínima de diagnóstico
privado. Revisar logs HTTP, erros e HTML OAuth para não expor tokens, consultas ou conteúdo não escapado.

## WhatsApp, fila e automações

Manter a interface `Canal`. A escolha futura entre Evolution e canal oficial exige homologação das capacidades
necessárias; não presumir equivalência de grupos, mídia ou identidade. Não reconectar a sessão real na análise.

1. Autenticar, validar formato/tamanho e resolver vínculo autorizado de instância, remetente e destino.
2. Persistir entrada mínima e trabalho na mesma transação; só então retornar sucesso ao webhook.
3. Worker assume trabalho com lease e bloqueio transacional; ordenação por conversa e limite por tenant.
4. Máquina de estados: recebido, em processamento, concluído, falha recuperável e revisão manual; tentativas
   limitadas, atraso progressivo e retomada após queda. Confirmações ligadas a tenant, autor, conversa e ação.
5. Outbox transacional para saídas e efeitos externos. Registrar intenção antes de enviar, correlacionar retorno
   e reconciliar resultado incerto. Sem idempotência do provedor, não prometer envio exatamente uma vez:
   timeout após envio pode exigir revisão em vez de repetição cega.

Usar PostgreSQL como fila inicial evita depender de Redis como única fonte de verdade. Redis pode atender
limites e cache, sempre com namespace por tenant. Retirar agendador do processo HTTP antes de replicá-lo;
execução única por `(tenant, automação, janela)` com posse atômica, fuso, limite de concorrência e pausa global.
Conservar as confirmações e automações existentes; não ligar automações novas. n8n permanece periférico,
sem acesso amplo ao banco pastoral e sem alteração da chave de criptografia existente.

## IA e segurança operacional

- Preservar comandos determinísticos antes da IA e as mesmas funções de dados para app e WhatsApp.
  Ferramentas recebem contexto autorizado e validam cada ID. Sem SQL arbitrário gerado pelo modelo.
- Tratar mensagens, áudio, PDFs e resultados externos como entrada não confiável; não permitir que instruções
  contidas neles alterem autorização. Reduzir/redigir dados antes da IA, inclusive entrada e transcrição,
  não apenas saída. Valores de contribuições e detalhes restritos continuam fora dos provedores e logs.
- Reservar orçamento atomicamente antes da chamada e reconciliar uso real depois; incluir áudio, visão,
  pesquisas, rotas de assessores e todos os provedores. Modelo sem preço conhecido não pode furar teto.
  Esgotamento oferece resposta determinística; não troca para outra IA paga sem contabilização.
- Limitar tokens, duração, páginas, mídia, chamadas simultâneas e tempo total por trabalho. Configuração e
  histórico privados por tenant, sem cache compartilhado de conteúdo pastoral.
- Credenciais por tenant e serviço, cifradas com versão de chave; planejar rotação e recuperação testadas.
  Separar chaves de teste e produção e papéis PostgreSQL de app, Evolution, n8n, backup e migração.
- Imagem imutável sem montagem do código, processo sem privilégios e sistema de arquivos restrito na futura
  produção. Separar migração do comando de inicialização antes de múltiplas réplicas.
- Auditoria com tenant, ator, ação, objeto, resultado e correlação, sem conteúdo sensível. Métricas sem nomes,
  telefones, prompts ou tokens; restringir acesso e definir retenção de cada categoria de dado.
- Cópia cifrada fora do host, credenciais separadas e restauração em ambiente isolado; verificar também arquivos
  e chaves. Corrigir detecção de falha do dump antes de confiar no indicador de cópia. Plano de incidentes e
  revisão de requisitos de privacidade/institucionais precedem qualquer abertura comercial.

## Capacidade e homologação

100 contas cadastradas não significam 100 chamadas de IA simultâneas. Hipótese inicial para teste, não previsão
de uso: 100 tenants fictícios, 50 mil membros no total, 20 sessões ativas e pico de 10 mensagens/s por cinco
minutos. Simular também 100 tarefas matinais na mesma janela, um tenant ruidoso, mídia máxima permitida e
provedor lento/indisponível. Ajustar volumes com métricas reais da beta e repetir com maior histórico.

Metas propostas no ambiente de homologação: p95 de consultas comuns abaixo de 500 ms e aceite durável de
webhook abaixo de 1 s, excluindo tempo do provedor na resposta final. Zero vazamento entre tenants; zero
trabalho aceito perdido em reinício. Medir latência da fila, erros, duplicação externa, conexões, locks,
CPU/memória e custo. Limitar concorrência por tenant para garantir progresso dos demais.

Começar com API e workers separados, um agendador coordenado e PostgreSQL; aumentar workers conforme a fila.
Dimensionar pool pelo orçamento total de conexões de todos os processos, reservando administração e backup.
Adicionar pooler e réplicas HTTP somente após medição; não usar réplica de leitura para autorização sujeita a
atraso. Banco gerenciado e armazenamento privado são opções para homologação futura, sem contratação agora.
Não há dimensionamento de máquina nem custo garantido sem benchmark e consulta comercial posterior.

Metas propostas de recuperação: RPO de 15 minutos e RTO de 4 horas, dependentes de WAL/PITR e ensaio de
restauração; o dump diário atual não atende esse RPO. Testar recuperação de um tenant sem expor ou sobrescrever
os demais, expiração de segredos, falha de rede e restauração completa com chaves.

## Sequência de implementação e critérios de saída

| Etapa | Entrega local | Critério para avançar |
|---|---|---|
| 0 — base | Consolidar apenas Python já validado e registrar limitações | Suítes isoladas e PostgreSQL descartável aprovados; sem migração real |
| 1 — beta exclusiva | Política central do dono, revalidação de sessão, identidade WhatsApp e OAuth protegido | Segundo usuário, remetente desconhecido e sessão desativada negados antes de ler dados ou chamar IA |
| 2 — isolamento | Inventário, contexto, esquema e RLS em banco fictício; adaptação dos serviços | Dois tenants sintéticos em todos os caminhos, inclusive CLI/importação/arquivos/IA, sem vazamento; conexão reciclada segura |
| 3 — durabilidade | Inbox/outbox, workers e agendador coordenado | Reinício em cada fronteira, webhook repetido, concorrência e timeout externo cobertos; ambiguidades visíveis |
| 4 — operação | Cotas de IA, privilégios, backups e observabilidade | Restauração comprovada, orçamento concorrente respeitado, logs sem conteúdo sensível |
| 5 — capacidade | Carga sintética e revisão de segurança | Metas medidas, recuperação ensaiada e nenhuma habilitação real automática |

Mudanças de esquema serão preparadas e testadas apenas em bancos descartáveis. Planejar expansão compatível,
preenchimento auditado do tenant proprietário, conferência de contagens e vínculos e só depois obrigatoriedade
e políticas. Não atribuir registros órfãos sem revisão. Ensaio com cópia real, migração real, deploy e abertura
a outros pastores dependem de autorização futura específica; não fazem parte desta etapa.

## Resultado desta revisão

Plano preparado sem alterar comportamento. O sistema atual continua sendo uma instalação de um único pastor,
sem garantia implementada de beta exclusiva por identidade nem capacidade comprovada para 100 pastores.
A próxima entrega recomendada é a etapa 1, com testes sintéticos e sem migração real. Não iniciar cadastro
de outros usuários para testar escalabilidade.
