#!/bin/bash
# E33 第二階段（docs/thesis/E33_stage2_psro_spec.md §12）。新機器；CPU 2–15；用法：e33_stage2.sh check|timing|run|final|report
# check／timing／run／final 須於第一階段結束後執行；run／final 須先經使用者同意且 config.json 已填定。E30 佇列維持暫停。
Z=$HOME/zt_dev; D=$Z/e33s2; PY=$HOME/venvs/drl/bin/python; ST=$D/status.txt; M=${1:?}
export ZT_DATASET=d50ph ZT_DELAY_SOURCE=percell_uemed ZT_FUSION_ORDER=severity ZT_HF_ANCHOR=$HOME/oran-zt-kpm-verification/data/d50ph_r12a_prefix OMP_NUM_THREADS=1 ZT_HF_FUSION=v21-dA0
log() { echo "$* $(date '+%F %T')" >> $ST; }
case $M in check|timing|run|final|report) ;; *) echo "用法：check|timing|run|final|report"; exit 2 ;; esac
[ -e $Z/psro_v15/PAUSE ] || { log "✗ PAUSE 不存在"; exit 5; }
(cd $D && md5sum --quiet -c MANIFEST.md5) || { log "✗ MANIFEST"; exit 7; }
pgrep -f "[e]33_stage[12].py" >/dev/null && { log "✗ 已有 E33 在跑"; exit 6; }
case $M in run|final) grep -q "^ALL CHECKS PASSED" $D/check.log || { log "✗ 檢查未通過"; exit 8; } ;; esac
cd $D/xapps/verification/adversarial || exit 9
case $M in check) OUT=$D/out_check ;; timing) OUT=$D/out_timing ;; *) OUT=$D/out_run ;; esac
X=(--e31 $Z/defpair2/out --e32 $Z/e32/out --workers 12)
[ $M = run ] && X+=(--config $D/config.json)
t=$(date +%s); log "$M start"
taskset -c 2-15 $PY -u e33_stage2.py $M $OUT "${X[@]}" >> $D/$M.log 2>&1; r=$?
log "$M rc=$r secs=$(( $(date +%s) - t ))"
exit $r
