#!/bin/bash
# E30 v1.5（§11 乾淨不准入上限，容許差 0；敏感度 0.02）：啟動前檢查 → 依序 18＋1 組正式 PSRO。
# 新機器執行；程式樹：檢查用 ~/zt_dev/psro_v15_check、正式用 ~/zt_dev/psro_v15（兩者程式相同，MANIFEST 相同）。
# 檢查任一失敗即停，不啟動訓練。正式組每組上限 24 小時；FAILED 即停整個佇列；INCOMPLETE 照記並續下一組。
# 下一組開始前若存在 ~/zt_dev/psro_v15/PAUSE 即停（不中斷進行中之組）。
Z=$HOME/zt_dev; C=$Z/psro_v15_check; D=$Z/psro_v15; ST=$D/status.txt; PY=$HOME/venvs/drl/bin/python
export ZT_DATASET=d50ph ZT_DELAY_SOURCE=percell_uemed ZT_FUSION_ORDER=severity ZT_HF_ANCHOR=$HOME/oran-zt-kpm-verification/data/d50ph_r12a_prefix OMP_NUM_THREADS=1 ZT_HF_FUSION=v21-dA0
cd $D || exit 9
log() { echo "$* $(date '+%F %T')" >> $ST; }
for t in $C $D; do (cd $t && md5sum --quiet -c MANIFEST.md5) || { log "✗ MANIFEST $t"; exit 7; }; done
cmp -s $C/xapps/verification/adversarial/psro.py $D/xapps/verification/adversarial/psro.py || { log "✗ 兩樹程式不同"; exit 7; }
pin() {  # $1 = 父行程, $2 = worker 數, 其餘 = CPU 列表
  local p=$1 w=$2 i q c; shift 2
  for i in $(seq 180); do kill -0 $p 2>/dev/null || return; q=$(pgrep -P $p | head -1); [ -n "$q" ] && [ $(pgrep -P $q | wc -l) -ge $w ] && break; sleep 1; done
  i=0; c=("$@"); for q in $(pgrep -P $(pgrep -P $p | head -1) | sort -n); do taskset -a -pc ${c[$i]} $q >/dev/null; i=$((i+1)); done
  log "pinned $i"
}
chk() {  # $1 = 名稱, 其餘 = 指令（於檢查樹之 adversarial 目錄）
  local n=$1 t=$(date +%s); shift
  ( cd $C/xapps/verification/adversarial && taskset -c 24-27 "$@" ) > $C/out/$n.log 2>&1; r=$?
  log "check $n rc=$r secs=$(( $(date +%s) - t ))"; [ $r = 0 ] || { log "STOP（檢查失敗；未啟動訓練）"; exit 1; }
}
mkdir -p $C/out
log "chain start"
chk ntcap $PY check_ntcap.py --data --fold 0
chk game_check $PY check_game_hf.py $C/out/check.json --workers 4
chk game_cmp $PY -I -c 'import json,sys; a,b=(json.load(open(p)) for p in sys.argv[1:]); sys.exit(a!=b)' $Z/hf2/out/check_v21-dA0.json $C/out/check.json
chk g4 $PY psro.py --level O-full --train-seed 0 --workers 4 --payoff-split train --max-rounds 12 --round0-ref $C/ref_round0.json --g4-only --nontrust-cap 0
for m in F TL; do
  chk smoke_$m $PY psro.py --level O-full --train-seed 0 --workers 2 --payoff-split train --max-rounds 12 --det-mode $m --obs base \
      --smoke --br-max 20000 --br-every 10000 --round0-ref $C/ref_round0.json --nontrust-cap 0
done
chk smoke_out $PY -I -c '
import glob,json,sys
fs=[f for f in glob.glob(sys.argv[1]+"/data/results/d50ph/drl/psro_*_smoke_e30*_v15/O-full/t0/models/r*/D*_curve.json")]
assert len(fs)>=4, fs
for f in fs:
    j=json.load(open(f)); assert j["nontrust_tol"]==0 and j["nontrust_cap_D0"] is not None and all(len(c)==4 for c in j["curve"]), f
    print(f.split("/")[-4], f.split("/")[-1], "cap", round(j["nontrust_cap_D0"],4), "best", j["best_step"], [round(c[3],3) for c in j["curve"]])
' $C
log "checks passed"
CPUS=(1 3 5 7 9 11 13 15 16 17 18 19 20 21 22 23)
QUEUE=()
for m in TL T F; do for l in O-full O-outcome; do for s in 0 1 2; do QUEUE+=("$m $l $s 0"); done; done; done
QUEUE+=("TL O-full 0 0.02")
cd $D/xapps/verification/adversarial || exit 9
for g in "${QUEUE[@]}"; do
  set -- $g; m=$1; l=$2; s=$3; tol=$4; name="${m}_${l}_t${s}_tol${tol}"
  [ -e $D/PAUSE ] && { log "PAUSE 存在，停於 $name 之前"; exit 0; }
  t=$(date +%s); log "group $name start"
  taskset -c 0 timeout -s TERM -k 60 86400 $PY -u psro.py --level $l --train-seed $s --workers 16 --payoff-split train --max-rounds 12 \
      --det-mode $m --obs base --round0-ref $D/ref_round0.json --nontrust-cap $tol > $D/run/$name.log 2>&1 & p=$!
  pin $p 16 "${CPUS[@]}"
  wait $p; r=$?
  case $r in 0) grep -q "^停止：" $D/run/$name.log && s2=COMPLETE || s2=ENDED-without-stop ;; 124) s2=INCOMPLETE-time-cap ;; *) s2=FAILED ;; esac
  log "group $name $s2 rc=$r secs=$(( $(date +%s) - t ))"
  [ $s2 = FAILED ] && { log "STOP（$name 失敗）"; exit 1; }
done
log "ALL DONE"
