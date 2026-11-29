#!/bin/bash
# 中斷續跑等價：以短試訓設定（TL × 舊觀測，結果不得引用）於獨立程式副本執行，第 1 輪出現第一個存檔時以與正式啟動
# 相同之方式（timeout 之行程群組）終止，續跑至結束；state.json 與各最佳回應之驗證曲線須同於未中斷之執行。
# usage: test_psro_resume.sh 程式副本根目錄 未中斷執行之_O-full/t0_目錄 round0_ref
D=$1; REF=$2; R0=$3; PY=$HOME/venvs/drl/bin/python
export ZT_DATASET=d50ph ZT_DELAY_SOURCE=percell_uemed ZT_FUSION_ORDER=severity ZT_HF_ANCHOR=$HOME/oran-zt-kpm-verification/data/d50ph_r12a_prefix OMP_NUM_THREADS=1 ZT_HF_FUSION=v21-dA0
[ -e $D/data ] && { echo "拒絕覆寫 $D/data"; exit 8; }
cd $D/xapps/verification/adversarial || exit 9
RUN="$PY -u psro.py --level O-full --train-seed 0 --workers 2 --payoff-split train --max-rounds 12 --det-mode TL --obs base --smoke --br-max 20000 --br-every 10000 --round0-ref $R0"
T=$D/data/results/d50ph/drl/psro_v21-dA0_smoke_e30_TL/O-full/t0
timeout -s TERM -k 60 7200 $RUN > $D/part1.log 2>&1 & p=$!
done_zip() { ls $T/models/r1/*.zip 2>/dev/null | grep -v _best_tmp; }   # 只認已完成之最佳回應
until [ -n "$(done_zip)" ] || ! kill -0 $p 2>/dev/null; do sleep 2; done
kill -0 $p 2>/dev/null || { echo "✗ 未及中斷即結束"; exit 1; }
sleep 1; kept=$(done_zip); [ -n "$kept" ] || { echo "✗ 無已完成存檔"; exit 1; }
echo "中斷時 models/r1：$(ls $T/models/r1 | tr '\n' ' ')"; stamp=$(stat -c '%n %Y' $kept)
kill -TERM $p; wait $p; echo "part1 rc=$?"
sleep 5
pgrep -f "br-max 20000" > /dev/null && { echo "✗ 終止後仍有行程"; exit 1; }
echo "終止後無殘留行程"
$RUN > $D/part2.log 2>&1 || { echo "✗ 續跑失敗"; exit 1; }
grep -q "續跑：" $D/part2.log || { echo "✗ 未走續跑路徑"; exit 1; }
[ "$(stat -c '%n %Y' $kept)" = "$stamp" ] && echo "已完成存檔未重寫" || { echo "✗ 已完成存檔被重寫"; exit 1; }
$PY -I - $REF $T <<'P'
import json, sys, glob, os
def load(d):
    s = json.load(open(os.path.join(d, "state.json")))
    s.pop("meta_runs", None); s.get("G4", {}).pop("round0_ref", None)
    for pool in ("D", "A"):
        for x in s[pool]:
            if "paths" in x:
                x["paths"] = {k: os.path.basename(v) for k, v in x["paths"].items()}
    c = {os.path.relpath(f, d): json.load(open(f)) for f in glob.glob(os.path.join(d, "models", "*", "*_curve.json"))}
    return s, c
(a, ca), (b, cb) = load(sys.argv[1]), load(sys.argv[2])
bad = [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
print("state 欄位", len(a), "不同", bad, "｜驗證曲線", len(ca), len(cb), "相同" if ca == cb else "不同")
sys.exit(1 if bad or ca != cb or not ca else 0)
P
r=$?; [ $r = 0 ] && echo RESUME-IDENTICAL || echo RESUME-DIFFERENT; exit $r
