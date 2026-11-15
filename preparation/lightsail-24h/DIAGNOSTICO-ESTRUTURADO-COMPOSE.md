# Diagnóstico estruturado — Guardião Matrix

NÃO APTO PARA PRODUÇÃO. Ação real não reexecutada. Nenhum Docker, container,
AWS, banco, backup ou serviço operacional acessado nesta implementação.

## Arquivos desta revisão
- scripts/protecao/compose_lightsail.py: códigos e mensagens constantes, classificação
  conservadora em memória, etapas e falha fechada de limpeza/erros inesperados.
- scripts/ma.py: somente emissão estruturada da ação nova e seus bloqueios; ações
  anteriores preservadas. Não altera regras de contexto, hook ou variáveis de entrada.
- tests/protecao/test_compose_lightsail.py: cenários simulados por classe de falha.
- docs/protecao-desenvolvimento.md: tabela completa de códigos e limitações.
- Este relatório.

## Segurança e limitações
Não foram ampliados argumentos, arquivos, permissões ou recursos de leitura do sandbox.
Nenhum probe compose version ou docker info foi incluído. O único subprocesso continua
o comando de validação já autorizado no código, mas sua execução nesta revisão é
EXCLUSIVAMENTE simulada. Não há fallback, execução externa ou auto-repetição.
Não foram salvos stdout/stderr reais em arquivo, log ou relatório. Erros privados e
paths não são interpolados em mensagens. Códigos desconhecidos viram E06_INESPERADO.

E05_APLICACAO depende de assinatura conhecida de sandbox-exec; E03_PLUGIN depende
de mensagem conhecida do cliente Docker; E06_COMPOSE indica rejeição conhecida do
Compose; ausência de evidência específica retorna E06_INDETERMINADO. Não inferir a
causa da execução anterior a partir dos mocks. Mensagens localizadas ou novas versões
podem permanecer ambíguas. E08_LIMPEZA impede aprovação mesmo após validação bem-sucedida.

A próxima execução real exige nova autorização específica. Não modificar permissões
para fazer o diagnóstico passar. Backup/restauração e auditoria independente continuam
obrigatórios antes de produção.

## Evidência de validação desta revisão
Execução somente pelo executor oficial, em sessão mínima autorizada:
`scripts/ma.py --ambiente testes testes protecao`, Python 3.13.17.
Resultado: código 0; 69 verificações protegidas aprovadas em 15,448 s, incluindo
25 casos mockados da ação (17 preservados e oito métodos novos com múltiplos cenários).
Ponte aplicação: 478 aprovados e 19 ignorados, 9,45 s. Ponte Lightsail: 30 aprovados,
1,339 s. Pontes não devem ser contadas novamente como testes independentes internos.
Nenhuma ação Docker real foi executada. A verificação protegida de diferenças retornou 0.

Comparação SHA-256 confirmou: _perfil e _ambiente idênticos; funções anteriores de
ma.py, exceto o despacho main autorizado para emissão de diagnóstico, idênticas.
Política JSON, AGENTS.md, fonte pre-push, testes anteriores do Guardião, Compose de
desenvolvimento e os dois YAML Lightsail permanecem com os mesmos hashes.

A falha anterior não foi reanalisada por saída bruta e continua sem causa confirmada.
Na próxima execução autorizada, E05_APLICACAO poderá indicar assinatura de recusa do
sandbox, E03_PLUGIN indisponibilidade indicada do plugin, E06_COMPOSE rejeição indicada
do modelo, ou E06_INDETERMINADO quando a evidência não permitir distinguir. Não há
promessa de identificar qualquer falha de sistema; não ampliar permissões para isso.
