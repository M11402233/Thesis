#!/bin/bash
# D-50PH 換手較少補充組 步 A：F255、seed 4201–4204、31 秒（docs/thesis/D50PH_fewerHO_supplement_spec.md v1）。只寫 data/pilot_d50_fewerho_A（診斷）。對照為 D-50PH 正式資料同 seed 同區間。
set -u
REPO=$HOME/oran-zt-kpm-verification; NS=$HOME/ns-3-mmwave-oran-r11; OUT=$REPO/data/pilot_d50_fewerho_A
BIN=$NS/build/scratch/ns3.38.rc1-scenario-three-optimized
[ -e $OUT ] && { echo "$OUT exists"; exit 1; }
grep -q "F255 rc=0 " $REPO/data/pilot_d50_lowho_v2/summary.txt || { echo "STOP: v2 F255 not complete"; exit 1; }
want="bed17a3a19ccb01ceed45618126f54df build/scratch/ns3.38.rc1-scenario-three-optimized
df97e0b626cd31b4135c9b4d6af70122 build/lib/libns3.38.rc1-lte-optimized.so
37b7dde72a807ab162c423bc74024d6e build/lib/libns3.38.rc1-network-optimized.so
dc7458cac41d1d64c63c3ae14197a9a9 build/lib/libns3.38.rc1-mmwave-optimized.so"
while read -r h f; do [ "$(md5sum $NS/$f | cut -d' ' -f1)" = "$h" ] || { echo "STOP: md5 $f differs"; exit 1; }; done <<< "$want"
mkdir -p $OUT
log() { echo "$(date -u '+%F %T UTC') $*" | tee -a $OUT/summary.txt; }
echo "DIAGNOSTIC_ONLY D-50PH fewer-handover step A; not thesis data; spec D50PH_fewerHO_supplement_spec.md" > $OUT/README_DIAGNOSTIC_ONLY.txt
log "gate: r11 binary and libs md5 ok; host $(hostname)"
unset ZT_R10_TRACE; export ZT_R7_S2=1 ZT_R10_RETX_TAG=1
export LD_LIBRARY_PATH=$NS/build/lib   # RUNPATH 寫死 /home/cindy/…（同 collect_ds12_r11.sh）；函式庫 md5 已於上方核對
[ "$(ldd $BIN | grep -c "not found")" = 0 ] && [ "$(ldd $BIN | grep libns3 | grep -vc "$NS/build/lib")" = 0 ] || { log "STOP: libraries not resolved from $NS"; exit 1; }
for s in 4201 4202 4203 4204; do
  v=F255_$s; d=$OUT/$v; mkdir -p $d; mode=FixedTtt; extra="--ns3::LteEnbRrc::FixedTttValue=255"
  ( cd $d && st=$(date +%s)
    timeout 129600 $BIN --RngRun=$s --simTime=31 --totalUes=50 --e2nrEnabled=true --handoverMode=$mode \
      --configuration=1 --minSpeed=3 --maxSpeed=10 --indicationPeriodicity=1.0 --heuristicType=-1 $extra > run.log 2>&1
    r=$?; echo "$(date -u '+%F %T UTC') $v rc=$r secs=$(( $(date +%s) - st ))" >> $OUT/summary.txt ) &
  log "launched $v $mode $extra"
done
wait
log "runs finished"
