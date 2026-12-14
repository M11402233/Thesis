#!/bin/bash
# D-50PH 最終確認 seed 4216–4223（E30 v2 §V2-5）：收集 → 打包（K4 已知偏離）→ 逐 seed 驗收 → r12a 前綴檢查。
# 規格 docs/thesis/E30_v2_spec.md §V2-5（管線同 D50PH_heldout_collection_spec.md）。任一閘門或驗收失敗即停，不調參數；不刪任何工作目錄（_work_*）。
# 用法：PREFLIGHT=1 bash final_chain.sh        只跑啟動前閘門，不寫任何檔案
#       K4_RULE=approved setsid nohup bash final_chain.sh &   （K4_RULE 須經使用者同意後設定）
set -u
REPO=$HOME/oran-zt-kpm-verification; NS=$HOME/ns-3-mmwave-oran-r11; NSA=$HOME/ns-3-mmwave-oran-r12a
P=$REPO/data/ues50_ph_r11_final_seeds; A12=$REPO/data/d50ph_r12a_prefix_final
OUT=$REPO/data/results/phase2/D50PH_final_phase0
SEEDS="4216 4217 4218 4219 4220 4221 4222 4223"; MIN_FREE_GB=100
C1="python3 $REPO/scripts/r9/check_d30p1_phase0.py"; C0="python3 $REPO/scripts/r9/check_d30p_phase0.py"
KEEP_PLAIN=(DlE2RlcStats.txt UlE2RlcStats.txt DlE2RlcStats_exact.txt DlE2RlcStats_percell.txt DlE2RlcStats_r11eff.txt DlE2RlcStatsLte_r11eff.txt DlE2RlcStatsLte_exact.txt DlE2RlcStatsLte_percell.txt R9_enb_uemap.txt R9_ue_rrc.txt R9_pdcp_split.txt DlE2RlcStats_r9rx.txt DlE2RlcStats_r9lastset.txt DlE2RlcStatsLte_r9rx.txt DlE2RlcStatsLte_r9lastset.txt ues.txt enbs.txt CellIdStats.txt UeFailures.txt MmWaveSwitchStats.txt CellIdStatsHandover.txt UeHandoverStartStats.txt UeHandoverEndStats.txt EnbHandoverStartStats.txt EnbHandoverEndStats.txt)
pre() { echo "✗ preflight: $*"; exit 3; }
# ---------------- 啟動前閘門（唯讀）
unset ZT_R10_TRACE
while read -r h f; do [ "$(md5sum $f | cut -d' ' -f1)" = "$h" ] || pre "md5 $f"; done <<EOF
bed17a3a19ccb01ceed45618126f54df $NS/build/scratch/ns3.38.rc1-scenario-three-optimized
df97e0b626cd31b4135c9b4d6af70122 $NS/build/lib/libns3.38.rc1-lte-optimized.so
37b7dde72a807ab162c423bc74024d6e $NS/build/lib/libns3.38.rc1-network-optimized.so
dc7458cac41d1d64c63c3ae14197a9a9 $NS/build/lib/libns3.38.rc1-mmwave-optimized.so
ce6945ec62481f2a18b44e113fe55578 $NSA/build/scratch/ns3.38.rc1-scenario-three-optimized
219275077c3c3bc2450b1abb519e3656 $NSA/build/lib/libns3.38.rc1-lte-optimized.so
a4bb625b3bddf38e3bf0147652885036 $NSA/build/lib/libns3.38.rc1-mmwave-optimized.so
f83d27c1d9c209bb658c9500ea20d610 $REPO/scripts/collect_d50ph_r11.sh
1004c17616e42fa62fb7c1bd3cdfe1d5 $REPO/scripts/r9/check_r9_outputs.py
cf83bda86c08411c6559a651b4f5ed61 $REPO/scripts/r9/check_d30p1_phase0.py
6783d1d03e07eaa9dfab9882ffd1ecf9 $REPO/scripts/r9/check_d30p_phase0.py
EOF
for d in $P $A12 $OUT; do [ -e $d ] && pre "$d 已存在"; done
pgrep -f "[s]cenario-three|[c]ollect_d50ph" >/dev/null && pre "已有模擬或收集器在跑"
free=$(df -BG --output=avail $REPO/data | tail -1 | tr -dc 0-9); [ "$free" -ge $MIN_FREE_GB ] || pre "可用磁碟 ${free} GB < ${MIN_FREE_GB} GB"
echo "preflight OK（可用磁碟 ${free} GB）"
[ "${PREFLIGHT:-0}" = 1 ] && exit 0
[ "${K4_RULE:-}" = approved ] || pre "K4_RULE 未設為 approved（K4 已知偏離是否適用於新 seed 須使用者先決定）"
# ---------------- 收集
mkdir -p $P $OUT
log() { echo "$(date '+%F %T') $*" | tee -a $OUT/summary.txt; }
stop() { log "STOP: $*"; touch $OUT/STOPPED; exit 1; }
cd $REPO
log "preflight OK; launching 8 seeds -> $P"
setsid nohup bash scripts/r9/final_r12a.sh > $OUT/r12a.log 2>&1 < /dev/null &
for s in $SEEDS; do
  VARIANT=D50PH HO_MODE=FixedTtt SIMTIME=301 RATE=1000 ZT_R10_RETX_TAG=1 NS3_DIR=$NS OUT_DIR=$P SEEDS="$s" setsid nohup taskset -c ${COLLECT_CPUS:-2-9} bash scripts/collect_d50ph_r11.sh >> $P/collect_$s.log 2>&1 < /dev/null &
