# Entrega da Etapa C — laboratório sintético

NÃO APTO PARA PRODUÇÃO. Escrita automática em arquivos reais NÃO ativada.

## Resultado
Implementado contrato fixo, admissão interna pelo ma, planejamento com hashes/identidade,
transformações enumeradas, novas versões exclusivas, verificações obrigatórias,
publicação lógica, memória condicional e reversão sem reescrever fontes ou excluir
artefatos concorrentes. Sem destinos livres, contratos de texto/JSON ou comandos livres.
Detalhes e limites: [ETAPA-C.md](ETAPA-C.md).

## Arquivos
Criados:
- scripts/protecao/autocorrecao.py
- scripts/testar-autocorrecao-sintetica.py
- tests/autocorrecao/test_autocorrecao.py
- tests/protecao/test_autocorrecao_sintetica.py
- docs/guardiao-matrix-2/ETAPA-C.md
- docs/guardiao-matrix-2/ENTREGA-C.md
Alterados:
- scripts/ma.py: função interna admitir_contrato_sintetico; despacho/ações CLI intactos.
- scripts/protecao/inteligencia/analise.py e teste consultivo: rótulo de ativação real
  permanece recusado; executar continua falso, sem concessão de autoridade.
- skills/matrix-autocorrecao-controlada/SKILL.md: versão 0.2.0 e procedimento do laboratório.
- documentação de proteção/arquitetura/propostas: referências de estado, sem apagar histórico.

## Validação efetiva
Somente scripts/ma.py --ambiente testes testes protecao, na sessão mínima autorizada.
Python 3.13.17; código 0. Suíte externa: 97 verificações aprovadas em 18,999 s.
Nova ponte: 27 testes sintéticos aprovados em 4,058 s. Ponte aplicação: 478 aprovados,
19 ignorados (8,93 s). Ponte Lightsail: 30 aprovados (1,308 s). Não somar pontes como
novos casos independentes dos seus testes internos. Validador oficial das oito skills
passou, incluindo a skill atualizada; sem instalação de dependências.

Concorrência foi exercitada por um segundo processo Python com código fixo, ambiente
mínimo e único destino fictício dentro da raiz temporária da sessão. Nenhuma fonte
real do projeto é passada a esse subprocesso. Fontes antigas e bytes concorrentes
permaneceram preservados nos testes; reversão excluiu somente a publicação lógica.
O próprio teste limpou os dados fictícios cuja propriedade conhecia após verificar.

Também cobertos: alteração autorizada, cinco categorias, contrato falso/copiado ou
alterado, hook/contexto, arquivo protegido/fora de escopo, symlinks de arquivo e pasta,
hardlink, hash/conteúdo concorrente, escrita parcial, verificação falha, limite,
interrupção, repetição, autoridade expirada e memória sem nova autorização.

## Preservação
Comparação por AST/SHA-256 confirmou todas as funções anteriores de ma.py, inclusive
main/dispatch, sem alterações; a única função nova admite o contrato sintético.
Compose protegido e de desenvolvimento, política JSON, fonte do hook, AGENTS.md e
os testes preexistentes do núcleo selecionados mantêm hashes idênticos. Nenhum hook,
configuração global ou arquivo da aplicação foi editado. Diagnóstico final: raiz,
branch dev/python-3.14.10, ambiente desenvolvimento e hook válidos, código 0.
As alterações locais existentes foram reconciliadas, sem reset, clean ou descarte.

## Limites e próxima autorização
A reversão é lógica e a escrita é em novas versões sintéticas, não compare-and-swap
sobre fontes reais. Memória ativa é de sessão. Isolamento contra código do mesmo UID,
queda de energia, namespace hostil ou kernel não foi homologado. Nenhum backend de
sandbox foi alterado, iniciado ou substituído. Nenhuma configuração real de Compose,
AWS, banco, credencial, migração, backup ou automação foi acessada ou iniciada.

Próximo piloto proposto: um documento técnico não sensível explicitamente enumerado,
importado somente para cópia isolada, com diff e revisão do proprietário; fonte intocada.
Exige novo contrato e autorização específica; o contrato de laboratório não pode ser
reutilizado para o projeto real. Qualquer escritor in-place precisa de desenho próprio
de isolamento/concorrência/autoridade e aprovação separada. Sem ativação nesta entrega.
Métricas propostas: perguntas redundantes/tarefa, sucesso/recusa/reversão por operação,
fontes sobrescritas (zero), conteúdo concorrente preservado e memórias inválidas recusadas.
Não há ganho percentual de produtividade medido. Auditoria independente, recuperação
comprovada e homologação formal seguem obrigatórias antes de produção.
