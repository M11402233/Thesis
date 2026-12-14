#!/bin/bash
# E31（docs/thesis/E31_defender_pairing_spec.md v1）。新機器執行；E30 佇列維持暫停。檢查任一失敗即停，不啟動訓練。
Z=$HOME/zt_dev; D=$Z/defpair2; PY=$HOME/venvs/drl/bin/python; ST=$D/status.txt
export ZT_DATASET=d50ph ZT_DELAY_SOURCE=percell_uemed ZT_FUSION_ORDER=severity ZT_HF_ANCHOR=$HOME/oran-zt-kpm-verification/data/d50ph_r12a_prefix OMP_NUM_THREADS=1 ZT_HF_FUSION=v21-dA0
log() { echo "$* $(date '+%F %T')" >> $ST; }
[ -e $Z/psro_v15/PAUSE ] || { log "✗ PAUSE 不存在"; exit 5; }
pgrep -f "psro.py --level" >/dev/null && { log "✗ 正式組執行中"; exit 6; }
(cd $D && md5sum --quiet -c MANIFEST.md5) || { log "✗ MANIFEST"; exit 7; }
cd $D/xapps/verification/adversarial || exit 9
t=$(date +%s); log "check start"
taskset -c 1 $PY -u defender_pair.py check $D/out > $D/check.log 2>&1; r=$?
log "check rc=$r secs=$(( $(date +%s) - t ))"
[ $r = 0 ] && grep -q "^ALL CHECKS PASSED" $D/check.log || { log "STOP（檢查失敗；未啟動訓練）"; exit 1; }
CPUS=(1 3 5 7 9 11 13 15 16 17 18 19 20 21 22 23)
t=$(date +%s); log "run start"
taskset -c 0 $PY -u defender_pair.py run $D/out --ref $D/ref_round0.json --workers 16 > $D/run.log 2>&1 & p=$!
for i in $(seq 180); do kill -0 $p 2>/dev/null || break; [ $(pgrep -P $p | wc -l) -ge 16 ] && break; sleep 1; done
i=0; for w in $(pgrep -P $p | sort -n | head -16); do taskset -a -pc ${CPUS[$i]} $w >/dev/null; i=$((i+1)); done
log "pinned $i"
wait $p; r=$?
log "run rc=$r secs=$(( $(date +%s) - t ))"
[ $r = 0 ] || exit 1
$PY -u defender_pair.py report $D/out > $D/report.log 2>&1; log "report rc=$?"