done
sleep 120
while pgrep -f "[b]ash scripts/collect_d50ph_r11.sh" >/dev/null; do sleep 300; done
log "collection finished"
# ---------------- 打包（僅限全部失敗項皆為 K4）與逐 seed 驗收
fail=0
for s in $SEEDS; do
  t=D50PH_ues50_t300_seed$s; A=$P/${t}_aux; wd=$P/_work_$t; m=$P/$t.txt; k4=no
  if [ ! -s $m ]; then
    [ -s $wd/DlE2RlcStats.txt ] || { log "seed $s: 無輸出"; fail=1; continue; }
    python3 -c "import json,sys;f=json.load(open('$A/check_r9_outputs.json'))['failed'];sys.exit(0 if f and all(x.startswith('K4 ') for x in f) else 1)" \
      || { log "seed $s: K4 以外之檢查失敗，不打包"; fail=1; continue; }
    cp -n $wd/DlE2RlcStats.txt $m
    for f in "${KEEP_PLAIN[@]}"; do [ -e $wd/$f ] && cp -n $wd/$f $A/$f; done
    for f in $wd/*.txt; do b=$(basename $f); [ -e $A/$b ] || [ -e $A/$b.gz ] || gzip -c $f > $A/$b.gz; done
    { echo "ZT_R7_S2=1 ZT_R10_RETX_TAG=1 ns3_dir=$NS host=$(hostname) packaged=$(date '+%F %T') by final_chain.sh (K4 known deviation)";
      md5sum $NS/build/scratch/ns3.38.rc1-scenario-three-optimized $NS/build/lib/libns3.38.rc1-{network,lte,mmwave}-*.so $NS/src/lte/model/{lte-rlc-am.cc,lte-rlc-am.h,lte-enb-rrc.cc,lte-enb-rrc.h,lte-enb-net-device.cc,mc-enb-pdcp.cc,mc-enb-pdcp.h} $NS/src/lte/helper/mmwave-bearer-stats-calculator.{cc,h} $NS/src/mmwave/model/mmwave-enb-net-device.cc $NS/scratch/scenario-three.cc; } > $A/meta.txt
    cp -n $wd/run.log $A/run.log
    printf 'K4 未通過（已知偏離，docs/thesis/D50PH_K4_deviation.md）；判準未放寬。failed: %s\n' "$(python3 -c "import json;print(json.load(open('$A/check_r9_outputs.json'))['failed'])")" > $A/K4_DEVIATION.txt
    for f in "${KEEP_PLAIN[@]}"; do [ -e $wd/$f ] && { cmp -s $wd/$f $A/$f || stop "seed $s: copy mismatch $f"; }; done
    cmp -s $wd/DlE2RlcStats.txt $m || stop "seed $s: main copy mismatch"
    for f in $wd/*.txt; do b=$(basename $f); [ ! -e $A/$b.gz ] || cmp -s <(zcat $A/$b.gz) $f || stop "seed $s: gzip mismatch $b"; done
    k4=yes
  fi
  nt=$(python3 - $m <<'EOF'
import sys, collections
win = collections.defaultdict(set)
for l in open(sys.argv[1]):
    if l.startswith("%"): continue
    p = l.split("\t")
    try: win[int(float(p[0]))].add(int(p[3]))
    except (ValueError, IndexError): pass
allim = set().union(*win.values())
bad = [w for w in win if len(win[w]) != 50]; miss = [w for w in range(300) if w not in win]
print("PASS" if not bad and not miss and allim == set(range(1, 51)) else "FAIL")
EOF
)
  $C1 q0 $A $NS 1 > $OUT/Q0_$s.json; r0=$?
  $C1 q4 $A > $OUT/Q4_$s.json; r4=$?
  $C0 p3 $A > $OUT/P3_$s.json; r3=$?
  $C0 p5 $A > $OUT/P5_$s.json
  log "seed $s: K4 偏離=$k4, N_total $nt, Q-0 exit $r0, Q-4 exit $r4, P-3 exit $r3"
  [ "$nt" = PASS ] && [ $r0 -eq 0 ] && [ $r4 -eq 0 ] && [ $r3 -eq 0 ] || fail=1
done
[ $fail -eq 0 ] || stop "逐 seed 驗收失敗（見 $OUT）"
log "逐 seed 驗收 8/8（K4 偏離者已標）"
# ---------------- r12a 前綴
while ! grep -q "^DONE" $A12/status.txt 2>/dev/null; do sleep 300; done
[ "$(grep -c ' rc=0 ' $A12/status.txt)" = 9 ] || stop "r12a 短跑未全部 rc=0"
python3 scripts/r9/check_r12a_prefix_final.py $A12 $P $A12/check.json > $OUT/r12a_check.log 2>&1 || true
python3 -c "import json,sys;sys.exit(0 if json.load(open('$A12/check.json'))['all_pass'] else 1)" || stop "r12a 前綴檢查未通過"
log "r12a P-1／P-2／P-3 通過"; log "ALL DONE"; touch $OUT/DONE
