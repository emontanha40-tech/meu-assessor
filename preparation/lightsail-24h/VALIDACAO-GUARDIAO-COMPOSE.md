# Guardião Matrix — Compose Lightsail, Etapa A

Status: implementação autorizada, execução real de compose config NÃO autorizada.
NÃO APTO PARA PRODUÇÃO. Nenhuma alteração nos dois Compose, desenvolvimento,
política JSON, hook ou cadastro local. Nenhum acesso a AWS, Docker real ou credenciais.

## Código
- scripts/ma.py: apenas reconhecimento da ação fechada docker validar-lightsail;
  exige contexto e hook, sanitiza argumentos extras, preserva ações anteriores.
- scripts/protecao/compose_lightsail.py: duas fontes fixas, snapshot sintético,
  sandbox macOS obrigatório, ambiente isolado e cliente/config/host fixados.
- tests/protecao/test_compose_lightsail.py: regressões com subprocess.run mockado;
  as fixtures usam /usr/bin/true e /usr/bin/false, nunca o executável Docker.
- docs/protecao-desenvolvimento.md: procedimento e limites.

Nenhuma nova opção de bypass, --force ou autorização por variável. A Etapa B
exige autorização explícita para executar a ação, não mudança dos comandos internos.

## Limites
O sandbox real e a compatibilidade da versão do plugin Compose ainda não foram
exercitados. Qualquer recusa interrompe sem fallback. Os contextos vazios permitem
validar o modelo e caminhos normalizados; não validam imagem, build ou dados.
Validação sintética de secrets não comprova provisionamento real de passfiles.
Backups/restauração e auditoria independente seguem pendentes; não executar serviços.

## Próxima etapa mínima
Após revisar testes e diferenças, autorizar uma execução de
`scripts/ma.py --ambiente desenvolvimento docker validar-lightsail`, na sessão
mínima já documentada. Sem argumentos adicionais, Docker daemon, build ou containers.

## Evidências finais — 07/11/2026
- Diagnóstico oficial antes/depois: 0, branch dev/python-3.14.10, hook instalado.
- Python 3.13.17; suíte protegida: 61 aprovadas em 14,231 s; código 0.
- Destas, 17 são novas verificações da ação, sempre com processo simulado.
- Ponte da aplicação: 478 aprovados, 19 ignorados, 8,85 s.
- Ponte Lightsail: 30 aprovados, 1,206 s. Pontes não são casos independentes adicionais.
- 42 testes anteriores do Guardião não foram editados.
- SHA-256 das funções preexistentes de ma.py (exceto main, que despacha a ação nova)
  coincide com a captura anterior. Validação de contexto, ambiente de filhos, recusa
  de variáveis, hook e consultas Git mantêm o mesmo código.
- Política JSON, AGENTS.md, fonte do hook, docker-compose.yml do desenvolvimento e
  os dois Compose Lightsail mantêm hashes idênticos aos anteriores.
- ma.py recebeu somente a gramática fechada e o despacho da ação com exigência de hook.

Os YAML aceitos também têm hashes fixados no módulo: uma edição posterior bloqueia
a ação antes do subprocesso e exige nova revisão explícita. Não há substituição via
flags, variáveis ou arquivos alternativos. Isso restringe a ação às versões analisadas;
não substitui permissões do sistema contra quem possa editar o próprio Guardião.

Comando futuro EXATO, na raiz do Meu Assessor e somente após autorização da Etapa B:

```sh
/usr/bin/env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=pt_BR.UTF-8 \
  PYTHONDONTWRITEBYTECODE=1 MA_AMBIENTE=desenvolvimento \
  /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 -B \
  scripts/ma.py --ambiente desenvolvimento docker validar-lightsail
```

Se sandbox, plugin, versão, protocolo ou modelo falhar, interromper. Não executar
Docker diretamente, ampliar caminhos automaticamente ou trocar flags como alternativa.
