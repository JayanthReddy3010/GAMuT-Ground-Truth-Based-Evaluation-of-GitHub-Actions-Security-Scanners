#!/usr/bin/env bash
set -euo pipefail

export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CMD="${1:-start}"
if [ "$#" -gt 0 ]; then
  shift
fi

TMP_DOWNLOADS=()
_cleanup_downloads() {
  for f in "${TMP_DOWNLOADS[@]:-}"; do
    [ -n "$f" ] && rm -f "$f"
  done
}
trap _cleanup_downloads EXIT

_download_https_temp() {
  local url="$1"
  local tmp
  tmp="$(mktemp)"
  TMP_DOWNLOADS+=("$tmp")
  if ! curl -fsSL "$url" -o "$tmp" || [ ! -s "$tmp" ]; then
    echo "ERROR: Failed to download official installer from $url" >&2
    return 1
  fi
  echo "$tmp"
}

_node_major() {
  if ! command -v node >/dev/null 2>&1; then
    echo 0
    return
  fi
  node --version 2>/dev/null | sed 's/^v//' | cut -d. -f1 || echo 0
}

need_bootstrap=0
case "$CMD" in
  setup|start) need_bootstrap=1 ;;
esac

if [ "$need_bootstrap" -eq 1 ]; then
  ARCH="$(uname -m)"
  if [ "$ARCH" != "x86_64" ] && [ "$ARCH" != "amd64" ]; then
    echo "ERROR: Unsupported architecture '$ARCH'. Pinned GAMuT scanner images require x86_64/amd64." >&2
    exit 1
  fi

  if ! command -v python3 >/dev/null 2>&1 || ! command -v curl >/dev/null 2>&1; then
    if command -v apt-get >/dev/null 2>&1 && command -v sudo >/dev/null 2>&1; then
      echo "[bootstrap] Installing missing base packages (python3, python3-venv, curl, ca-certificates) via sudo apt-get..."
      sudo apt-get update -qq
      sudo apt-get install -y python3 python3-venv curl ca-certificates
    else
      echo "ERROR: python3 and curl are required. Install them via your system package manager and retry." >&2
      exit 1
    fi
  fi

  if ! command -v uv >/dev/null 2>&1; then
    echo "[bootstrap] Downloading official Astral uv installer over HTTPS (https://astral.sh/uv/install.sh)..."
    UV_SCRIPT="$(_download_https_temp "https://astral.sh/uv/install.sh")"
    sh "$UV_SCRIPT"
    export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
  fi

  if ! uv python find 3.13 >/dev/null 2>&1; then
    echo "[bootstrap] Provisioning Python 3.13 via uv..."
    uv python install 3.13
  fi

  NODE_MAJOR="$(_node_major)"
  if [ "${NODE_MAJOR:-0}" -lt 20 ] || ! command -v npm >/dev/null 2>&1; then
    if command -v apt-get >/dev/null 2>&1 && command -v sudo >/dev/null 2>&1; then
      echo "[bootstrap] Provisioning Node.js 22.x LTS via official NodeSource apt setup (requires sudo)..."
      NS_SCRIPT="$(_download_https_temp "https://deb.nodesource.com/setup_22.x")"
      sudo -E bash "$NS_SCRIPT"
      sudo apt-get install -y nodejs
    else
      echo "ERROR: Node.js >= 20 and npm are required. Install Node.js 22 LTS and retry." >&2
      exit 1
    fi
  fi

  # P1-01: Automatic Ubuntu Docker Engine + Compose v2 provisioning (preserving existing installs)
  if ! command -v docker >/dev/null 2>&1; then
    if [ -r /etc/os-release ] && grep -qiE '^ID=ubuntu|^ID_LIKE=.*ubuntu' /etc/os-release && command -v apt-get >/dev/null 2>&1 && command -v sudo >/dev/null 2>&1; then
      echo "[bootstrap] Installing Docker Engine and Compose v2 via Ubuntu apt-get (requires sudo)..."
      sudo apt-get update -qq
      sudo apt-get install -y ca-certificates curl gnupg
      if ! sudo apt-get install -y docker.io docker-compose-v2 2>/dev/null; then
        echo "[bootstrap] Falling back to official Docker GPG-signed apt repository..."
        sudo install -m 0755 -d /etc/apt/keyrings
        GPG_TMP="$(_download_https_temp "https://download.docker.com/linux/ubuntu/gpg")"
        sudo gpg --dearmor --yes -o /etc/apt/keyrings/docker.gpg "$GPG_TMP"
        sudo chmod a+r /etc/apt/keyrings/docker.gpg
        CODENAME="$(. /etc/os-release && echo "${VERSION_CODENAME:-noble}")"
        echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $CODENAME stable" | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
        sudo apt-get update -qq
        sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
      fi
    else
      echo "ERROR: Docker Engine + Compose v2 are required. See https://docs.docker.com/engine/install/ubuntu/" >&2
      exit 1
    fi
  elif ! docker compose version >/dev/null 2>&1; then
    if [ -r /etc/os-release ] && grep -qiE '^ID=ubuntu|^ID_LIKE=.*ubuntu' /etc/os-release && command -v apt-get >/dev/null 2>&1 && command -v sudo >/dev/null 2>&1; then
      echo "[bootstrap] Docker is installed but Compose v2 plugin is missing; installing Compose v2..."
      sudo apt-get update -qq
      if dpkg -s docker-ce >/dev/null 2>&1 || dpkg -s docker-ce-cli >/dev/null 2>&1; then
        sudo apt-get install -y docker-compose-plugin
      else
        sudo apt-get install -y docker-compose-v2
      fi
    else
      echo "ERROR: Docker Compose v2 plugin is required ('docker compose version' failed)." >&2
      exit 1
    fi
  fi

  if ! docker info >/dev/null 2>&1; then
    if command -v systemctl >/dev/null 2>&1 && command -v sudo >/dev/null 2>&1; then
      echo "[bootstrap] Starting Docker daemon via sudo systemctl enable --now docker..."
      sudo systemctl enable --now docker || true
    fi
    if ! docker info >/dev/null 2>&1; then
      if ! id -nG "$USER" | tr ' ' '\n' | grep -qx docker && command -v sudo >/dev/null 2>&1; then
        echo "[bootstrap] Adding user '$USER' to 'docker' group (note: docker group grants root-equivalent container access)."
        sudo usermod -aG docker "$USER"
        echo "Action required: log out and log back in (or run 'newgrp docker'), then resume with: ./gamut.sh $CMD" >&2
        exit 1
      fi
      echo "ERROR: Docker daemon is not accessible. Ensure Docker is running and user '$USER' has permission, then retry." >&2
      exit 1
    fi
  fi
fi

if [ -x "$REPO_DIR/.venv/bin/python" ]; then
  exec "$REPO_DIR/.venv/bin/python" "$REPO_DIR/scripts/gamut_dev.py" "$CMD" "$@"
fi
exec python3 "$REPO_DIR/scripts/gamut_dev.py" "$CMD" "$@"
