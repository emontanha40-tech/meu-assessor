# Segurança operacional — Meu Assessor

- Preserve arquivos, commits e alterações do proprietário. Não faça commit sem autorização.
- Use `scripts/ma.py` com ambiente explícito para Git, Docker e testes. Antes de operar,
  valide diretório físico, repositório, branch e ambiente. Não interprete nome de terminal como autorização.
- Rotinas locais permitidas têm autonomia supervisionada. Operações irreversíveis, elevação de permissões,
  acesso a serviços reais ou ações fora do escopo exigem autorização específica antes da execução.
- Não leia ou altere `.env` e credenciais para diagnosticar as proteções. Não acesse produção.
- Não faça push, merge, deploy, migração real, limpeza destrutiva, exclusão de pastas ou volumes.
- Não use o Compose pastoral para desenvolvimento ou testes. Ele usa dados reais e inicia migrações.
- Preserve o sandbox e as verificações de aprovação. Nunca habilite acesso irrestrito ou bypass.
- Não contorne uma recusa do guardião; explique a causa e corrija o contexto autorizado.
- Hooks, scripts e estas instruções são contornáveis; não afirme que protegem comandos diretos ou outras aplicações.
- Leia `docs/protecao-desenvolvimento.md` para comandos e limites. Fale em português do Brasil.
