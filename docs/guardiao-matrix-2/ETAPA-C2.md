# Etapa C.2 — journal durável e autoridade simulada

## Escopo implementado

Implementação separada em `scripts/protecao/autocorrecao_c2.py`, sem alteração
do executor, contratos C/C.1, hook, sandbox ou políticas. Nenhuma nova ação CLI.
Somente a suíte oficial `--ambiente testes testes protecao` pode incluir a ponte
de validação C.2. O roteiro fixo `scripts/testar-c2-isolado.py` verifica contexto
e hook e bloqueia conexões de rede antes da descoberta sintética.

`LaboratorioC2` exige a autoridade sintética existente, admitida pelo executor.
O contrato C.2 é adicional e mais restritivo: categoria documental sintética,
ambiente testes, diretório `documentacao`, extensão `.md`, arquivo fechado
`documentacao/manual.md`, hash conhecido da fixture, até 8.192 bytes, um arquivo,
duas operações por sessão, validade de 120 segundos e testes fixos.
Cada operação usa uma admissão C independente e uma raiz sintética própria;
a reutilização C.2 não reinicia nem reutiliza uma capacidade C já consumida.
Nenhum diretório, transformação, conteúdo ou contrato arbitrário pode ser fornecido.
Um contrato copiado ou adulterado é recusado, mesmo que seus campos pareçam válidos.

`proposta_aprovacao()` produz uma descrição canônica e seu SHA-256, com aprovação
pendente e escrita real desabilitada. É uma solicitação verificável por digest,
**não uma assinatura do proprietário nem autoridade de execução real**. Não há
importador de aprovação, confiança em texto de IA, JSON de usuário ou resultado
de ferramenta. Novas categorias permanecem indisponíveis até implementação e
aprovação específicas. A simulação não constitui cadastro de autorização permanente.

## Journal

Criado somente dentro da raiz temporária exclusiva da sessão sintética, em
`journal-c2/eventos.json`. Diretório 0700; journal, lock e arquivos intermediários
0600; links simbólicos e múltiplos hardlinks recusados. Não há caminho externo
configurável nem importação de um journal de localização livre.

Eventos contêm sequência, operação, sessão, contrato, arquivo técnico fixo,
hashes antes/depois, estado, evidência enumerada, digest anterior e digest próprio.
O escopo corresponde ao contrato fixo no módulo. Não há mensagens, conteúdo
pastoral, credenciais ou campos livres no protocolo. Evidências descrevem verificações
locais efetuadas, sem inventar aprovação de produção ou certificação de segurança.

Estados: reservada → planejada → aplicada → verificada → revertida.
Estados terminais adicionais: conflito e interrompida. A reserva durável consome
um uso antes da transformação; falhas também não devolvem automaticamente a cota.
Gravação completa, fsync do arquivo, replace atômico e fsync do diretório publicam
um snapshot integral. Threads são serializadas; flock coordena escritores cooperativos;
hash e identidade esperados recusam atualizações externas observadas.

Qualquer falha bloqueia a instância, sem repetição automática. Um arquivo parcial
não se torna journal válido. Parciais são preservados, sem limpeza destrutiva.
Falha após replace pode ter publicado o snapshot; recuperação decide pelo conteúdo
íntegro encontrado, sem assumir sucesso ou repetir uma correção.

Reabertura valida esquema, permissões, tipos de arquivo, cadeia, ordem e cotas.
`recuperar()` desfaz a visão em memória e registra operações não terminais como
interrompidas. Não reaplica transformações nem altera fontes/saídas concorrentes.
Não existe descoberta automática de diretórios temporários ou retomada de sessão
real após reboot; a recuperação testada reabre o journal na raiz sintética já admitida.

## Demonstração e testes

A fixture CRLF com quebras finais extras é criada pelo mecanismo sintético anterior.
Risco classificado como baixo somente nesse escopo; procedimento fixo normaliza
CRLF e a quebra final. Comparação exata, tokens e identidade verificam equivalência.
Diff não vazio é criado na própria área de revisões; cinco eventos registram a
operação concluída e revertida. A demonstração retém journal, diff e relatório
não sensível em `/private/tmp`, para revisão. As demais fixtures são descartadas
pelos testes que as criaram. Nenhum arquivo real é destino da autocorreção.

Os testes cobrem corrupção/truncamento, escrita parcial, falha antes/depois de
replace, concorrência de escritores/threads, identidade externa, sessão divergente,
links, protocolo privado/inválido, expiração, adulteração, ampliação de escopo,
cota durável, recuperação e preservação de alterações concorrentes. As suítes C e
C.1 continuam integradas ao mesmo procedimento oficial.

## Limites e próxima aprovação

A cadeia SHA-256 detecta corrupção acidental, não autentica contra processos hostis
com o mesmo usuário. Restauração de um prefixo íntegro antigo pode não ser detectada
sem âncora independente. flock é cooperativo; não impede um escritor hostil ou todas
as corridas de um processo que ignore o lock. O projeto não ganhou isolamento de kernel.
Permissões restritas não constituem criptografia ou assinatura independente.

Fsync/replace e interrupções foram testados por simulação; corte de energia, SIGKILL
real, recuperação após reboot e durabilidade em outros sistemas de arquivos exigem
homologação separada. Nenhuma nova garantia foi acrescentada a comandos diretos ou
outras aplicações. Não foram executados Docker real, AWS, bancos ou integrações.

Próxima etapa mínima: aprovar o desenho de um aprovador independente do proprietário,
com assinatura sobre contrato, sessão, prazo, cotas e referência, mais âncora persistente
contra reutilização e rollback de journal. Implementação e testes desse aprovador devem
preceder qualquer piloto de escrita real. Não gerar/importar chaves ou ler credenciais
como parte desta etapa. Até lá, somente simulação.

Métricas úteis: operações concluídas/revertidas, conflitos detectados, solicitações de
aprovação, duração e reaproveitamento por sessão. Nesta etapa são medições de laboratório;
não demonstram economia de tempo no desenvolvimento real nem autonomia de produção.
O Meu Assessor permanece **NÃO APTO PARA PRODUÇÃO**.
