#!/bin/sh
# Futuro uso em imagem PostgreSQL homologada. Não é invocado pelo Compose atual.
# Acesso ao banco somente sob autorização operacional separada.
set -eu
umask 077
[ -z "${PGPASSWORD:-}" ] || {
    printf '%s\n' 'Senha herdada não permitida no backup' >&2; exit 2;
}
[ "$#" -eq 0 ] || { printf '%s\n' 'Argumentos não permitidos' >&2; exit 2; }
# Destino fixo; nunca usar o diretório do projeto como fallback.
[ -d /backups ] && [ ! -L /backups ] || {
    printf '%s\n' 'Destino de backup inválido' >&2; exit 2;
}
# PGPASSFILE será provisionado separadamente; não aceitar senha em argumentos.
[ -n "${PGPASSFILE:-}" ] && [ -f "$PGPASSFILE" ] && [ ! -L "$PGPASSFILE" ] || {
    printf '%s\n' 'Autenticação de backup indisponível' >&2; exit 2;
}
stage=$(mktemp -d /backups/.incompleto.XXXXXXXX) || exit 1
cleanup() { rm -rf -- "$stage"; }
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
# Secrets montados podem ser 0444; libpq exige passfile privado. A cópia fica
# somente no staging 0700 e nunca é publicada junto dos dumps.
if ! cp "$PGPASSFILE" "$stage/.pgpass" 2>/dev/null || ! chmod 600 "$stage/.pgpass"; then
    printf '%s\n' 'Não foi possível preparar autenticação privada' >&2; exit 1
fi
PGPASSFILE="$stage/.pgpass"
export PGPASSFILE
# Os três bancos fazem parte do conjunto. Não aceitar nomes fornecidos pelo usuário.
for banco in assessor evolution n8n; do
    if ! pg_dump -h postgres -p 5432 -U assessor_backup -d "$banco" \
        --format=custom --no-owner --file="$stage/$banco.dump" >/dev/null 2>&1; then
        printf '%s\n' 'Falha no dump; conjunto não publicado' >&2; exit 1
    fi
    if [ ! -s "$stage/$banco.dump" ] || \
       ! pg_restore --list "$stage/$banco.dump" >/dev/null 2>&1; then
        printf '%s\n' 'Arquivo de backup inválido; conjunto não publicado' >&2; exit 1
    fi
done
# Diretório de publicação exclusivo. Incompletude permanece explícita até CONCLUIDO.
# Nenhuma retenção destrutiva ou cópia externa é executada por este script.
final=$(mktemp -d /backups/conjunto.XXXXXXXX) || exit 1
for banco in assessor evolution n8n; do
    if ! ln "$stage/$banco.dump" "$final/$banco.dump"; then
        printf '%s\n' 'Publicação incompleta; conjunto não utilizável' >&2; exit 1
    fi
done
printf '%s\n' 'assessor evolution n8n' > "$final/CONCLUIDO"
printf '%s\n' 'Conjunto local publicado; restauração e cópia externa pendentes'
