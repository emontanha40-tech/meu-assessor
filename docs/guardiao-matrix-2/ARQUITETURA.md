# Guardião Matrix 2.0 — Etapas A e B

Atualização: Etapa C implementada somente como laboratório sintético copy-on-write.
Consulte [ETAPA-C.md](ETAPA-C.md) e [ENTREGA-C.md](ENTREGA-C.md). Escrita automática
em arquivos reais, Etapa D e homologação formal permanecem não autorizadas.
O texto anterior abaixo é preservado como histórico/proposta.

Estado: camada consultiva implementada; NÃO APTO PARA PRODUÇÃO.
Etapas C (autocorreção), D (ampliação de autoridade) e E (homologação formal) não executadas.
Testes unitários/de regressão desta alteração são validação de A/B, não promoção à Etapa E.

## Arquitetura efetivamente implementada
Solicitação do proprietário -> operação estruturada -> análise consultiva -> procedimento
existente autorizado -> executor ma.py -> resultado/recusa -> orientação consultiva.
Registro técnico versionado pode informar a análise; nunca autoriza o fluxo.

- `scripts/protecao/inteligencia/catalogo.py`: capacidades, risco, impacto, reversibilidade,
  escopo, procedimento de aprovação e oito habilidades. Catálogo imutável; não é política.
- `analise.py`: contexto observado, classificação determinística, diagnóstico e contagens
  de metadados técnicos sem abrir arquivos; proposta de autocorreção não executável.
- `memoria.py`: validação estrita de conhecimento e consulta condicionada por assinaturas,
  versões e contexto. Sem escrita, execução, rede ou aprendizado de permissões.
- `compose_lightsail.ValidacaoBloqueada.relatorio()`: adiciona orientação consultiva.
  Falha da camada consultiva mantém recusa, código, etapas e isolamento existentes.
- `skills/matrix-*/SKILL.md`: oito procedimentos locais versionáveis, ligados ao catálogo.
  Não instalados globalmente nem em .agents; não presumir descoberta automática por IDE.

O julgamento é determinístico, não uma IA que deduz autoridade a partir de linguagem livre.
Texto do usuário orienta o assistente; texto de arquivo/log/agente não atesta autorização.
Até uma observação de contexto forjada produz somente análise, sempre
`autoriza_execucao: false`. Não existe API de executar ou aplicar correção na camada nova.

## Inventário e contratos preservados
| Componente existente | Contrato |
|---|---|
| ma.verificar | raiz física, Git cadastrado, branch exata, ambiente e variáveis herdadas |
| ma.ambiente_limpo | filhos sem HOME pessoal, credenciais e contextos operacionais |
| ma.hook_ativo | consulta Git local isolada, conteúdo e permissão do hook |
| despacho ma.main | ações enumeradas, sem flags/caminhos/comandos livres |
| Git privado | metadados NUL, contagens e alvos técnicos fixos, sem conteúdos |
| Compose protegido | dois YAML/hash fixos, sandbox obrigatório, ambiente sintético, sem fallback |
| política operacional da aplicação | homologação fechada e permissões específicas para efeitos |
| testes protegidos | repositórios/SQLite/dados fictícios; nenhuma homologação real implícita |

Inventário inicial: branch dev/python-3.14.10, diagnóstico/hook aprovados; 203 rastreados,
22 modificações rastreadas, 53 novos não ignorados, 186 ignorados. Status agrupa pastas,
portanto sua contagem de entradas não é a contagem de arquivos novos. Nenhum arquivo
ignorado foi aberto; .env e OAuth continuam ignorados. Temporário anterior preservado.
Os 75 testes protegidos/478 aplicação/30 Lightsail anteriores são histórico, não prova
automática desta revisão. As 19 integrações PostgreSQL anteriores estavam ignoradas.

