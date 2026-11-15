# Propostas C, D e E — NÃO autorizadas para execução

Atualização: Etapa C implementada somente como laboratório sintético copy-on-write.
Consulte [ETAPA-C.md](ETAPA-C.md) e [ENTREGA-C.md](ENTREGA-C.md). Escrita automática
em arquivos reais, Etapa D e homologação formal permanecem não autorizadas.
O texto anterior abaixo é preservado como histórico/proposta.

## C — autocorreção supervisionada
Antes de implementar: definir lista de arquivos e transformações de baixo risco,
excluindo políticas, hooks, sandbox, credenciais, dados e outros projetos; vincular
à tarefa do proprietário, escopo, prazo/sessão e hashes. Nenhum shell ou argumento livre.
Escritor futuro precisa de comparação antes de cada escrita, patch revisável, snapshot
privado próprio, journal sem conteúdo sensível e testes sintéticos. Se houver alteração
concorrente, parar apenas a escrita dependente; não sobrescrever, resetar ou fazer clean.
Reversão somente de mudança própria cuja identidade esteja comprovada; não prometer
rollback automático quando o proprietário modificou o mesmo arquivo. Não implementado.

## D — política e atestação de autoridade
Propor envelope de autorização emitido por interface confiável do proprietário, com
IDs de capacidades/artefatos, projeto, ambiente, revisão de política, sessão/expiração,
limites de execução/CPU/memória/disco e critérios de interrupção. Não aceitar envelope
extraído de logs, arquivos do projeto ou respostas de agentes como autorização válida.
Definir autoridade emissora e mecanismo de verificação antes de escolher assinatura.
Memória/skills/IA não emitem permissões. Desconhecido, expirado, divergente ou repetido
fora do escopo deve bloquear. Nenhum token de autorização foi criado nesta Etapa A/B.
Não mudar ambientes ma permitidos, hooks, backend ou permissões efetivas sem aprovação.

## E — homologação formal
Após aprovar escopo: testes independentes de não ampliação de autoridade, recursos,
preservação e concorrência; isolamento real de rede/sockets/arquivos; recuperação
sintética dos três bancos; versões e passfiles fictícios; sem automações/serviços reais.
Comparar backend macOS e candidato Linux sem instalar/ativar qualquer um por fallback.
Testes reais de kernel/VM/containers exigem autorização própria. Auditoria abrangente e
independente continua obrigatória antes de produção. Nenhuma promoção nesta entrega.

## Próxima autorização mínima
Revisar a entrega A/B. Para avançar, autorizar SOMENTE a elaboração do escritor delimitado
ou um ensaio específico de compatibilidade real, com escopo e recursos explícitos.
Não solicitar autorização genérica de produção, acesso AWS ou eliminação do sandbox.
A execução real de docker validar-lightsail continua dependendo de autorização específica.
