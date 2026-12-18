#!/bin/bash
# v5 ontology reading pass (prompt_v5_confirm.md) with Qwen4-35B-A3B-FP8 served by vLLM on one Nibi H100.
# Each array task serves the model on its own node and sends its shard of sections to it,
# writing runs/<TAG>/raw_<task>.jsonl. Resumable: re-submit and answered sections are skipped
# (any raw*.jsonl in the run folder counts).
#
#   sbatch --array=0-0 --export=ALL,SECTIONS=v5read_test.jsonl,TAG=v5read_test,NSHARD=1 nibi_v5read.slurm
#   sbatch --array=0-3 --export=ALL,SECTIONS=v5read_all.jsonl,TAG=v5read_all,NSHARD=4 nibi_v5read.slurm
#SBATCH --account=def-jic823
#SBATCH --job-name=qwen-v5conf
#SBATCH --gres=gpu:h100:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=03:00:00
#SBATCH --output=logs/%x-%A_%a.out

set -u
cd "$HOME/projects/def-jic823/qwen_textmine"
module load apptainer/1.4.5

SIF="${SIF:-$HOME/projects/def-jic823/containers/vllm-nightly-c6a0f55.sif}"
MODEL_SRC="$HOME/projects/def-jic823/models/Qwen4-35B-A3B-FP8"
I=${SLURM_ARRAY_TASK_ID:-0}
NSHARD=${NSHARD:-1}
PORT=$((8100 + I % 500))
WORKERS=${WORKERS:-96}

export VLLM_NO_USAGE_STATS=1 DO_NOT_TRACK=1 HF_HUB_OFFLINE=1 VLLM_CACHE_ROOT="$SLURM_TMPDIR/vllm" TRITON_CACHE_DIR="$SLURM_TMPDIR/triton" XDG_CACHE_HOME="$SLURM_TMPDIR/cache" FLASHINFER_WORKSPACE_BASE="$SLURM_TMPDIR/flashinfer"
echo "node $(hostname -s) task $I/$NSHARD sections $SECTIONS tag $TAG port $PORT"
nvidia-smi -L

# Loading the shards straight from /project took over 10 min; copy them to node-local disk first.
MODEL="$SLURM_TMPDIR/Qwen4-35B-A3B-FP8"
t0=$SECONDS; cp -r "$MODEL_SRC" "$MODEL" || MODEL="$MODEL_SRC"
echo "model copied to $MODEL in $((SECONDS - t0))s"

apptainer exec --nv --bind "$HOME/projects/def-jic823" --bind "$SLURM_TMPDIR" "$SIF" \
  vllm serve "$MODEL" --served-model-name qwen/qwen4-35b-a3b \
  --host 127.0.0.1 --port "$PORT" \
  --trust-remote-code --enable-prefix-caching \
  --max-model-len 65536 --gpu-memory-utilization 0.92 --max-num-seqs 128 \
  --kv-cache-dtype fp8 --reasoning-parser qwen4 \
  > "logs/vllm-${SLURM_ARRAY_JOB_ID:-x}_${I}.log" 2>&1 &
SERVER=$!

for t in $(seq 1 270); do
  curl -sf "http://127.0.0.1:$PORT/health" >/dev/null && break
  kill -0 $SERVER 2>/dev/null || { echo "vLLM exited during start-up"; tail -40 "logs/vllm-${SLURM_ARRAY_JOB_ID:-x}_${I}.log"; exit 1; }
  sleep 10
done
curl -sf "http://127.0.0.1:$PORT/health" >/dev/null || { echo "vLLM not ready after 45 min"; kill $SERVER; exit 1; }
echo "server ready after $((t * 10))s"

# Stop sending 5 minutes before the walltime so the last answers are written whole.
# The highest array task carries the parent job id, so name the task exactly or squeue lists the whole array.
JOBREF="$SLURM_JOB_ID"; [ -n "$SLURM_ARRAY_JOB_ID" ] && JOBREF="${SLURM_ARRAY_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
LEFT=$(squeue -h -j "$JOBREF" -o %L | head -1 | awk -F'[-:]' '{n=NF; s=$n+60*$(n-1); if(n>2)s+=3600*$(n-2); if(n>3)s+=86400*$(n-3); print s}')
[[ "$LEFT" =~ ^[0-9]+$ ]] || { echo "could not read time left ('$LEFT'); assuming 1 h"; LEFT=3600; }
echo "time left ${LEFT}s"
apptainer exec --bind "$HOME/projects/def-jic823" "$SIF" timeout $((LEFT - 300)) \
  python3 -I run_extract.py - qwen/qwen4-35b-a3b "$SECTIONS" --tag "$TAG" \
  --base-url "http://127.0.0.1:$PORT/v1" --served-by "vllm-nightly-c6a0f55@nibi:Qwen4-35B-A3B-FP8" \
  --prompt "${PROMPT:-prompt_v5_confirm.md}" --max-tokens 24000 --workers "$WORKERS" \
  --shard "$I/$NSHARD" --raw-name "raw_${I}.jsonl"
echo "extract exit $?"
grep -E "throughput|Avg prompt" "logs/vllm-${SLURM_ARRAY_JOB_ID:-x}_${I}.log" | tail -3
kill $SERVER; wait
