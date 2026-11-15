# Compatibilidade do sandbox — investigação restrita

NÃO APTO PARA PRODUÇÃO. Nenhuma nova execução real do sandbox, Docker ou Compose.
Nenhum código preexistente, Compose, aplicativo, hook ou política foi editado.
Somente um novo arquivo de testes simulados, esta proposta e este relatório.

## Mecanismo e requisitos
O Guardião prepara cópias sintéticas em TemporaryDirectory e gera perfil SBPL,
invocando /usr/bin/sandbox-exec -f perfil seguido do Docker cadastrado, sem shell.
Exige macOS, executáveis disponíveis, perfil aceito pelo mecanismo do sistema e
recursos suficientes para o carregador/CLI/plugin, sem abrir rede, sockets ou arquivos
privados. O processo filho também herda restrições do executor pai.

Leituras locais confirmaram macOS 27.2 arm64 e presença executável do sandbox-exec.
As páginas locais sandbox-exec(1) e sandbox(7) da Apple descrevem execução sob perfil,
depreciação e herança do sandbox pelos filhos. O header público sandbox.h do SDK
informa que sandbox_init retorna erro quando o processo já está em sandbox. Isso
comprova uma limitação documentada do mecanismo, NÃO o motivo da tentativa concreta.
Depreciação e existência do binário não demonstram por si só compatibilidade atual.
Não executar comandos fora do executor para evitar restrições herdadas.

Fontes primárias locais:
- /usr/share/man/man1/sandbox-exec.1
- /usr/share/man/man7/sandbox.7
- SDK macOS instalado: usr/include/sandbox.h, comentário da função sandbox_init.
Não foram consultados logs brutos, credenciais ou serviços externos.

## Evidência e limites da classificação atual
E05_APLICACAO prova somente que a saída em memória correspondeu à regra textual.
A regra procura sandbox-exec e palavras genéricas no bloco inteiro, sem exigir que
pertençam à mesma linha. Ela agrega inicialização recusada, erro de perfil e falha ao
executar o filho; também pode associar mensagens de componentes diferentes.
Os novos testes documentam esse comportamento, sem o corrigir ou enfraquecer o perfil.
Assim, o resultado anterior NÃO comprova que a aplicação do perfil foi a etapa interna
exata da falha, nem exclui erro de sintaxe ou indisponibilidade de recursos.

| Possibilidade | Evidência atual | Conclusão |
|---|---|---|
| Sandbox herdado impede nova inicialização | limitação documentada do SDK; executor restrito | plausível, não confirmado em runtime |
| Perfil inválido/incompatível com o sistema | string gerada não foi compilada nos testes | não verificado |
| Restrição do executor ao mecanismo | subprocesso herda controles; erro E05 agregado | não separável de recusa do SO nesta evidência |
| Sandbox-exec ausente | arquivo executável presente; não retornou E05_INDISPONIVEL | ausência simples não sustenta o caso |
| Docker/plugin ou dependência indisponível | etapa do plugin não foi confirmada | não verificado; E05 atual não exclui falha ao executar filho |

Não há justificativa comprovada para modificar regras do perfil, permissões, sockets,
leitura de arquivos, flags do Docker ou mecanismo de isolamento.

## Proposta NÃO aplicada
Arquivo: PROPOSTA-COMPATIBILIDADE-SANDBOX.patch.
1. Classificar por linha e componente, evitando associação com error em outra linha.
2. E05_INICIALIZACAO para assinatura de sandbox_init, SEM afirmar sandbox aninhado.
3. E05_PERFIL para indício de leitura/compilação de perfil; E06_FILHO para execução
   do filho recusada; E05_INDETERMINADO/E06_INDETERMINADO em casos insuficientes.
4. Ajustar expectativas dos testes, mantendo todos os bloqueios e as verificações.
5. Ajuste secundário de rótulos: _originais e _modelo ainda levantam mensagens antigas
   em vários pontos; o construtor converte códigos desconhecidos em E06_INESPERADO.
   A proposta usa E01_FONTES/E07_PROTOCOLO nesses pontos, sem alterar condições.
O gerador verificou que _perfil, _ambiente e validar_lightsail ficam idênticos na proposta:
sem nova permissão, subprocesso, retry, fallback, arquivo ou argumento livre.

## Próximos testes e autorizações
- Autorizar aplicação SOMENTE do patch diagnóstico e das expectativas dos testes.
- Executar a regressão simulada oficial; incluir assinaturas localizadas/desconhecidas,
  mensagens em múltiplas linhas e falhas de arquivo, compilação e exec do filho.
- Somente depois, autorização específica para uma tentativa real da ação protegida,
  preservando o sandbox. A investigação atual não concede essa execução.
- Mesmo E05_INICIALIZACAO não distinguirá sozinho política do executor de recusa do
  sistema operacional. Caso continue ambíguo, registrar o limite; qualquer inspeção
  adicional de estado do executor exigirá escopo e autorização próprios, sem bypass.
- Compilação real do perfil e testes reais de negação de rede/sockets/arquivos ainda
  não estão autorizados. Mocks verificam argumentos, decisões e limpeza, não o kernel.
Se sandbox herdado for confirmado, não há correção justificada no perfil filho que
possa retirar controles do pai. Qualquer mudança de ambiente exige análise separada,
isolamento equivalente ou mais forte e autorização específica; nunca fallback.

## Validação executada e preservação
Somente scripts/ma.py --ambiente testes testes protecao, na sessão mínima autorizada.
Python 3.13.17; código 0. Foram 75 verificações aprovadas em 15,261 s, incluindo seis
novos testes simulados de investigação. A ponte da aplicação executou 478 aprovados
com 19 ignorados (9,23 s); a ponte Lightsail executou 30 aprovados (1,360 s).
Nenhum sandbox real ou comando Docker foi iniciado por esses testes.
Os seis testes novos documentam a limitação existente; NÃO afirmam que ela foi corrigida.
SHA-256 confirmou os dez arquivos preexistentes de código, testes, políticas, hooks e
Compose selecionados idênticos aos da entrada desta investigação. Criados somente:
este relatório, PROPOSTA-COMPATIBILIDADE-SANDBOX.patch e
 tests/protecao/test_compatibilidade_sandbox.py.
