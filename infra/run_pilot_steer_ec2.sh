#!/usr/bin/env bash
# Run the isolated 15-task STEER-Bench Go/No-Go pilot in /tmp/pilot_steer_ws on EC2 g5.4xlarge.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WS="/tmp/pilot_steer_ws"
VLLM_LOG="/tmp/pilot_vllm.log"
VRAM_LOG="/tmp/pilot_vram_samples.txt"
VLLM_PID=""
VRAM_PID=""

cleanup() {
  if [[ -n "$VRAM_PID" ]] && kill -0 "$VRAM_PID" 2>/dev/null; then
    kill "$VRAM_PID" 2>/dev/null || true
    wait "$VRAM_PID" 2>/dev/null || true
  fi
  if [[ -n "$VLLM_PID" ]] && kill -0 "$VLLM_PID" 2>/dev/null; then
    kill "$VLLM_PID" 2>/dev/null || true
    wait "$VLLM_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT

cd "$REPO_ROOT"
bash "$REPO_ROOT/infra/wait_for_external_jobs.sh"

# Load .env safely without printing secrets
if [[ -f "$REPO_ROOT/.env" ]]; then
  sed -i 's/\r$//' "$REPO_ROOT/.env"
  set -a
  # shellcheck disable=SC1091
  source "$REPO_ROOT/.env"
  set +a
fi

# shellcheck disable=SC1091
source "$REPO_ROOT/.venv/bin/activate"

echo "[1/4] Running Bedrock pilot slice (claude 15 tasks + nova_pro 3-task sanity)..."
python -B code/runtime/run_steer_pilot.py \
  --workspace "$WS" \
  --models claude,nova_pro

echo "[2/4] Starting local vLLM (--max-model-len 16384) for qwen25vl 3-task sanity..."
python -m vllm.entrypoints.openai.api_server \
  --model Qwen/Qwen2.5-VL-7B-Instruct \
  --host 127.0.0.1 \
  --port 8000 \
  --dtype bfloat16 \
  --quantization fp8 \
  --gpu-memory-utilization 0.88 \
  --max-model-len 16384 \
  --max-num-seqs 1 \
  --limit-mm-per-prompt '{"image": 2}' > "$VLLM_LOG" 2>&1 &
VLLM_PID=$!

for _ in $(seq 1 90); do
  if ! kill -0 "$VLLM_PID" 2>/dev/null; then
    tail -n 40 "$VLLM_LOG" || true
    exit 1
  fi
  if curl -sf http://127.0.0.1:8000/v1/models >/dev/null 2>&1; then
    break
  fi
  sleep 5
done

# Sample live nvidia-smi VRAM usage every 1s during qwen25vl multimodal screenshots
rm -f "$VRAM_LOG"
(
  while kill -0 "$VLLM_PID" 2>/dev/null; do
    nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits >> "$VRAM_LOG" 2>/dev/null || true
    sleep 1
  done
) &
VRAM_PID=$!

python -B code/runtime/run_steer_pilot.py \
  --workspace "$WS" \
  --models qwen25vl

kill "$VRAM_PID" 2>/dev/null || true
wait "$VRAM_PID" 2>/dev/null || true
VRAM_PID=""
kill "$VLLM_PID" 2>/dev/null || true
wait "$VLLM_PID" 2>/dev/null || true
VLLM_PID=""

echo "[3/4] Peak nvidia-smi VRAM during qwen25vl screenshots:"
sort -n "$VRAM_LOG" | tail -n 1 | awk '{print "PEAK_VRAM_MIB=" $1}'

echo "[4/4] Verifying study.py check & evaluate on $WS (and confirming main repo trials.csv untouched)..."
python -B code/study.py check --root "$WS"
python -B code/study.py evaluate --root "$WS"
echo "MAIN_TRIALS_LINE_COUNT=$(wc -l < code/inputs/trials.csv)"
python -B code/runtime/run_steer_pilot.py --workspace "$WS" --summarize-only
