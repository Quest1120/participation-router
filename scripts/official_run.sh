#!/usr/bin/env bash
# The official Room Benchmark run on the scored chats, as one command.
#
# This is the maintainers' convenience script. It spends real money on model APIs, assumes two virtual
# environments in the repository root (see "Environment" below) and can read API keys from the macOS
# keychain. Nothing in it is needed to use the benchmark: the portable equivalent is the list of commands
# under "By hand" below, which `--dry-run` also prints for your paths.
#
# The scored chats are published once two people have labelled them and the labels are frozen (see
# benchmark/README.md). In a copy of the repository without benchmark/scored this script says so and stops
# before step 1; every command below is for once the scored chats are published.
#
#   scripts/official_run.sh [--dry-run] [--yes] [--resolutions FILE.csv] [LABELS_A.jsonl LABELS_B.jsonl]
#
# Steps, in order (any failure stops the run). A run whose results file already exists is skipped, so after a
# failure in (b) or (c) rerun the script to resume; --force reruns (and repays) every run.
#   1. room-benchmark gold A B [--resolutions R]   → benchmark/labels/gold.jsonl (+ disagreements.csv)
#   2. room-benchmark check                        → structure + coverage of the scored chats
#   3. room-benchmark freeze                       → benchmark/FROZEN.sha256
#   4. room-benchmark check --frozen               → every frozen hash verifies
#   5. cost estimate + confirmation (skip with --yes)
#   6. the runs:  (a) main venv: baselines, our judge on DeepSeek + Opus, MAF + elizaOS on DeepSeek, 3 runs
#                 (b) Aurelio venv: Aurelio, 3 runs
#                 (c) main venv: MAF + elizaOS on Claude Opus 5.5, 1 run
#   7. room-benchmark merge a b c → results/scored/merged.md, and the big table → results/scored/summary.md
#
# LABELS_A and LABELS_B are the two labellers' files (`room-benchmark import` writes them); the defaults are
# benchmark/labels/labeller-a.jsonl and benchmark/labels/labeller-b.jsonl.
#
# API keys: SILICONFLOW_API_KEY and ANTHROPIC_API_KEY are taken from the environment when they are set
# (`export SILICONFLOW_API_KEY=...`). Only when one is unset does the script fall back to the macOS keychain
# (items siliconflow-benchmark and anthropic-benchmark, read with `security`). A keychain key is set inline
# in the environment of the one command that needs it; an exported key is visible to every command, as any
# exported variable is. Neither is echoed: --dry-run prints the command with the lookup unexpanded.
#
# Environment:
#   RB          main-venv room-benchmark   (default .venv/bin/room-benchmark)
#   PY          main-venv python           (default .venv/bin/python)
#   AURELIO_RB  Aurelio-venv room-benchmark (default .venv-aurelio/bin/room-benchmark; AURELIO_PY still accepted)
#   OFFICIAL_RUN_CHATS / OFFICIAL_RUN_LABELS / OFFICIAL_RUN_OUT
#               override the chats folder, the gold labels and the results folder. For the script's own tests
#               on the practice chats only; the official run leaves them unset.
#
# The two environments: the main one has this package plus the Microsoft Agent Framework and elizaOS
# adapters' dependencies (adapters/maf/requirements.txt; `npm ci` in adapters/elizaos); the Aurelio one has
# this package plus adapters/aurelio/requirements.txt, which pins an openai version the main one cannot share.
#
# By hand (any OS; export the two keys first, run from the repository root, once the scored chats are published):
#   room-benchmark gold A.jsonl B.jsonl [--resolutions R.csv]
#   room-benchmark check && room-benchmark freeze && room-benchmark check --frozen
#   C="--chats benchmark/scored --labels benchmark/labels/gold.jsonl"
#   room-benchmark run $C --judge siliconflow --judge anthropic --oss maf --oss elizaos --runs 3 --save results/scored/a.json
#   room-benchmark run $C --no-baselines --oss aurelio --runs 3 --save results/scored/b.json      # Aurelio environment
#   room-benchmark run $C --no-baselines --oss maf:anthropic --oss elizaos:anthropic --runs 1 --save results/scored/c.json
#   room-benchmark merge results/scored/{a,b,c}.json --labels benchmark/labels/gold.jsonl --out results/scored/merged.md
#   python -m participation_router.summary results/scored/{a,b,c}.json --labels benchmark/labels/gold.jsonl --out results/scored/summary.md
set -euo pipefail

cd "$(dirname "$0")/.."

