#!/bin/bash
# 4216–4223 之（E30 v2 §V2-5） r12a 錨點前綴短跑（simTime=4）：8 seed 開紀錄 ＋ seed 4216 關紀錄。命令列同 run_r12a_prefix.sh。
# 只寫入 data/d50ph_r12a_prefix_final/（已存在即停）。每個行程各綁一顆隔離核心（隔離核心無負載平衡）。
set -u
BIN=$HOME/ns-3-mmwave-oran-r12a/build/scratch/ns3.38.rc1-scenario-three-optimized
OUT=$HOME/oran-zt-kpm-verification/data/d50ph_r12a_prefix_final
[ -x "$BIN" ] || { echo "no $BIN"; exit 1; }
[ -e "$OUT" ] && { echo "$OUT exists, abort"; exit 1; }
mkdir -p "$OUT"; md5sum "$BIN" $HOME/ns-3-mmwave-oran-r12a/build/lib/libns3.38.rc1-{lte,mmwave}-optimized.so > "$OUT/meta.txt"
unset ZT_R10_TRACE; export ZT_R7_S2=1 ZT_R10_RETX_TAG=1
run() {  # seed gate cpu
  local wd="$OUT/seed$1_$2"; mkdir -p "$wd"
  ( cd "$wd" && if [ "$2" = on ]; then export ZT_R12_ANCHOR_LOG=1; else unset ZT_R12_ANCHOR_LOG; fi
    exec timeout 36000 taskset -c $3 nice -n 10 "$BIN" --RngRun=$1 --simTime=4 --totalUes=50 --e2nrEnabled=true --handoverMode=FixedTtt \
      --configuration=1 --minSpeed=3 --maxSpeed=10 --indicationPeriodicity=1.0 --heuristicType=-1 ) > "$wd/run.log" 2>&1
  echo "seed$1_$2 rc=$? $(date '+%F %T')" >> "$OUT/status.txt"
}
echo "start $(date '+%F %T')" >> "$OUT/status.txt"
CPUS=(10 11 12 13 14 15 10 11); i=0
for s in 4216 4217 4218 4219 4220 4221 4222 4223; do run $s on ${CPUS[$i]} & i=$((i+1)); done
run 4216 off 15 &
wait; echo "DONE $(date '+%F %T')" >> "$OUT/status.txt"
