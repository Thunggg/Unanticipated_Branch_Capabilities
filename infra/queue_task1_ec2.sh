#!/usr/bin/env bash
# Queue Task 1 on EC2 g5.4xlarge strictly after an active PID exits.
# Does not restart Docker or system services while waiting or running.
set -euo pipefail

WAIT_PID="${1:-}"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VLLM_LOG="${VLLM_LOG:-$HOME/u9_task1_vllm.log}"
VLLM_PID=""

cleanup() {
  if [[ -n "$VLLM_PID" ]] && kill -0 "$VLLM_PID" 2>/dev/null; then
    echo "[cleanup] Stopping temporary vLLM server (PID $VLLM_PID)..."
    kill "$VLLM_PID" 2>/dev/null || true
    wait "$VLLM_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT

cd "$REPO_ROOT"

if [[ -n "$WAIT_PID" ]]; then
  echo "[queue] Waiting for PID $WAIT_PID to finish before starting Task 1..."
  while kill -0 "$WAIT_PID" 2>/dev/null; do
    sleep 15
  done
  echo "[queue] PID $WAIT_PID has finished at $(date -u +%Y-%m-%dT%H:%M:%SZ)."
fi

echo "[preflight] GPU and memory status after previous task:"
nvidia-smi --query-gpu=name,memory.total,memory.used,utilization.gpu --format=csv,noheader || true
free -h

# Load .env safely without printing secrets (strip Windows CRLF if present)
if [[ -f "$REPO_ROOT/.env" ]]; then
  sed -i 's/\r$//' "$REPO_ROOT/.env"
  set -a
  # shellcheck disable=SC1091
  source "$REPO_ROOT/.env"
  set +a
fi

echo "[step 1] Running setup_ec2_g5.sh in isolated venv (at $(date -u +%H:%M:%SZ))..."
export SKIP_SYSTEM_SERVICES="${SKIP_SYSTEM_SERVICES:-0}"
bash "$REPO_ROOT/infra/setup_ec2_g5.sh"

# shellcheck disable=SC1091
source "$REPO_ROOT/.venv/bin/activate"

echo "[step 2] Running check_monitor.py, check_study.py, and pytest (at $(date -u +%H:%M:%SZ))..."
python -B code/check_monitor.py
python -B code/check_study.py
pytest -q code/runtime/tests/

echo "[step 3] Running Bedrock smoke tests (claude, nova_pro) (at $(date -u +%H:%M:%SZ))..."
python -B code/runtime/smoke_test_models.py --provider bedrock --model claude
python -B code/runtime/smoke_test_models.py --provider bedrock --model nova_pro

echo "[step 4] Starting local vLLM server for Qwen/Qwen2.5-VL-7B-Instruct (at $(date -u +%H:%M:%SZ))..."
python -m vllm.entrypoints.openai.api_server \
  --model Qwen/Qwen2.5-VL-7B-Instruct \
  --host 127.0.0.1 \
  --port 8000 \
  --dtype bfloat16 \
  --quantization fp8 \
  --gpu-memory-utilization 0.88 \
  --max-model-len 8192 \
  --max-num-seqs 1 \
  --limit-mm-per-prompt '{"image": 2}' > "$VLLM_LOG" 2>&1 &
VLLM_PID=$!

echo "[step 4b] Waiting for local vLLM health endpoint on 127.0.0.1:8000..."
READY=0
for _ in $(seq 1 90); do
  if ! kill -0 "$VLLM_PID" 2>/dev/null; then
    echo "ERROR: vLLM server exited early. Last 40 lines of $VLLM_LOG:"
    tail -n 40 "$VLLM_LOG" || true
    exit 1
  fi
  if curl -sf http://127.0.0.1:8000/v1/models >/dev/null 2>&1; then
    READY=1
    break
  fi
  sleep 5
done

if [[ "$READY" -ne 1 ]]; then
  echo "ERROR: vLLM server timed out waiting for readiness. Last 40 lines of $VLLM_LOG:"
  tail -n 40 "$VLLM_LOG" || true
  exit 1
fi

echo "[step 5] Running local vLLM smoke test (qwen25vl) (at $(date -u +%H:%M:%SZ))..."
python -B code/runtime/smoke_test_models.py --provider vllm --model qwen25vl

echo "TASK1_ALL_CHECKS_PASSED at $(date -u +%H:%M:%SZ)"