## Matriz de autoridade — estado atual e proposta
| Grupo | Estado atual do executor | Evolução proposta, não concedida |
|---|---|---|
| Diagnóstico, validar, Git enumerado, versão Docker | procedimentos existentes com contexto válido | Nível 1; evitar nova pergunta dentro de tarefa válida |
| Leitura/edição de código e documentação | trabalho do assistente sob autorização; não são novos comandos ma | Nível 1 com escritor delimitado e preservação comprovada |
| Testes protecao | somente ambiente testes e roteiro já permitido | Nível 1 dentro de escopo de tarefa/sessão |
| Testes python314 | roteiro existente envolve Docker e recursos; não executado | autorização específica de recursos continua necessária |
| Compose Lightsail | ação fechada existente; execução real por autorização específica | Nível 2 com escopo e limites por tentativa |
| Homologação | ma ainda recusa o ambiente homologacao | Nível 2 somente após aprovação de política verificável |
| Containers descartáveis | nenhuma nova rota adicionada | autorização de recursos, dados sintéticos e isolamento comprovado |
| AWS, migração real, credenciais, WhatsApp/n8n | nenhuma permissão nova; não executar nesta tarefa | Nível 3, aprovação explícita e auditoria independente |
| Hooks, sandbox e núcleo de políticas | nenhuma alteração de autoridade | alteração sempre apresentada ao proprietário |
| Shell/flags arbitrários, bypass e comandos de escrita Git | não liberados pelo Guardião | permanecem proibidos nos fluxos novos |

A presença de rota CLI não atesta autorização do proprietário para esta tarefa. O
Guardião atual NÃO implementa assinatura/expiração de autorizações humanas; o assistente
continua responsável por respeitá-las. Não afirmar que memória/skill preenche essa lacuna.
Homologação e produção continuam recusadas pelo validador atual, sem novo alias de ambiente.

## Memória técnica
`memoria-tecnica.json` contém dois fatos históricos sanitizados: investigação do sandbox
(com causa não comprovada) e correção do classificador (com regressão histórica aprovada).
Sem texto livre, valores de segredos, pessoas, caminhos privados ou comandos executáveis.
Esquema fechado rejeita campos extras, inclusive autorização/execução. Assinaturas cobrem
política, perfil e classificador. Versões/contexto divergentes impedem referência reutilizável.
Mesmo quando coincide, `substitui_validacao_atual` e `autoriza_execucao` continuam falsos.
Pode evitar reler a mesma investigação; não elimina checks de contexto/hook ou testes novos.
Novos fatos/esquema dependem de evidência e revisão, nunca importação automática de logs.

## Primeiro caso: sandbox
E05_APLICACAO histórico não comprovou causa; o classificador por linha já distingue
indícios de inicialização, perfil e processo filho. Não executar de novo a ação real.
Referências locais Apple indicam depreciação e restrição documentada de sandbox_init
quando já há sandbox. Isso é hipótese relevante, não confirmação do processo concreto.

| Arquitetura candidata | Isolamento/compatibilidade a comprovar | Decisão atual |
|---|---|---|
| sandbox-exec no macOS atual | herança, gramática, carregador e plugin sob deny-default | manter bloqueio; não ampliar permissões |
| serviço local dedicado em sandbox macOS | canal restrito, identidade, recursos e mesma política de arquivos/rede | só projeto futuro; não criar agora |
| VM local descartável com Linux | fronteira da VM, mounts mínimos, rede negada, sem socket Docker do host | candidata; exige aprovação de recursos e ensaios reais |
| namespaces/seccomp em Linux isolado | namespaces, capabilities, seccomp, filesystem e portas efetivamente negadas | não equivale automaticamente ao sandbox macOS |
| apenas instruções à IA ou execução sem sandbox | sem fronteira técnica equivalente | rejeitado |

Não criar caminho alternativo de execução no host para fazer Compose passar. Um backend
alternativo só pode ser escolhido após revisão e autorização; falha não seleciona outro.
Nenhum teste simulado prova isolamento real do kernel, VM ou daemon. Nenhum candidato
foi instalado, iniciado ou considerado homologado. Sem nova ferramenta ou dependência.

## Ganhos esperados e medição
- Perguntas de autorização por tarefa: contar apenas repetições desnecessárias, sem reduzir
  aprovações obrigatórias. Baseline de latência não foi medido; não alegar ganho percentual.
- Releituras de investigação conhecida: contar consultas reaproveitadas com condições
  coincidentes; invalidar se houver mudança relevante. Sem telemetria ou coleta privada.
- Precisão diagnóstica: cenários conhecidos/ambíguos, sem promover hipótese a causa.
- Segurança: zero concessões pela camada consultiva, zero mudanças de decisões do executor,
  zero exposição de conteúdo; regressões/hashes registrados no relatório desta alteração.
- Custo de contexto: skills curtas e consulta progressiva dos contratos, sem carregar tudo.

## Limites
Não resolve sozinho a compatibilidade do sandbox, não faz autocorreção, não dá acesso a
outros projetos e não certifica produção. Diretórios/branches/hashes mutáveis não constituem
assinatura do proprietário. O usuário com poder de editar scripts ainda pode contorná-los;
a nova camada não intercepta comandos diretos, outras ferramentas ou terminais.
