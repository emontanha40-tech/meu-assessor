# Etapa C — laboratório de autocorreção controlada

NÃO APTO PARA PRODUÇÃO. Implementação e validação exclusivamente sintéticas.
Não existe ativação para alterar automaticamente arquivos reais do Meu Assessor.
Nenhum novo comando CLI, ambiente ou regra foi liberado na política permanente.

## Arquitetura implementada
O executor admite um único contrato fixo em código, por identidade e SHA-256.
`ma.admitir_contrato_sintetico()` revalida raiz física, Git, branch, ambiente testes e
hook; emite autoridade opaca de uso único e duração limitada. A sessão e cada tentativa
de publicação verificam novamente contexto/hook. Não aceitar contrato de IA, arquivo,
comentário, ferramenta, memória ou JSON como autorização. Não há raiz fornecida pelo usuário.

`scripts/protecao/autocorrecao.py` cria uma raiz temporária própria e quatro fixtures,
fora do projeto. Usa descritores de diretório, O_NOFOLLOW, arquivo regular com um único
hardlink, limites de tamanho, hashes e identidade (inode/dispositivo/modo/timestamps).
Toda saída é criada com O_EXCL e permissões privadas; não há replace, rename, unlink,
rmtree, truncamento ou escrita nos descritores das fontes no mecanismo.

Fluxo: evidência sintética -> plano imutável de arquivos enumerados -> snapshot em
memória -> cópia transformada nova -> verificações fixas -> evidências de pré-publicação
-> nova conferência -> publicação lógica -> memória de resultado comprovado.

## Contrato efetivo do laboratório
- Projeto: meu-assessor; ambiente: testes; categoria: laboratório de baixo risco.
- Lista fechada: documentacao/manual.md; documentacao/mensagens.json;
  relatorios/testes.json; gerados/resumo.txt. Todos são fictícios criados pela sessão.
- Saídas: somente revisoes/ID-DA-OPERACAO/nomes derivados dessa lista e evidencias.json.
- Condições: contexto/hook, somente sintéticos, fontes intocadas, sem efeitos externos.
- Limites: quatro arquivos, 8192 bytes por arquivo, 32768 bytes de conteúdo corrigido
  por operação, uma operação por autoridade e 120 segundos de validade.
- Verificações: escopo, hashes, UTF-8, forma, fontes inalteradas e artefatos verificados.
- Reversão: despublicação lógica; fontes não são reescritas e artefatos não são apagados.
- Digest: 0772d174977c76231e6d4b26d6e6c1b2b37d0069ee11f837570cac33f524d185.

A identidade/digest do contrato é verificação de integridade do procedimento autorizado,
não uma assinatura criptográfica da pessoa do proprietário. O código Python e o usuário
que possam editar o próprio Guardião continuam fora de uma fronteira inviolável. A
ativação real demandará mecanismo de autorização e isolamento revistos separadamente.

## Categorias implementadas, com transformações fechadas
1. Documentação: normalizar finais de linha e newline final em Markdown sintético.
2. Formatação: normalização textual/JSON canônico nos arquivos enumerados.
3. Diagnóstico: correção de mensagem técnica fictícia predefinida, sem mudar decisões.
4. Relatório: forma canônica, preservando resultado pendente e contadores de entrada;
   não inventa aprovação de testes ou homologação.
5. Organização própria: resultado novo em diretório exclusivo da operação; não move ou
   remove arquivos de terceiros. Não é um organizador de diretórios arbitrários.

Não há editor generativo, comandos livres, transformações carregadas de arquivos ou
callbacks fornecidos pela IA. As verificações obrigatórias são funções locais fixas;
não aceitam scripts/caminhos de testes livres. Testes externos são executados pelo ma.

## Reversão e concorrência: limite deliberado
Não se promete compare-and-swap atômico de arquivos existentes via hash + replace.
Esse padrão tem janela de concorrência com escritores que não respeitam locks.
Por isso, a correção é uma nova versão. O consumidor só vê o resultado pela visão
controlada; mudanças observadas nas fontes ou saídas invalidam a publicação.
A reversão altera somente o estado da própria operação e preserva bytes concorrentes.
Falhas antes/durante escrita, testes ou interrupções não mantêm publicação/memória.

Artefatos parciais ficam não publicados para inspeção. `fechar()` fecha descritores,
sem exclusão automática. A limpeza dos diretórios fictícios é responsabilidade explícita
do teste proprietário dos dados, após suas verificações; não é uma limpeza genérica.
Isso não garante resistência a usuário malicioso do mesmo UID, alteração de namespaces
ou código Python hostil. Antes de qualquer aplicação real, são necessários isolamento
OS/filesystem e verificação de autoridade apropriados. Nenhum kernel foi homologado.

## Memória operacional
Somente `memoria_operacional()` de uma operação concluída e ainda consistente devolve
ID, categoria, caminhos técnicos fechados, hashes, verificações e resultado. Não devolve
conteúdo, raiz absoluta, autoridade opaca ou credenciais. Se a visão divergir, despublica
ou recusa a consulta; uma reversão esvazia a memória ativa. Retorno é cópia, não autoridade.
Arquivo evidencias.json é marcado prepublicacao, nunca representa memória de sucesso.
Não há escrita automática no registro real docs/guardiao-matrix-2/memoria-tecnica.json.

## Arquivos desta entrega
Criados: scripts/protecao/autocorrecao.py; scripts/testar-autocorrecao-sintetica.py;
tests/autocorrecao/test_autocorrecao.py; tests/protecao/test_autocorrecao_sintetica.py;
este documento e ENTREGA-C.md.
Alterados: scripts/ma.py (somente função interna de admissão); skill de autocorreção;
scripts/protecao/inteligencia/analise.py e respectivo teste (rótulo da ativação real,
que permanece recusada); documentação de proteção (referência, sem mudança de política).

## Primeira ativação supervisionada proposta — NÃO executar
Primeiro revisar esta implementação e suas limitações. Um piloto deve usar cópias
sintéticas/sem dados privados de um único documento técnico enumerado, com diff
revisado pelo proprietário, autoridade de sessão limitada e nenhuma substituição da fonte.
Uma futura escrita in-place NÃO está implementada ou autorizada: exige desenho próprio
para concorrência, kernel e assinatura/atestação do escopo. Não reutilizar o contrato de
laboratório para arquivos reais. Não executar Docker, sandbox real, AWS ou produção.

## Métricas sem coleta privada
Medir: perguntas redundantes por tarefa autorizada; correções propostas/concluídas;
recusas por conflito e escopo; reversões com fonte/conteúdo concorrente preservado;
reutilizações condicionadas versus tentativas bloqueadas por estado divergente.
No laboratório, comparar hashes antes/depois, número de fontes sobrescritas (deve ser
zero), tentativas de autoridade ampliada (zero aceitas) e memórias de falhas (zero).
Não há benchmark de produtividade ou economia percentual comprovada nesta entrega.

## Limite de durabilidade
A publicação e a memória ativas são de sessão, não um journal transacional durável.
Crash perde a visão publicada sem reescrever fontes; artefatos ficam não publicados.
O ensaio cobriu KeyboardInterrupt e falhas simuladas, não queda de energia, SIGKILL,
adversário do mesmo UID ou ataques de namespace durante uma syscall. Essas garantias
não devem ser inferidas dos testes e bloqueiam qualquer promoção a escritor real.
