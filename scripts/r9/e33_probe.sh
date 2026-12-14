#!/bin/bash
# E33 §7 資源量測（docs/thesis/E33_adaptation_spec.md v0）。新機器執行：等 r12a 短跑結束後才開始；只用 CPU 2–15；
# 收集器（0,1,16–27）不受影響；E30 佇列維持暫停。
Z=$HOME/zt_dev; D=$Z/e33_probe; PY=$HOME/venvs/drl/bin/python; ST=$D/status.txt; A12=$HOME/oran-zt-kpm-verification/data/d50ph_r12a_prefix_heldout
export ZT_DATASET=d50ph ZT_DELAY_SOURCE=percell_uemed ZT_FUSION_ORDER=severity ZT_HF_ANCHOR=$HOME/oran-zt-kpm-verification/data/d50ph_r12a_prefix OMP_NUM_THREADS=1 ZT_HF_FUSION=v21-dA0
log() { echo "$* $(date '+%F %T')" >> $ST; }
[ -e $Z/psro_v15/PAUSE ] || { log "✗ PAUSE 不存在"; exit 5; }
(cd $D && md5sum --quiet -c MANIFEST.md5) || { log "✗ MANIFEST"; exit 7; }
log "waiting r12a"
while ! grep -q "^DONE" $A12/status.txt 2>/dev/null || pgrep -f "[r]12a/build/scratch" >/dev/null; do sleep 120; done
log "r12a finished; probe start"
cd $D/xapps/verification/adversarial || exit 9
taskset -c 15 $PY -u e33_probe.py $D/out --e31 $Z/defpair2/out > $D/probe.log 2>&1; log "probe rc=$?"
