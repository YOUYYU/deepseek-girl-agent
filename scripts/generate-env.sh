#!/usr/bin/env sh
set -eu

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo_root=$(CDPATH= cd -- "${script_dir}/.." && pwd)
env_file="${repo_root}/.env"

if [ -e "${env_file}" ]; then
    echo ".env already exists; no changes were made."
    exit 0
fi

command -v openssl >/dev/null 2>&1 || {
    echo "openssl is required to generate secrets." >&2
    exit 1
}

umask 077
postgres_password=$(openssl rand -hex 24)
secret_key=$(openssl rand -hex 32)
fernet_key=$(openssl rand -base64 32 | tr '+/' '-_' | tr -d '\n')
searxng_secret=$(openssl rand -hex 32)

sed \
    -e "s|replace-with-a-random-database-password|${postgres_password}|" \
    -e "s|replace-with-at-least-32-random-characters|${secret_key}|" \
    -e "s|replace-with-a-valid-fernet-key|${fernet_key}|" \
    -e "s|replace-with-a-random-searxng-secret|${searxng_secret}|" \
    "${repo_root}/.env.example" > "${env_file}"

chmod 600 "${env_file}"
echo "Created .env with owner-only permissions. Secret values were not printed."
