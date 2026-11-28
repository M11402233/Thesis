#!/bin/bash
# E30 §2c 修訂後：三個融合版本之完整接入檢查 → 反向測試 → 第 0 輪對照與 G4 → 短試訓（只驗流程與量速度，結果不得引用）。
# 任一步失敗即停。CPU：P-core 之第二執行緒 3,5,…,15（隔離核心，逐行程固定）。
D=$HOME/zt_dev/hf2; O=$D/out; ST=$O/status.txt; PY=$HOME/venvs/drl/bin/python
export ZT_DATASET=d50ph ZT_DELAY_SOURCE=percell_uemed ZT_FUSION_ORDER=severity ZT_HF_ANCHOR=$HOME/oran-zt-kpm-verification/data/d50ph_r12a_prefix OMP_NUM_THREADS=1
cd $D/xapps/verification/adversarial || exit 9
[ -e $ST ] && { echo "拒絕覆寫 $ST"; exit 8; }
pin() {  # $1 = 父行程 pid, $2 = worker 數；父行程結束即返回
  local i p c
  for i in $(seq 120); do kill -0 $1 2>/dev/null || return; [ $(pgrep -P $1 | wc -l) -ge $2 ] && break; sleep 1; done
  c=3; for p in $(pgrep -P $1 | sort -n); do taskset -a -pc $c $p >/dev/null; c=$((c+2)); done
}
step() {  # $1 = 名稱, $2 = worker 數, 其餘 = 指令
  local n w t p r
  n=$1; w=$2; shift 2; t=$(date +%s)
  taskset -c 3 "$@" > $O/$n.log 2>&1 & p=$!; pin $p $w; wait $p; r=$?
  echo "$n rc=$r secs=$(( $(date +%s) - t )) $(date '+%F %T')" >> $ST
  [ $r = 0 ] || { echo "STOP at $n" >> $ST; echo DONE >> $ST; exit 1; }
}
for v in v2 v21-dA0 v21-dA1; do ZT_HF_FUSION=$v step check_$v 7 $PY check_game_hf.py $O/check_$v.json --workers 7; done
ZT_HF_FUSION=v2 step mutate_v2 1 $PY mutate_check_game_hf.py
for v in v2 v21-dA0 v21-dA1; do
  ZT_HF_FUSION=$v step ref_round0_$v 7 $PY ref_round0_d50ph.py $O/ref_round0_$v.json --workers 7
  ZT_HF_FUSION=$v step g4_$v 7 $PY psro.py --level O-full --train-seed 0 --workers 7 --payoff-split train --max-rounds 12 --round0-ref $O/ref_round0_$v.json --g4-only
done
for m in "T base" "TL base" "T plus" "TL plus"; do set -- $m
  ZT_HF_FUSION=v2 step trial_${1}_$2 2 $PY psro.py --level O-full --train-seed 0 --workers 2 --payoff-split train --max-rounds 12 --det-mode $1 --obs $2 \
      --smoke --br-max 20000 --br-every 10000 --round0-ref $O/ref_round0_v2.json
done
echo DONE >> $ST
