#!/bin/bash
# 第一組正式 PSRO（docs/thesis/E30_run1_setting.md）：v21-dA0 × TL × 舊觀測 × O-full × train-seed 0。
# usage: run_psro_v21_run1.sh CAP_SECONDS      首次 = 86400。續跑（須使用者決定之後續批次）以同一指令另給上限；
#   已完成之最佳回應（models/r*/…zip）與 state.json 沿用，進行中之訓練工作自頭重跑。
# 16 個工作行程各固定一個實體核心：P-core 1,3,…,15 與 E-core 16–23；父行程 CPU 0。
D=$HOME/zt_dev/psro_run1; O=$D/run; ST=$O/status.txt; PY=$HOME/venvs/drl/bin/python
CAP=${1:?須給上限秒數}; CPUS=(1 3 5 7 9 11 13 15 16 17 18 19 20 21 22 23)
export ZT_DATASET=d50ph ZT_DELAY_SOURCE=percell_uemed ZT_FUSION_ORDER=severity ZT_HF_ANCHOR=$HOME/oran-zt-kpm-verification/data/d50ph_r12a_prefix OMP_NUM_THREADS=1 ZT_HF_FUSION=v21-dA0
cd $D || exit 9
md5sum --quiet -c MANIFEST.md5 || { echo "✗ 程式或對照檔與 MANIFEST 不符；停止" >&2; exit 7; }
pgrep -f "psro.py --level O-full --train-seed 0 --workers 16" > /dev/null && { echo "✗ 已有同組行程；停止" >&2; exit 6; }
mkdir -p $O; n=$(( $(ls $O/batch*.log 2>/dev/null | wc -l) + 1 )); LOG=$O/batch$n.log; t=$(date +%s)
echo "batch$n start cap=$CAP $(date '+%F %T')" >> $ST
cd xapps/verification/adversarial
taskset -c 0 timeout -s TERM -k 60 $CAP $PY -u psro.py --level O-full --train-seed 0 --workers 16 --payoff-split train \
    --max-rounds 12 --det-mode TL --obs base --round0-ref $D/ref_round0.json > $LOG 2>&1 & p=$!
for i in $(seq 120); do
  py=$(pgrep -P $p | head -1); [ -n "$py" ] && [ $(pgrep -P $py | wc -l) -ge 16 ] && break; sleep 1
done
i=0; for w in $(pgrep -P $py | sort -n); do taskset -a -pc ${CPUS[$i]} $w >/dev/null; i=$((i+1)); done
echo "batch$n pinned workers=$i" >> $ST
wait $p; r=$?
case $r in
  0)   grep -q "^停止：" $LOG && s=COMPLETE || s=ENDED-without-stop ;;
  124) s=INCOMPLETE-time-cap ;;
  *)   s=FAILED ;;
esac
echo "batch$n $s rc=$r secs=$(( $(date +%s) - t )) $(date '+%F %T')" >> $ST
