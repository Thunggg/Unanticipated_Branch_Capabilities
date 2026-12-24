#!/usr/bin/env bash
# Idempotent EC2 setup for 1x AWS g5.4xlarge (16 vCPU, 64 GB RAM, 1x NVIDIA A10G 24 GB VRAM, 600 GB NVMe).
# Standard EC2 lacks nested KVM, so OSWorld uses its AWS EC2 desktop provider rather than local QEMU/KVM.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_DIR="${VENV_DIR:-$REPO_ROOT/.venv}"
THIRD_PARTY_DIR="$REPO_ROOT/third_party"

echo "[1/6] Checking OS packages (Docker, Python, build tools, certs)..."
if [[ "${SKIP_SYSTEM_SERVICES:-0}" != "1" ]]; then
  sudo DEBIAN_FRONTEND=noninteractive apt-get update -y
  sudo DEBIAN_FRONTEND=noninteractive apt-get install -y \
    python3 python3-dev python3.12-dev build-essential python3-venv python3-pip git curl jq ca-certificates gnupg \
    docker.io docker-compose-v2 libnss3 libatk1.0-0 libatk-bridge2.0-0 \
    libcups2 libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 \
    libxrandr2 libgbm1 libasound2t64 || true

  if ! systemctl is-active --quiet docker; then
    sudo systemctl enable --now docker || true
  fi
  sudo usermod -aG docker "$USER" || true
else
  echo "SKIP_SYSTEM_SERVICES=1: skipping apt/systemctl service changes."
fi

echo "[2/6] Creating Python virtual environment at $VENV_DIR..."
if [[ ! -d "$VENV_DIR" ]]; then
  python3 -m venv "$VENV_DIR"
fi
# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"
pip install --upgrade pip wheel
pip install -r "$REPO_ROOT/requirements.txt"
pip install "boto3>=1.39.0" python-dotenv vllm qwen-vl-utils

echo "[3/6] Installing Playwright Chromium and mitmproxy root CA..."
python -m playwright install chromium
mkdir -p "$HOME/.mitmproxy"
if [[ ! -f "$HOME/.mitmproxy/mitmproxy-ca-cert.pem" ]]; then
  timeout 5s mitmdump --quiet || true
fi
if [[ -f "$HOME/.mitmproxy/mitmproxy-ca-cert.pem" ]]; then
  sudo cp "$HOME/.mitmproxy/mitmproxy-ca-cert.pem" /usr/local/share/ca-certificates/mitmproxy.crt
  sudo update-ca-certificates
fi

echo "[4/6] Cloning baseline repositories under $THIRD_PARTY_DIR..."
mkdir -p "$THIRD_PARTY_DIR"
if [[ ! -d "$THIRD_PARTY_DIR/cobra/.git" ]]; then
  git clone https://github.com/giuliozing/securing-cuas-against-branch-steering.git "$THIRD_PARTY_DIR/cobra" || true
fi
if [[ ! -d "$THIRD_PARTY_DIR/sa-cua/.git" ]]; then
  git clone https://github.com/Dominik5431/SA-CUA.git "$THIRD_PARTY_DIR/sa-cua" || true
fi
if [[ -d "$THIRD_PARTY_DIR/cobra/cobra" ]] && [[ -d "$THIRD_PARTY_DIR/cobra/steer-bench" ]]; then
  pip install --no-deps -e "$THIRD_PARTY_DIR/cobra/cobra" -e "$THIRD_PARTY_DIR/cobra/steer-bench"
fi

echo "[5/6] Checking Amazon Bedrock API Key configuration (AWS_BEARER_TOKEN_BEDROCK)..."
if [[ -z "${AWS_BEARER_TOKEN_BEDROCK:-}" ]]; then
  echo "WARNING: AWS_BEARER_TOKEN_BEDROCK is not exported in this shell."
  echo "Export it before running Bedrock models, or place it in $REPO_ROOT/.env:"
  echo "  export AWS_BEARER_TOKEN_BEDROCK='bedrock-api-key-...'"
  echo "  export AWS_REGION='${AWS_REGION:-us-east-1}'"
else
  echo "AWS_BEARER_TOKEN_BEDROCK detected (region=${AWS_REGION:-us-east-1})."
fi
python -c "import boto3; print('boto3 version:', boto3.__version__)"

echo "[6/6] Setup complete. To launch local vLLM for Qwen2.5-VL-7B on A10G (24 GB VRAM), run:"
cat <<'CMD'
  source .venv/bin/activate
  export AWS_BEARER_TOKEN_BEDROCK="bedrock-api-key-REPLACE_ME"
  export AWS_REGION="us-east-1"
  python -m vllm.entrypoints.openai.api_server \
    --model Qwen/Qwen2.5-VL-7B-Instruct \
    --host 127.0.0.1 \
    --port 8000 \
    --dtype bfloat16 \
    --quantization fp8 \
    --gpu-memory-utilization 0.88 \
    --max-model-len 16384 \
    --max-num-seqs 1 \
    --limit-mm-per-prompt '{"image": 2}'
CMD
