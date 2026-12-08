#!/bin/bash
# E33 §6 新 seed 轉移確認（docs/thesis/E33_stage2_newseed_spec.md v1）。放在新機器 ~/zt_dev/e33s2/。用法：e33s2_newseed.sh check|eval|report
# eval 須 check 通過且先向使用者回報。E30 佇列維持暫停。
Z=$HOME/zt_dev; D=$Z/e33s2; PY=$HOME/venvs/drl/bin/python; ST=$D/status.txt; M=${1:?}
REPO=$HOME/oran-zt-kpm-verification
export ZT_DATASET=d50ph ZT_DELAY_SOURCE=percell_uemed ZT_FUSION_ORDER=severity ZT_HF_ANCHOR=$REPO/data/d50ph_r12a_prefix OMP_NUM_THREADS=1 ZT_HF_FUSION=v21-dA0
log() { echo "$* $(date '+%F %T')" >> $ST; }
case $M in check|eval|report) ;; *) echo "用法：check|eval|report"; exit 2 ;; esac
[ -e $Z/psro_v15/PAUSE ] || { log "✗ PAUSE 不存在"; exit 5; }
(cd $D && md5sum --quiet -c MANIFEST.md5) || { log "✗ MANIFEST"; exit 7; }
pgrep -f "[e]33_stage[12].py|[e]33s2_newseed.py" >/dev/null && { log "✗ 已有 E33 在跑"; exit 6; }
cd $D/xapps/verification/adversarial || exit 9
X=(--run $D/out_run --e31 $Z/defpair2/out --e32 $Z/e32/out --workers 12)
case $M in
  check) OUT=$D/out_newseed_check ;;
  *) OUT=$D/out_newseed; grep -q "^ALL CHECKS PASSED" $D/newseed_check.log || { log "✗ 新 seed 檢查未通過"; exit 8; }; X+=(--check $D/out_newseed_check) ;;
esac
t=$(date +%s); log "newseed $M start"
r=0
if [ $M = check ]; then
  # H-3：新 seed 檔案之 sha256 與舊機器備份清單相符（只算雜湊，不解讀內容）
  [ -f $D/heldout_MANIFEST.sha256 ] || { log "✗ 缺 heldout_MANIFEST.sha256"; exit 10; }
  (cd $REPO/data && sha256sum --quiet -c $D/heldout_MANIFEST.sha256) > $D/newseed_h3.log 2>&1 || { log "✗ H-3"; exit 11; }
  echo "H-3 passed: $(wc -l < $D/heldout_MANIFEST.sha256) files" >> $D/newseed_h3.log
fi
taskset -c 2-15 $PY -u e33s2_newseed.py $M $OUT "${X[@]}" >> $D/newseed_$M.log 2>&1; r=$?
log "newseed $M rc=$r secs=$(( $(date +%s) - t ))"
exit $r
