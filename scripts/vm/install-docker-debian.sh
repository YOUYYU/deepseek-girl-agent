#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID} -ne 0 ]]; then
    echo "Run this script with sudo." >&2
    exit 1
fi

if [[ -z ${SUDO_USER:-} || ${SUDO_USER} == "root" ]]; then
    echo "Run with sudo from the regular VM account." >&2
    exit 1
fi

. /etc/os-release
if [[ ${ID} != "debian" || ${VERSION_CODENAME:-} != "bookworm" ]]; then
    echo "This installer supports Debian 12 (bookworm) only." >&2
    exit 1
fi

apt-get update
apt-get install -y ca-certificates curl

install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/debian/gpg \
    -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc

architecture="$(dpkg --print-architecture)"
echo "deb [arch=${architecture} signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian ${VERSION_CODENAME} stable" \
    > /etc/apt/sources.list.d/docker.list

apt-get update
apt-get install -y \
    containerd.io \
    docker-buildx-plugin \
    docker-ce \
    docker-ce-cli \
    docker-compose-plugin

install -m 0755 -d /etc/docker
if [[ ! -e /etc/docker/daemon.json ]]; then
    cat > /etc/docker/daemon.json <<'JSON'
{
  "log-driver": "local",
  "log-opts": {
    "max-file": "3",
    "max-size": "10m"
  }
}
JSON
fi

usermod -aG docker "${SUDO_USER}"
systemctl enable --now docker
systemctl restart docker

docker version --format 'Docker Engine {{.Server.Version}} installed.'
docker compose version
echo "Installation complete. Sign out and reconnect so Docker group membership takes effect."
