#!/bin/bash
# v2.1 比較（跑兩次，逐位比對）＋ 賽局接入完整檢查。CPU 2–15 為隔離核心，不做負載平衡：每個行程各固定一顆。
R=$HOME/oran-zt-kpm-verification; O=$R/data/results/phase2; V=$HOME/zt_dev/ho_fusion_v1; GH=$HOME/zt_dev/game_hf
ST=$O/d50ph_v21_compare.status; PY=$HOME/venvs/drl/bin/python
cd $V && md5sum -c MD5 --quiet || { echo "FAIL md5" >> $ST; exit 9; }
for d in $O/d50ph_v21_compare $O/d50ph_v21_compare_rerun $ST; do [ -e $d ] && { echo "拒絕覆寫 $d"; exit 8; }; done
pin() {  # $1 = 父行程 pid, $2 = worker 數
  for i in $(seq 120); do [ $(pgrep -P $1 | wc -l) -ge $2 ] && break; sleep 1; done
  c=2; for p in $(pgrep -P $1 | sort -n); do taskset -a -pc $c $p >/dev/null; c=$((c+2)); done
  echo "pinned $(for p in $(pgrep -P $1); do ps -o psr= -p $p; done | tr -d ' ' | tr '\n' ' ')"
}
v21() {  # $1 = 輸出目錄名, $2 = workers
  cd $V && exec env ZT_DATASET=d50ph $PY run_D50PH_v21_compare.py --root $R/data/ues50_ph_r11_seeds --prefix $R/data/d50ph_r12a_prefix \
    --clean-ref $O/d50ph_fusion_v1 --wc-ref $O/d50ph_v2_worstcase --out $O/$1 --workers $2
}
echo "start $(date '+%F %T')" >> $ST
( v21 d50ph_v21_compare 12 ) > $O/d50ph_v21_compare.log 2>&1 & P1=$!
for v in v2 v21-dA0 v21-dA1; do
  ( cd $GH/adversarial && exec env ZT_DATASET=d50ph ZT_DELAY_SOURCE=percell_uemed ZT_FUSION_ORDER=severity ZT_HF_ANCHOR=$R/data/d50ph_r12a_prefix ZT_HF_FUSION=$v \
      OMP_NUM_THREADS=1 taskset -c 2 $PY check_game_hf.py ../out/full_$v.json --workers 7 ) > $GH/out/full_$v.log 2>&1 & G=$!
  pin $G 7 >> $GH/out/pin.log; wait $G; echo "$v rc=$? $(date '+%F %T')" >> $GH/out/status.txt
done
echo DONE >> $GH/out/status.txt
( export OMP_NUM_THREADS=1; cd $V; v21() { exec env ZT_DATASET=d50ph taskset -c 2 $PY run_D50PH_v21_compare.py --root $R/data/ues50_ph_r11_seeds --prefix $R/data/d50ph_r12a_prefix \
    --clean-ref $O/d50ph_fusion_v1 --wc-ref $O/d50ph_v2_worstcase --out $O/d50ph_v21_compare_rerun --workers 7; }; v21 ) > $O/d50ph_v21_compare_rerun.log 2>&1 & P2=$!
pin $P2 7 >> $GH/out/pin.log
wait $P1; r1=$?; echo "run1 rc=$r1 $(date '+%F %T')" >> $ST
wait $P2; r2=$?; echo "run2 rc=$r2 $(date '+%F %T')" >> $ST
if [ $r1 = 0 ] && [ $r2 = 0 ]; then
  for f in v21.json summary.json diag_clean.json; do cmp $O/d50ph_v21_compare/$f $O/d50ph_v21_compare_rerun/$f && echo "$f IDENTICAL" >> $ST || echo "$f DIFFER" >> $ST; done
fi
echo DONE >> $ST
