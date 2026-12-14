#!/bin/bash
# L1 完成 → L2（8 seed）→ E41（8 seed）→ E40（閒置後 3 回合）。任一步失敗即停（set -e），不重跑。
cd ~/oran-zt-kpm-verification
R=$PWD; O=$R/data/results/phase2/e39_external
export ZT_DATASET=d50ph ZT_DELAY_SOURCE=percell_uemed ZT_FUSION_ORDER=severity ZT_HF_ANCHOR=$R/data/d50ph_r12a_prefix ZT_HF_FUSION=v21-dA0 OMP_NUM_THREADS=1
PY=~/venvs/drl/bin/python
until [ -f $O/L1/L1.json ] || ! pgrep -f "e39_L1.py" >/dev/null; do sleep 60; done
[ -f $O/L1/L1.json ] || { echo "L1 未產出，鏈停止" >> $O/chain.log; exit 1; }
echo "L1 done $(date)" >> $O/chain.log
cd scripts/e39
E39_THREADS=1 $PY -u e39_L2.py $O/L1 $O/L2 --workers 3 > $O/L2.log 2>&1 || { echo "L2 FAILED $(date)" >> $O/chain.log; exit 1; }
echo "L2 done $(date)" >> $O/chain.log
$PY -u e41_order.py $O/E41 --workers 3 > $O/E41.log 2>&1 || { echo "E41 FAILED $(date)" >> $O/chain.log; exit 1; }
echo "E41 done $(date)" >> $O/chain.log
mkdir -p $O/E40
for n in 1 2 3; do
  while awk '{exit !($1 >= 0.1)}' /proc/loadavg; do sleep 20; done
  taskset -c 2 $PY -u e40_overhead.py run $n $O/L1 $O/E40 >> $O/E40.log 2>&1 || { echo "E40 run$n FAILED $(date)" >> $O/chain.log; exit 1; }
done
$PY -u e40_overhead.py report $O/E40 >> $O/E40.log 2>&1 || { echo "E40 report FAILED $(date)" >> $O/chain.log; exit 1; }
echo "ALL DONE $(date)" >> $O/chain.log
