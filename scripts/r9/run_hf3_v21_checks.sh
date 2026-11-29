#!/bin/bash
# 主版本候選 v21-dA0 之收尾驗證（加速版 hf3）：加速前後逐位等價 → 完整接入檢查（總數須同 hf2）→ 反向測試
# → 第 0 輪對照（須同 hf2）與 G4 → 量速度（機器上僅此行程）→ 四組短試訓（只驗流程與估時，結果不得引用）。
# 任一步失敗即停。CPU：P-core 之第二執行緒 3,5,…,15（隔離核心，逐行程固定）。
H2=$HOME/zt_dev/hf2; D=$HOME/zt_dev/hf3; O=$D/out_v21dA0; ST=$O/status.txt; PY=$HOME/venvs/drl/bin/python
export ZT_DATASET=d50ph ZT_DELAY_SOURCE=percell_uemed ZT_FUSION_ORDER=severity ZT_HF_ANCHOR=$HOME/oran-zt-kpm-verification/data/d50ph_r12a_prefix OMP_NUM_THREADS=1 ZT_HF_FUSION=v21-dA0
[ -e $O ] && { echo "拒絕覆寫 $O"; exit 8; }
mkdir -p $O || exit 9
pin() {  # $1 = 父行程 pid, $2 = worker 數；父行程結束即返回
  local i p c
  for i in $(seq 120); do kill -0 $1 2>/dev/null || return; [ $(pgrep -P $1 | wc -l) -ge $2 ] && break; sleep 1; done
  c=3; for p in $(pgrep -P $1 | sort -n); do taskset -a -pc $c $p >/dev/null; c=$((c+2)); done
}
done_line() { echo "$1 rc=$2 secs=$(( $(date +%s) - $3 )) $(date '+%F %T')" >> $ST; [ $2 = 0 ] || { echo "STOP at $1" >> $ST; echo DONE >> $ST; exit 1; }; }
step() {  # $1 = 名稱, $2 = 程式根目錄, $3 = worker 數, 其餘 = 指令
  local n d w t p
  n=$1; d=$2; w=$3; shift 3; t=$(date +%s); cd $d/xapps/verification/adversarial || exit 9
  taskset -c 3 "$@" > $O/$n.log 2>&1 & p=$!; pin $p $w; wait $p; done_line $n $? $t
}
check() {  # $1 = 名稱, 其餘 = 比較指令
  local n t; n=$1; shift; t=$(date +%s); "$@" > $O/$n.log 2>&1; done_line $n $? $t
}
step equiv_hf2 $H2 7 $PY equiv_game_hf.py $O/equiv_hf2.json --workers 7
step equiv_hf3 $D  7 $PY equiv_game_hf.py $O/equiv_hf3.json --workers 7
check equiv_cmp cmp $O/equiv_hf2.json $O/equiv_hf3.json
step check $D 7 $PY check_game_hf.py $O/check.json --workers 7
check check_cmp $PY -I -c 'import json,sys; a,b=(json.load(open(p)) for p in sys.argv[1:]); print(a); sys.exit(a!=b)' $H2/out/check_v21-dA0.json $O/check.json
step mutate $D 1 $PY mutate_check_game_hf.py
step ref_round0 $D 7 $PY ref_round0_d50ph.py $O/ref_round0.json --workers 7
check ref_cmp $PY -I -c 'import json,sys; a,b=(json.load(open(p)) for p in sys.argv[1:]); sys.exit(a!=b)' $H2/out/ref_round0_v21-dA0.json $O/ref_round0.json
step g4 $D 7 $PY psro.py --level O-full --train-seed 0 --workers 7 --payoff-split train --max-rounds 12 --round0-ref $O/ref_round0.json --g4-only
step bench_hf2 $H2 0 $PY $H2/bench_hf.py
step bench_hf3 $D 0 $PY $H2/bench_hf.py
for m in "T base" "TL base" "T plus" "TL plus"; do set -- $m
  step trial_${1}_$2 $D 2 $PY psro.py --level O-full --train-seed 0 --workers 2 --payoff-split train --max-rounds 12 --det-mode $1 --obs $2 \
      --smoke --br-max 20000 --br-every 10000 --round0-ref $O/ref_round0.json
done
echo DONE >> $ST
