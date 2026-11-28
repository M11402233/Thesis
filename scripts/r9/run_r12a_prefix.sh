#!/bin/bash
# r12a 短跑（simTime=4）：8 seed 開紀錄 + seed 4200 關紀錄（無干擾對照）。命令列同 collect_d50ph_r11.sh（FixedTtt、50 UE）。
# 只寫入 data/d50ph_r12a_prefix/（新目錄）。docs/thesis/defense_spec_v2_draft.md §13.5
set -u
BIN=$HOME/ns-3-mmwave-oran-r12a/build/scratch/ns3.38.rc1-scenario-three-optimized
OUT=$HOME/oran-zt-kpm-verification/data/d50ph_r12a_prefix
[ -x "$BIN" ] || { echo "no $BIN"; exit 1; }
[ -e "$OUT" ] && { echo "$OUT exists, abort"; exit 1; }
mkdir -p "$OUT"; md5sum "$BIN" $HOME/ns-3-mmwave-oran-r12a/build/lib/libns3.38.rc1-{lte,mmwave}-optimized.so > "$OUT/meta.txt"
unset ZT_R10_TRACE; export ZT_R7_S2=1 ZT_R10_RETX_TAG=1
run() {  # seed gate
  local wd="$OUT/seed$1_$2"; mkdir -p "$wd"
  ( cd "$wd" && if [ "$2" = on ]; then export ZT_R12_ANCHOR_LOG=1; else unset ZT_R12_ANCHOR_LOG; fi
    exec timeout 10800 taskset -c 2-15 nice -n 10 "$BIN" --RngRun=$1 --simTime=4 --totalUes=50 --e2nrEnabled=true --handoverMode=FixedTtt \
      --configuration=1 --minSpeed=3 --maxSpeed=10 --indicationPeriodicity=1.0 --heuristicType=-1 ) > "$wd/run.log" 2>&1
  echo "seed$1_$2 rc=$? $(date '+%F %T')" >> "$OUT/status.txt"
}
for s in 4200 4201 4202 4203 4204 4205 4206 4207; do run $s on & done
run 4200 off &
wait; echo DONE >> "$OUT/status.txt"
