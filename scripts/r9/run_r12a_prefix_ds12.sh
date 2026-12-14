#!/bin/bash
# D-S12 之 r12a 錨點前綴短跑（simTime=4、12 UE）：8 seed 開紀錄 ＋ seed 4200 關紀錄（DS12_transfer_spec.md v1 §4.0）。
# 新機器；同時至多 2 個（CPU 13、15，不與 E33 之 12 行程及收集器重疊）。只寫入 data/ds12_r12a_prefix/（已存在即停）。
# 啟動前與每個 run 前核對 MemAvailable ≥ START_MB；執行中低於 STOP_MB 即終止本腳本之 run（不影響他人行程）。
set -u
BIN=$HOME/ns-3-mmwave-oran-r12a/build/scratch/ns3.38.rc1-scenario-three-optimized
OUT=$HOME/oran-zt-kpm-verification/data/ds12_r12a_prefix
START_MB=${START_MB:-7000}; STOP_MB=${STOP_MB:-5000}
avail() { awk '/^MemAvailable:/{printf "%d", $2/1024}' /proc/meminfo; }
[ -x "$BIN" ] || { echo "no $BIN"; exit 1; }
[ "$(md5sum < "$BIN" | cut -c1-8)" = ce6945ec ] || { echo "r12a md5 不符"; exit 1; }
[ -e "$OUT" ] && { echo "$OUT exists, abort"; exit 1; }
[ "$(avail)" -ge $START_MB ] || { echo "MemAvailable $(avail) MB < $START_MB"; exit 3; }
mkdir -p "$OUT"; md5sum "$BIN" $HOME/ns-3-mmwave-oran-r12a/build/lib/libns3.38.rc1-{lte,mmwave}-optimized.so > "$OUT/meta.txt"
unset ZT_R10_TRACE; export ZT_R7_S2=1 ZT_R10_RETX_TAG=1
run() {  # seed gate cpu
  local wd="$OUT/seed$1_$2"; mkdir -p "$wd"
  [ "$(avail)" -ge $START_MB ] || { echo "seed$1_$2 skipped MemAvailable $(avail) $(date '+%F %T')" >> "$OUT/status.txt"; return 1; }
  ( cd "$wd" && if [ "$2" = on ]; then export ZT_R12_ANCHOR_LOG=1; else unset ZT_R12_ANCHOR_LOG; fi
    exec timeout 10800 taskset -c 16-27 nice -n 10 "$BIN" --RngRun=$1 --simTime=4 --totalUes=12 --e2nrEnabled=true --handoverMode=FixedTtt \
      --configuration=1 --minSpeed=3 --maxSpeed=10 --indicationPeriodicity=1.0 --heuristicType=-1 ) > "$wd/run.log" 2>&1 &
  local p=$! m low=999999 peak=0 r
  echo 800 > /proc/$p/oom_score_adj 2>/dev/null
  while kill -0 $p 2>/dev/null; do
    m=$(avail); [ $m -lt $low ] && low=$m
    r=$(ps -o rss= --ppid $p -p $p 2>/dev/null | sort -n | tail -1); [ -n "$r" ] && [ $r -gt $peak ] && peak=$r
    if [ $m -lt $STOP_MB ]; then kill $p; echo "seed$1_$2 STOP MemAvailable $m" >> "$OUT/status.txt"; fi
    sleep 5
  done
  wait $p; echo "seed$1_$2 rc=$? peak_rss_mb=$((peak/1024)) mem_avail_min_mb=$low $(date '+%F %T')" >> "$OUT/status.txt"
}
echo "start $(date '+%F %T') MemAvailable $(avail)" >> "$OUT/status.txt"
lane() { local cpu=$1; shift; for j in "$@"; do run ${j%:*} ${j#*:} $cpu || return 1; done; }
lane 13 4200:on 4202:on 4204:on 4206:on 4200:off &
lane 15 4201:on 4203:on 4205:on 4207:on &
wait; echo "DONE $(date '+%F %T')" >> "$OUT/status.txt"
