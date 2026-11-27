#!/bin/bash
# package_d50ph_k4dev.sh — D-50PH 於 K4 已知偏離下之打包與驗收（使用者 2026-11-27 決定：保留資料、K4 維持未通過、不放寬）。
#   重現 collect_d50ph_r11.sh 之 K 檢查通過後步驟（主檔、KEEP_PLAIN、gzip、meta、N_total 檢查），但：
#   (1) 只在 check_r9_outputs.json 之 failed 全為 K4 時執行；(2) 不刪 _work_*；(3) 主檔已存在即停；
#   (4) 每個 aux 寫 K4_DEVIATION.txt；(5) 驗收輸出至 D50PH_phase0/k4dev/，不碰鏈之 summary.txt／STOPPED。
#   不重跑收集腳本（它會 rm -rf 工作目錄）。
set -u
REPO=$HOME/oran-zt-kpm-verification; NS=$HOME/ns-3-mmwave-oran-r11
P=$REPO/data/ues50_ph_r11_seeds; PIL=$REPO/data/pilot_d50/ho
OUT=$REPO/data/results/phase2/D50PH_phase0/k4dev; mkdir -p $OUT
C1="python3 $REPO/scripts/r9/check_d30p1_phase0.py"; C0="python3 $REPO/scripts/r9/check_d30p_phase0.py"
log() { echo "$(date -u '+%F %T UTC') $*" | tee -a $OUT/summary.txt; }
KEEP_PLAIN=(DlE2RlcStats.txt UlE2RlcStats.txt DlE2RlcStats_exact.txt DlE2RlcStats_percell.txt DlE2RlcStats_r11eff.txt DlE2RlcStatsLte_r11eff.txt DlE2RlcStatsLte_exact.txt DlE2RlcStatsLte_percell.txt R9_enb_uemap.txt R9_ue_rrc.txt R9_pdcp_split.txt DlE2RlcStats_r9rx.txt DlE2RlcStats_r9lastset.txt DlE2RlcStatsLte_r9rx.txt DlE2RlcStatsLte_r9lastset.txt ues.txt enbs.txt CellIdStats.txt UeFailures.txt MmWaveSwitchStats.txt CellIdStatsHandover.txt UeHandoverStartStats.txt UeHandoverEndStats.txt EnbHandoverStartStats.txt EnbHandoverEndStats.txt)
BIN="$NS/build/scratch/ns3.38.rc1-scenario-three-optimized"
cd $REPO; fail=0
for s in ${SEEDS:-4200 4201 4202 4203 4204 4205 4206 4207}; do
  t=D50PH_ues50_t300_seed$s; A=$P/${t}_aux; wd=$P/_work_$t; m=$P/$t.txt
  [ -s $m ] && { log "seed $s: main exists, skip packaging"; } || {
    [ -s $wd/DlE2RlcStats.txt ] || { log "STOP seed $s: no work output"; exit 1; }
    python3 -c "import json,sys;f=json.load(open('$A/check_r9_outputs.json'))['failed'];sys.exit(0 if f and all(x.startswith('K4 ') for x in f) else 1)" \
      || { log "STOP seed $s: K failures other than K4"; exit 1; }
    cp $wd/DlE2RlcStats.txt $m
    for f in "${KEEP_PLAIN[@]}"; do [ -e $wd/$f ] && cp $wd/$f $A/$f; done
    for f in $wd/*.txt; do b=$(basename $f); [ -e $A/$b ] || [ -e $A/$b.gz ] || gzip -c $f > $A/$b.gz; done
    { echo "ZT_R7_S2=1 ZT_R10_RETX_TAG=1 ns3_dir=$NS host=$(hostname) packaged=$(date '+%F %T') by package_d50ph_k4dev.sh (K4 known deviation)";
      md5sum $BIN $NS/build/lib/libns3.38.rc1-{network,lte,mmwave}-*.so $NS/src/lte/model/{lte-rlc-am.cc,lte-rlc-am.h,lte-enb-rrc.cc,lte-enb-rrc.h,lte-enb-net-device.cc,mc-enb-pdcp.cc,mc-enb-pdcp.h} $NS/src/lte/helper/mmwave-bearer-stats-calculator.{cc,h} $NS/src/mmwave/model/mmwave-enb-net-device.cc $NS/scratch/scenario-three.cc; } > $A/meta.txt
    cp $wd/run.log $A/run.log 2>/dev/null
    printf 'K4 未通過（已知偏離，docs/thesis/D50PH_K4_deviation.md）；判準未放寬。failed: %s\n' "$(python3 -c "import json;print(json.load(open('$A/check_r9_outputs.json'))['failed'])")" > $A/K4_DEVIATION.txt
    for f in "${KEEP_PLAIN[@]}"; do [ -e $wd/$f ] && { cmp -s $wd/$f $A/$f || { log "STOP seed $s: copy mismatch $f"; exit 1; }; }; done
    log "seed $s: packaged (work dir kept)"
  }
  nt=$(python3 - $m 50 300 <<'EOF'
import sys, collections
win = collections.defaultdict(set)
for l in open(sys.argv[1]):
    if l.startswith("%"): continue
    p = l.split("\t")
    try: win[int(float(p[0]))].add(int(p[3]))
    except (ValueError, IndexError): pass
n = int(sys.argv[2]); allim = set().union(*win.values())
bad = [w for w in win if len(win[w]) != n]; miss = [w for w in range(int(sys.argv[3])) if w not in win]
print("PASS" if not bad and not miss and allim == set(range(1, n + 1)) else f"FAIL bad={bad[:5]} miss={miss[:5]} imsi={len(allim)}")
EOF
)
  $C1 q0 $A $NS 1 > $OUT/Q0_$s.json; r0=$?
  $C1 q4 $A > $OUT/Q4_$s.json; r4=$?
  $C0 p3 $A > $OUT/P3_$s.json; r3=$?
  $C0 p5 $A > $OUT/P5_$s.json
  r6=n/a; [ -d $PIL/${t}_aux ] && { python3 scripts/r9/p6_prefix.py $PIL/${t}_aux $A 31 > $OUT/P6_prefix_$s.json; r6=$?; }
  log "seed $s: N_total $nt, Q-0 exit $r0, Q-4 exit $r4, P-3 exit $r3, P-6 exit $r6"
  [ "$nt" = PASS ] && [ $r0 -eq 0 ] && [ $r4 -eq 0 ] && [ $r3 -eq 0 ] && { [ "$r6" = n/a ] || [ "$r6" = 0 ]; } || fail=1
done
[ $fail -eq 0 ] && { log "acceptance (K4 excepted) 8/8"; touch $OUT/DONE; } || { log "acceptance FAILED (see JSON)"; touch $OUT/FAILED; }