DRY_RUN=0
YES=0
FORCE=0
RESOLUTIONS=""
POSITIONAL=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --yes|-y) YES=1 ;;
    --force) FORCE=1 ;;
    --resolutions) RESOLUTIONS="${2:?--resolutions needs a file}"; shift ;;
    --resolutions=*) RESOLUTIONS="${1#*=}" ;;
    -h|--help) sed -n '2,/^set -euo pipefail$/p' "$0" | sed '$d' | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*) echo "✗ unknown option: $1" >&2; exit 2 ;;
    *) POSITIONAL+=("$1") ;;
  esac
  shift
done
if [[ ${#POSITIONAL[@]} -ne 0 && ${#POSITIONAL[@]} -ne 2 ]]; then
  echo "✗ give both labeller files or neither (default benchmark/labels/labeller-a.jsonl benchmark/labels/labeller-b.jsonl)" >&2
  exit 2
fi
LABELS_A="${POSITIONAL[0]:-benchmark/labels/labeller-a.jsonl}"
LABELS_B="${POSITIONAL[1]:-benchmark/labels/labeller-b.jsonl}"

RB="${RB:-.venv/bin/room-benchmark}"
PY="${PY:-.venv/bin/python}"
AURELIO_RB="${AURELIO_RB:-${AURELIO_PY:-.venv-aurelio/bin/room-benchmark}}"
CHATS="${OFFICIAL_RUN_CHATS:-benchmark/scored}"
GOLD="${OFFICIAL_RUN_LABELS:-benchmark/labels/gold.jsonl}"
OUT="${OFFICIAL_RUN_OUT:-results/scored}"

# An exported key wins; the keychain lookup runs only when the variable is unset or empty. Single-quoted on
# purpose: the text is printed as it stands and expanded only by the `eval` of the command that needs it.
SF_KEY='SILICONFLOW_API_KEY="${SILICONFLOW_API_KEY:-$(security find-generic-password -s siliconflow-benchmark -w 2>/dev/null)}"'
AN_KEY='ANTHROPIC_API_KEY="${ANTHROPIC_API_KEY:-$(security find-generic-password -s anthropic-benchmark -w 2>/dev/null)}"'

q() { printf '%q' "$1"; }

# Print a command (keys unexpanded), then run it unless --dry-run.
step() {
  local title="$1" cmd="$2"
  echo
  echo "== $title"
  echo "+ $cmd"
  if [[ $DRY_RUN -eq 0 ]]; then
    eval "$cmd"
  fi
}

if [[ $DRY_RUN -eq 0 ]] && ! compgen -G "$CHATS/*.room.json" >/dev/null; then
  echo "✗ The scored chats are not in this copy of the repository (no chats in $CHATS): they are published once two people have labelled them and the labels are frozen." >&2
  exit 2
fi

if [[ $DRY_RUN -eq 0 ]]; then
  for f in "$LABELS_A" "$LABELS_B" ${RESOLUTIONS:+"$RESOLUTIONS"}; do
    [[ -f "$f" ]] || { echo "✗ missing file: $f" >&2; exit 1; }
  done
  for x in "$RB" "$PY" "$AURELIO_RB"; do
    [[ -x "$x" ]] || { echo "✗ not executable: $x (set RB / PY / AURELIO_RB)" >&2; exit 1; }
  done
  # A missing key would not stop `run` (each call would just score as an error), so check both up front:
  # the exported variable first, then the keychain item. No -w: the secret itself is never read here.
  for pair in SILICONFLOW_API_KEY:siliconflow-benchmark ANTHROPIC_API_KEY:anthropic-benchmark; do
    var="${pair%%:*}"; item="${pair#*:}"
    [[ -n "${!var:-}" ]] && continue
    if ! command -v security >/dev/null 2>&1; then
      echo "✗ $var is not set (export it; no macOS keychain on this system)" >&2; exit 1
    fi
    security find-generic-password -s "$item" >/dev/null 2>&1 \
      || { echo "✗ $var is not set and the keychain item $item is missing" >&2; exit 1; }
  done
fi

RES_ARG=""
[[ -n "$RESOLUTIONS" ]] && RES_ARG=" --resolutions $(q "$RESOLUTIONS")"

# ---------------------------------------------------------------- 1–4: gold labels, check, freeze, verify
step "1. gold labels from the two labellers" "$(q "$RB") gold $(q "$LABELS_A") $(q "$LABELS_B")$RES_ARG"
step "2. check the scored chats" "$(q "$RB") check"
step "3. freeze the exam" "$(q "$RB") freeze"
step "4. verify the frozen hashes" "$(q "$RB") check --frozen"

# ---------------------------------------------------------------- 5: estimate + confirmation
echo
echo "== 5. estimate (every message counted, open ones included)"
if [[ -x "$PY" ]]; then
  "$PY" - "$CHATS" <<'EOF'
import json
import sys
from pathlib import Path

chats = Path(sys.argv[1])
n = seats = 0
for room_path in sorted(chats.glob("*.room.json")):
    ai = len(json.loads(room_path.read_text(encoding="utf-8"))["ai_members"])
    msgs = [json.loads(x) for x in (chats / room_path.name.replace(".room.json", ".jsonl")).read_text(
        encoding="utf-8").splitlines() if x.strip()]
    people = sum(1 for m in msgs if not m.get("sender_is_ai"))
    n += people
    seats += people * ai            # elizaOS asks once per AI member per message
# Measured on the practice run (2026-11-19): 348 Opus 5.5 calls cost ≈ $3.40 → ≈ $0.0098 per call. Scored chats
# are longer than the practice ones, so prompts (and the bill) can run somewhat higher.
per_call = 0.0098
deepseek = 3 * (n + 2 * n + seats)            # (a) judge + MAF (2 variants) + elizaOS, 3 runs
embeddings = 3 * 2 * n                        # (b) Aurelio, 2 variants, 3 runs (+ route embeddings)
opus = 3 * n + 2 * n + seats                  # (a) judge on Opus, 3 runs; (c) MAF ×2 + elizaOS, 1 run
opus_likely = round(3 * n * 0.65) + 2 * n + seats   # judge asked on ~59% of practice messages since the
                                                    # 23 Nov change to rules 5 and 7; 65% leaves a margin
print(f"{n} person messages in {chats} · {seats} (message, AI member) pairs")
print(f"  DeepSeek-V4.1-Flash calls (SiliconFlow): ≤ {deepseek:,}")
print(f"  embedding calls (SiliconFlow):           ≈ {embeddings:,}")
print(f"  Claude Opus 5.5 calls:                   ≈ {opus_likely:,} (≤ {opus:,})  ≈ ${opus_likely * per_call:,.0f} (≤ ${opus * per_call:,.0f}) at the practice price of $0.0098/call")
print(f"  (longer chats than practice → longer prompts; leave some headroom)")
EOF
else
  echo "(no $PY: estimate skipped)"
fi
if [[ $DRY_RUN -eq 0 && $YES -eq 0 ]]; then
  read -r -p "Run (a)–(c) now? This spends the money above. [y/N] " answer || answer=""
  [[ "$answer" == "y" || "$answer" == "Y" || "$answer" == "yes" ]] || { echo "stopped before the runs"; exit 1; }
fi

# ---------------------------------------------------------------- 6: the runs
# Like step, but skip a run whose results file already exists (resume after a failure) unless --force.
run_step() {
  local title="$1" file="$2" cmd="$3"
  if [[ $FORCE -eq 0 && -f "$file" ]]; then
    echo; echo "== $title"; echo "(skipped: $file exists; --force reruns it)"; return
  fi
  step "$title" "$cmd"
}
[[ $DRY_RUN -eq 1 ]] || mkdir -p "$OUT"
COMMON="--chats $(q "$CHATS") --labels $(q "$GOLD")"
run_step "6a. baselines, our judge (DeepSeek + Opus), MAF + elizaOS on DeepSeek — 3 runs" "$OUT/a.json" \
  "$SF_KEY $AN_KEY $(q "$RB") run $COMMON --judge siliconflow --judge anthropic --oss maf --oss elizaos --runs 3 --save $(q "$OUT/a.json")"
run_step "6b. Aurelio (its own venv) — 3 runs" "$OUT/b.json" \
  "$SF_KEY $(q "$AURELIO_RB") run $COMMON --no-baselines --oss aurelio --runs 3 --save $(q "$OUT/b.json")"
run_step "6c. MAF + elizaOS on Claude Opus 5.5 — 1 run" "$OUT/c.json" \
  "$AN_KEY $(q "$RB") run $COMMON --no-baselines --oss maf:anthropic --oss elizaos:anthropic --runs 1 --save $(q "$OUT/c.json")"

# ---------------------------------------------------------------- 7: one table
step "7. merge" \
  "$(q "$RB") merge $(q "$OUT/a.json") $(q "$OUT/b.json") $(q "$OUT/c.json") --labels $(q "$GOLD") --out $(q "$OUT/merged.md")"
step "7. the big table" \
  "$(q "$PY") -m participation_router.summary $(q "$OUT/a.json") $(q "$OUT/b.json") $(q "$OUT/c.json") --labels $(q "$GOLD") --out $(q "$OUT/summary.md")"

echo
if [[ $DRY_RUN -eq 1 ]]; then
  echo "dry run: nothing was run"
else
  echo "done → $OUT/merged.md, $OUT/summary.md (write-up: benchmark/results/TEMPLATE-scored.md)"
fi
