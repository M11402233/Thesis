#!/bin/bash
# D-50PH 之第 0 輪對照（ref_round0）、psro.py --g4-only 核對（delay3 池）、E29 Rule 欄。只用預設 CPU 之 2 個行程。
GH=$HOME/zt_dev/game_hf; O=$GH/out; PY=$HOME/venvs/drl/bin/python
export ZT_DATASET=d50ph ZT_DELAY_SOURCE=percell_uemed ZT_FUSION_ORDER=severity ZT_HF_ANCHOR=$HOME/oran-zt-kpm-verification/data/d50ph_r12a_prefix OMP_NUM_THREADS=1
cd $GH/adversarial || exit 9
for v in v2 v21-dA0 v21-dA1; do
  export ZT_HF_FUSION=$v
  $PY ref_round0_d50ph.py $O/ref_round0_$v.json --workers 2 > $O/ref_round0_$v.log 2>&1; echo "ref_round0 $v rc=$? $(date '+%F %T')" >> $O/round0.status
  $PY psro.py --level O-full --train-seed 0 --workers 2 --payoff-split train --max-rounds 12 --attack-pool delay3 \
      --round0-ref $O/ref_round0_$v.json --g4-only > $O/g4_$v.log 2>&1; echo "g4 $v rc=$? $(date '+%F %T')" >> $O/round0.status
done
echo G4DONE >> $O/round0.status
for v in v2 v21-dA0 v21-dA1; do
  ZT_HF_FUSION=$v $PY ref_E29_d50ph.py $O/ref_E29_$v.json --workers 2 > $O/ref_E29_$v.log 2>&1; echo "ref_E29 $v rc=$? $(date '+%F %T')" >> $O/round0.status
done
echo DONE >> $O/round0.status
