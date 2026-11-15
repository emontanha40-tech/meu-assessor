# Entrega Matrix 2.0 — A/B consultivas

NÃO APTO PARA PRODUÇÃO. Não executadas C (autocorreção), D (ampliação de autoridade)
ou E (homologação formal). Nenhuma ação real de Compose/sandbox, container, AWS,
banco operacional, credencial, automação, deploy, commit ou push executada.

## Executado
- Diagnóstico oficial inicial/final: código 0, dev/python-3.14.10, desenvolvimento,
  raiz e hook validados. Inventário/status protegidos, preservando alterações existentes.
- Arquitetura, contratos e matriz atual/proposta em ARQUITETURA.md.
- Oito skills em skills/matrix-*/SKILL.md, versão 0.1.0, conhecimento consultivo local,
  sem instalação global ou em outros projetos. Validador oficial skill-creator aprovado.
- Catálogo imutável, avaliação contextual determinística, diagnóstico, classificação
  privada de metadados, proposta não executável e memória de esquema fechado.
- Integração única: analise_contextual em relatórios de bloqueio; sem efeito em decisões.
- Memória: caso sandbox não resolvido e causa diagnóstica corrigida com evidências
  históricas. Mesmas condições permitem referência, nunca substituição de validação atual.
- Propostas técnicas das etapas seguintes em PROPOSTAS-C-D-E.md, não implementadas.

## Arquivos
Criados:
- scripts/protecao/inteligencia/__init__.py
- scripts/protecao/inteligencia/catalogo.py
- scripts/protecao/inteligencia/analise.py
- scripts/protecao/inteligencia/memoria.py
- tests/protecao/test_matrix2_consultivo.py
- skills/matrix-contexto-projeto/SKILL.md
- skills/matrix-git-seguro/SKILL.md
- skills/matrix-docker-seguro/SKILL.md
- skills/matrix-diagnostico/SKILL.md
- skills/matrix-autocorrecao-controlada/SKILL.md
- skills/matrix-seguranca-credenciais/SKILL.md
- skills/matrix-aws-producao/SKILL.md
- skills/matrix-aprendizado-tecnico/SKILL.md
- docs/guardiao-matrix-2/{ARQUITETURA.md,PROPOSTAS-C-D-E.md,memoria-tecnica.json,ENTREGA-A-B.md}
Alterados: scripts/protecao/compose_lightsail.py (somente relatório consultivo) e
 docs/protecao-desenvolvimento.md (referência documental, texto anterior preservado).

## Validação A/B, não promoção à Etapa E
Python 3.13.17; comando real de testes: scripts/ma.py --ambiente testes testes protecao,
em ambiente mínimo temporário autorizado. Código 0; 96 verificações protegidas aprovadas
em 15,166 s, das quais 21 novas. Ponte aplicação: 478 aprovados, 19 ignorados (9,09 s).
Ponte Lightsail: 30 aprovados (1,411 s). Não contar as pontes novamente como testes
independentes adicionais. Os oito SKILL.md passaram pelo quick_validate oficial,
acionado exclusivamente dentro da descoberta protegida. Nenhuma dependência instalada.

Testes cobrem todas as capacidades/ambientes sem concessão, contexto forjado, texto
injetado, escalada de risco, rotas inexistentes, recusa real de ações antigas com
subprocesso mockado, falha da camada consultiva, ausência de primitivas de I/O,
metadados privados, schema/memória adulterados, hipóteses e invalidação de assinaturas.

## Preservação
Hashes confirmaram ma.py, política JSON, AGENTS.md, fonte do hook, Compose de
desenvolvimento, os dois Compose Lightsail e testes preexistentes selecionados idênticos.
Reconstrução da única edição de compose_lightsail.py reproduziu o hash inicial completo:
perfil, ambiente, comando, validações, limpeza e classificações anteriores idênticos.
A interface original/arquivos da aplicação não foram editados nesta tarefa.
Nenhum outro projeto foi acessado. Arquivos novos/ignorados anteriores não foram removidos.

## Ganhos e limites
Ganhos esperados: menos repetição de leitura técnica e melhor orientação de erros;
medir perguntas redundantes/tarefa, consultas com condições coincidentes e precisão de
classificação. Não há benchmark de produtividade ou ganho percentual medido.
A camada não executa, não corrige automaticamente, não assina autorizações e não aprende
novas permissões. Não resolve a compatibilidade real do sandbox nem homologa produção.

## Próxima autorização mínima
Revisar esta entrega. C requer aprovação de escritor delimitado e testes de preservação;
D requer aprovação específica de política/atestação; E requer plano formal próprio.
Se a prioridade for o sandbox, solicitar um ensaio real específico, mantendo isolamento
e sem fallback. A execução de docker validar-lightsail continua não autorizada nesta fase.
Auditoria independente e backup/restauração seguem obrigatórios antes de produção.
