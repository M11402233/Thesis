#!/bin/bash
# E30 候選重建（docs/thesis/E30_candidate_rebuild_spec.md；診斷）。新機器執行；佇列暫停期間使用正式組之 CPU 配置。
Z=$HOME/zt_dev; D=$Z/rebuild; PY=$HOME/venvs/drl/bin/python; ST=$D/status.txt
export ZT_DATASET=d50ph ZT_DELAY_SOURCE=percell_uemed ZT_FUSION_ORDER=severity ZT_HF_ANCHOR=$HOME/oran-zt-kpm-verification/data/d50ph_r12a_prefix OMP_NUM_THREADS=1 ZT_HF_FUSION=v21-dA0
[ -e $Z/psro_v15/PAUSE ] || { echo "PAUSE 不存在；停止" >&2; exit 5; }
pgrep -f "psro.py --level" >/dev/null && { echo "正式組執行中；停止" >&2; exit 6; }
(cd $D && md5sum --quiet -c MANIFEST.md5) || exit 7
CPUS=(1 3 5 7 9 11 13 15 16 17 18 19 20 21 22 23)
V14=$Z/psro_run1/data/results/d50ph/drl/psro_v21-dA0_e30_TL/O-full
V15=$Z/psro_v15/data/results/d50ph/drl/psro_v21-dA0_e30_TL_v15/O-full
cd $D/xapps/verification/adversarial || exit 9
echo "start $(date '+%F %T')" >> $ST; t=$(date +%s)
taskset -c 0 $PY -u rebuild_candidates.py $D/out v14t0=$V14/t0 v15t0=$V15/t0 v15t1=$V15/t1 --workers 16 > $D/run.log 2>&1 & p=$!
for i in $(seq 180); do kill -0 $p 2>/dev/null || break; [ $(pgrep -P $p | wc -l) -ge 16 ] && break; sleep 1; done
i=0; for w in $(pgrep -P $p | sort -n | head -16); do taskset -a -pc ${CPUS[$i]} $w >/dev/null; i=$((i+1)); done
echo "pinned $i" >> $ST
wait $p; r=$?
echo "end rc=$r secs=$(( $(date +%s) - t )) $(date '+%F %T')" >> $ST
