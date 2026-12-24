#!/usr/bin/env bash
# Wait until external jobs (hpp_v3_queue / run_queued_v3.sh / hierarchical_private_prototype.cli)
# finish completely AND GPU has >= 20000 MiB free with zero active compute PIDs.
set -euo pipefail

MIN_FREE_MIB="${MIN_FREE_MIB:-20000}"
POLL_SECS="${POLL_SECS:-15}"

echo "[wait-guard] Checking external jobs before starting next task..."
while true; do
  # 1. Check real processes matching run_queued_v3.sh or hierarchical_private_prototype.cli (exclude tmux/grep/this script).
  ext_procs="$(pgrep -af 'run_queued_v3\.sh|hierarchical_private_prototype\.cli' 2>/dev/null \
    | grep -v -E '(^|[[:space:]])(tmux|grep|pgrep)([[:space:]]|$)' \
    | grep -v "wait_for_external_jobs\.sh" || true)"

  # 2. Check tmux session hpp_v3_queue.
  tmux_alive=0
  if tmux has-session -t hpp_v3_queue 2>/dev/null; then
    tmux_alive=1
  fi

  # 3. Check GPU free VRAM >= MIN_FREE_MIB and zero compute PIDs on GPU.
  gpu_free="$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits 2>/dev/null | head -n1 | tr -d ' ' || echo 0)"
  gpu_pids="$(nvidia-smi --query-compute-apps=pid --format=csv,noheader 2>/dev/null | tr -d ' ' || true)"

  if [[ -z "$ext_procs" ]] && [[ "$tmux_alive" -eq 0 ]] && [[ "${gpu_free:-0}" -ge "$MIN_FREE_MIB" ]] && [[ -z "$gpu_pids" ]]; then
    echo "[wait-guard] All clear at $(date -u +%Y-%m-%dT%H:%M:%SZ): no external processes, no hpp_v3_queue tmux session, GPU free=${gpu_free} MiB."
    break
  fi

  echo "[wait-guard] Waiting (${POLL_SECS}s): ext_procs=$([[ -n "$ext_procs" ]] && echo yes || echo no), tmux_hpp_v3_queue=${tmux_alive}, gpu_free=${gpu_free:-0}MiB, gpu_pids=$([[ -n "$gpu_pids" ]] && echo yes || echo no)"
  sleep "$POLL_SECS"
done
