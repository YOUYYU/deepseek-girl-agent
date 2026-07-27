#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
env_file="${repo_root}/.env"

if [[ -e ${env_file} ]]; then
    echo "${env_file} already exists; leaving it unchanged."
    exit 0
fi

umask 077
postgres_password="$(openssl rand -hex 24)"
secret_key="$(openssl rand -hex 32)"
fernet_key="$(openssl rand -base64 32 | tr '+/' '-_' | tr -d '\n')"
searxng_secret="$(openssl rand -hex 32)"

cat > "${env_file}" <<EOF
POSTGRES_PASSWORD=${postgres_password}
SECRET_KEY=${secret_key}
FERNET_KEY=${fernet_key}
FERNET_PREVIOUS_KEYS=
SEARXNG_SECRET=${searxng_secret}

COOKIE_SECURE=false
COOKIE_DOMAIN=
ALLOWED_DEEPSEEK_MODELS=deepseek-v4-flash,deepseek-v4-pro
MAX_USERS=1000
MAX_CONVERSATIONS_PER_USER=50
MAX_CONCURRENT_CHATS=10
DAILY_MESSAGES_PER_USER=100
EOF

chmod 600 "${env_file}"
echo "Created ${env_file} with mode 600. Secret values were not printed."
