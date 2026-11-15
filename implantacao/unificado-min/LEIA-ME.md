# Unidade mínima do Meu Assessor unificado — checkpoint técnico (MA-UNIFICADO-04/05, 13/11/2026)

Estado: **v2 MONTADA, CONFERIDA E TESTADA em ambiente isolado. NÃO IMPLANTADA.** Sem commit, push ou deploy.
Decisão do pastor (13/11): correção 2 (filtro de sexo) APROVADA e incluída; correção 1 (igreja com nome completo) ADIADA.
Histórico preservado: `unidade-minima.v1-sem-sexo.patch`, `MANIFESTO.v1-sem-sexo.sha256` e `~/meu-assessor-implantacao/unificado-min-v1-sem-sexo`.

## Conteúdo desta pasta
| Arquivo | O que é |
|---|---|
| `unidade-minima.patch` | v2. Diferença sobre o commit `cea874f`: rota `/api/v1/assistente`, perfil somente leitura do coordenador, `api/conversas.py`, filtro de sexo das rotas de membros (correção 2), testes e a rota na lista de POST permitidos (5 arquivos, +303/−4 linhas) |
| `MANIFESTO.sha256` | sha256 dos 174 arquivos da unidade montada (sem `dados/` e `credenciais/`, montados à parte) |
| `correcoes-opcionais.patch` | Só a correção 1 (igreja com nome completo), ADIADA e NÃO aplicada |

Montar/conferir: `python3 scripts/montar-unidade-minima.py` / `--conferir` → `~/meu-assessor-implantacao/unificado-min`.
Implantar/voltar: `docker-compose.unificado.yml` / `docker-compose.rollback.yml` (ver `docs/procedimento-atualizacao-backend-unificado.md`).

## Evidências (13/11/2026)
- Reprodutível: montagem do zero em outro HOME saiu idêntica; manifesto confere (174/174).
- Imagem de produção (Python 3.12), sem rede: 436 aprovados (421 do código atual + 15 da rota), 6 pulados.
- Subida como no override (código só leitura, banco descartável): `/health` 2,4 s; `/assistente`, `/planejador` e webhook → 401;
  0 reinício; 0 erro; nada gravado na pasta de código.
- `docker compose --dry-run … --no-deps app`: só o app é recriado (sem `--no-deps`, o Postgres seria recriado).
- Equivalência WhatsApp × Voice contra a unidade: 40/44. As 4 falhas: 2 = "igreja ambígua" nos DOIS canais com nomes fictícios que
  dividem a palavra "Exemplo" (correção 1 fora); 2 = esperam a política operacional em `/planejador` (fora do escopo).
- IA paga: nada novo é agendado; a rota exige sessão; `maUnificado` desligado; o app web não chama a rota.

## As duas correções
| | 1. Nome completo de igreja (`pastoral/liderancas.py`) | 2. Filtro de sexo da API (`api/rotas.py`) |
|---|---|---|
| Causa | Palavra de 6+ letras comum a duas igrejas deixa o nome completo ambíguo | A rota compara "masculino" com o cadastro, que guarda "M" |
| Impacto no distrito hoje | **Nenhum**: 7 igrejas, nenhuma palavra longa repetida | **Real**: cadastro tem 109 M e 181 F; `/membros/contagem?sexo=masculino` dá 0 |
| Quem sente | WhatsApp, app e Voice — só em distritos/igrejas com nomes parecidos | Voice no modo local (o atual) e quem usar a rota; o WhatsApp não (o cérebro já converte) |
| Risco de incluir | Baixo; muda o comportamento do WhatsApp só quando antes dava "ambígua" | Baixo; valor inválido dá 422 (antes dava 0, número errado) |
| Decisão do pastor (13/11) | **ADIADA** para a publicação do branch | **APROVADA e incluída na v2** |
Correção 1, se um dia for antecipada: `python3 scripts/montar-unidade-minima.py --com-correcoes --gerar-manifesto` (outra unidade e
outro manifesto) + apontar o override para `unificado-min-com-correcoes` — só com nova decisão do pastor.

## Validação da v2 (MA-UNIFICADO-05)
- Filtro de sexo: "masculino/homens/M/m" → M e "feminino/mulheres/F" → F (regra do cérebro do WhatsApp); valor inválido → 422
  (nunca vira "sem filtro"); por igreja e combinado com classificação; homens + mulheres + sem informação = total; sem login → 401.
- Imagem de produção, sem rede: 437 aprovados (421 + 16), 6 pulados. Arquivos vistos dentro do container = manifesto (174).
- Subida como no override: `/health` 2,3 s, 0 reinício, 0 erro. Reprodução independente idêntica.
- Voice no modo local (dados fictícios): homens 24 e mulheres 21 no cadastro → v1 dizia 0 e 0; v2 diz 24 e 21.
- Equivalência WhatsApp × Voice: 40/44; as 4 falhas são as já explicadas (correção 1 adiada; política em `/planejador`).
- Dry-run com `--no-deps`: só `meu-assessor-app-1` seria recriado (implantação e rollback).
