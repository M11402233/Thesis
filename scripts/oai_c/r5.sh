#!/bin/bash
# R-5（規格 docs/thesis/OAI_C_dataset_spec.md §8）：hub ＋ RIC ＋ CU ＋ N DU ＋ N×K UE ＋ 排程換手。只寫入 $W 與 zt-feas-* 容器。
# 與 R-4 之 r_ho.sh 差異（R-4 失敗原因之修正）：
#  (1) UE 逐一啟動、逐一等待附著（上限 ATTACH_MAX 秒），附著後立即加路由；任一 UE 未附著即停（exit 5），不跳過。
#  (2) 附著當下記錄 hub UE ↔ CU 之 rrc_ue_id（R-4 誤把 rrc_ue_id 1 當成 hub UE 1）。
#  (3) 換手目標依 OAI find_target_du：來源 DU 之下一個 assoc_id（循環）；觸發前先把 UE 對目標 DU 之增益開到 HO_DB，
#      完成後對調（目標 0 dB、來源 HO_DB）；CU 回報之目標 PCI 與預測不符 → 記為不符（判準 §8.2）。
# usage: r5.sh W N K HOFILE      HOFILE 每行「<自 R_UP 起秒數> <hub UE 編號>」
# 前提：CN5G（oai-cn5g docker compose，含 oai-ext-dn）已啟動、用戶資料庫含 IMSI 001010000000001…NU。
# env: OAI_BUILD FLEXRIC SM HUB FLEXRIC_CONF XAPP TSL CPUSET ATTACH_MAX DUR HO_DB HO_WAIT
set -u
W=$1; N=$2; K=$3; HOFILE=$4
G=${OAI_BUILD:-~/oai_build_l2a}; F=${FLEXRIC:-~/flexric_build_e2apv2_kpmv203_gcc13}; SM=${SM:-~/oai_o1o4/sm2/}
HUB=${HUB:-~/oai_c_feas/hub/rfsim_hub}; FC=${FLEXRIC_CONF:-~/oai_c_feas/flexric.conf}
XAPP=${XAPP:-~/oai_c_feas/xapp_build/xapp_kpm_c16}; TSL=${TSL:-~/oai_c_feas/tsl.py}
CPUSET=${CPUSET:-}; ATTACH_MAX=${ATTACH_MAX:-300}; DUR=${DUR:-300}; HO_DB=${HO_DB:--10}; HO_WAIT=${HO_WAIT:-15}
TS=""; DCPU=""; [ -n "$CPUSET" ] && { TS="taskset -c $CPUSET"; DCPU="--cpuset-cpus=$CPUSET"; }
LP=/host$G:/host/lib/x86_64-linux-gnu:/host/usr/lib/x86_64-linux-gnu:/host/usr/local/lib:/host/lib64
LOGOPT="--log_config.global_log_options level,nocolor,time"
[ -e "$W/hub.conf" ] && { echo "拒絕覆寫 $W"; exit 1; }
mkdir -p "$W"; exec > >(tee -a "$W/run.log") 2>&1
echo "R5 start $(date +%s) N=$N K=$K CPUSET=$CPUSET ATTACH_MAX=$ATTACH_MAX DUR=$DUR HO_DB=$HO_DB"
md5sum "$0" "$HUB" "$G/nr-softmodem" "$G/nr-uesoftmodem" "$XAPP" "$HOFILE" > "$W/md5.txt"
cp "$HOFILE" "$W/ho_schedule.txt"
python3 ~/oai_c_feas/bin/mkconf.py "$W" "$N" || exit 2
NU=$((N*K))
{ for i in $(seq 0 $((N-1))); do echo "du $i $((4043+i))"; done
  for u in $(seq 1 $NU); do echo "ue $u $((5043+u))"; done
  for u in $(seq 1 $NU); do echo "gain $u $(( (u-1)%N )) 0"; done; } > "$W/hub.conf"
(setsid nohup $TS stdbuf -oL -eL "$HUB" -c "$W/hub.conf" -b ${BLOCK:-30720} -s 10 > "$W/hub.log" 2>&1 < /dev/null &); sleep 1
HP=$(pgrep -n -x rfsim_hub)
cd "$W"; (setsid nohup $TS stdbuf -oL -eL "$F/examples/ric/nearRT-RIC" -c "$FC" -p "$SM" > "$W/ric.log" 2>&1 < /dev/null &); sleep 2
cd "$W/cu"; (LD_LIBRARY_PATH=$G setsid nohup $TS stdbuf -oL -eL "$G/nr-softmodem" -O "$W/cu/cu.conf" $LOGOPT --telnetsrv --telnetsrv.shrmod ci --telnetsrv.listenaddr 127.0.0.1 > "$W/cu/cu.log" 2>&1 < /dev/null &)
for i in $(seq 60); do grep -q "Received NGSetupResponse" "$W/cu/cu.log" && break; sleep 1; done
grep -q "Received NGSetupResponse" "$W/cu/cu.log" || { echo CU_NG_FAIL; exit 3; }
for i in $(seq 0 $((N-1))); do
  cd "$W/du$i"; (LD_LIBRARY_PATH=$G setsid nohup $TS stdbuf -oL -eL "$G/nr-softmodem" --rfsim -O "$W/du$i/du$i.conf" $LOGOPT --rfsimulator.serveraddr 127.0.0.1 > "$W/du$i/du$i.log" 2>&1 < /dev/null &)
  ok=0; for k in $(seq 60); do grep -q "E2 SETUP RESPONSE rx" "$W/du$i/du$i.log" && { ok=1; break; }; sleep 1; done
  echo "du$i e2=$ok t=$(date +%s)"; [ $ok = 1 ] || { echo "DU${i}_E2_FAIL"; exit 4; }
done
# DU 之 assoc 順序（find_target_du 依此選目標）：du 索引依 assoc_id 由小到大
grep -o "Received F1 Setup Request from gNB_DU [0-9]* (du[0-9]*-rfsim) on assoc_id [0-9]*" "$W/cu/cu.log" \
  | sed -E 's/.*\(du([0-9]+)-rfsim\) on assoc_id ([0-9]+)/\2 \1/' | sort -n | awk '{print $2}' > "$W/du_assoc_order.txt"
[ "$(wc -l < "$W/du_assoc_order.txt")" = "$N" ] || { echo "ASSOC_ORDER_FAIL"; exit 4; }
mapfile -t ORD < "$W/du_assoc_order.txt"
next_du() { local s=$1 j; for j in $(seq 0 $((N-1))); do [ "${ORD[$j]}" = "$s" ] && { echo "${ORD[$(( (j+1)%N ))]}"; return; }; done; }
setgain() { # ue du dB
  if grep -q "^gain $1 $2 " "$W/hub.conf"; then sed -i "s/^gain $1 $2 .*/gain $1 $2 $3/" "$W/hub.conf"; else echo "gain $1 $2 $3" >> "$W/hub.conf"; fi; }
ctx_count() { grep -c "trigger UE context setup request" "$W/cu/cu.log"; }
declare -A RRC CUR
echo "# hub_ue imsi du rrc_ue_id attach_s" > "$W/ue_map.txt"
for u in $(seq 1 $NU); do
  i=$(( (u-1)%N )); j=$(( (u-1)/N + 1 )); imsi=$(printf "0010100000000%02d" $u); name=zt-feas-ue$i-$j; mkdir -p "$W/ue/$name"
  c0=$(ctx_count); t0=$(date +%s)
  sg docker -c "docker run -d $DCPU --name $name --cap-add NET_ADMIN --device /dev/net/tun -v /:/host:ro -v $W/ue/$name:/work -w /work -e LD_LIBRARY_PATH=$LP ubuntu:18.04 /host/usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 --library-path $LP /host$G/nr-uesoftmodem -C 3450720000 -r 106 --numerology 1 --ssb 516 --band 78 --uicc0.imsi $imsi --rfsim --rfsimulator.serveraddr 172.17.0.1 --rfsimulator.serverport $((5043+u))" > /dev/null
  ok=0; for k in $(seq $ATTACH_MAX); do sg docker -c "docker logs $name 2>&1" | grep -q "successfully configured, IPv4" && { ok=1; break; }; sleep 1; done
  if [ $ok != 1 ]; then echo "UE_ATTACH_FAIL hub_ue=$u imsi=$imsi after ${ATTACH_MAX}s load=$(cut -d' ' -f1 /proc/loadavg)"; exit 5; fi
  sg docker -c "docker exec $name /host/usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 --library-path /host/lib/x86_64-linux-gnu:/host/usr/lib/x86_64-linux-gnu /host/usr/bin/ip route add 192.168.70.128/26 dev oaitun_ue1"
  c1=$(ctx_count)
  [ $((c1 - c0)) = 1 ] || { echo "RRC_MAP_FAIL hub_ue=$u 新增 context 數 $((c1 - c0))（須為 1）"; exit 6; }
  r=$(grep "trigger UE context setup request" "$W/cu/cu.log" | tail -1 | sed -E 's/.*UE ([0-9]+) trigger UE context setup request.*/\1/')
  RRC[$u]=$r; CUR[$u]=$i
  echo "$u $imsi $i $r $(( $(date +%s) - t0 ))" >> "$W/ue_map.txt"
  echo "ue $u imsi=$imsi du=$i rrc=$r attach_s=$(( $(date +%s) - t0 )) load=$(cut -d' ' -f1 /proc/loadavg)"
done
TUP=$(date +%s); echo "R_UP $TUP"
for u in $(seq 1 $NU); do (sg docker -c "docker exec oai-ext-dn ping -D -i 0.2 -c $((DUR*5)) -W 3 10.0.0.$((u+1))" > "$W/ping_u$u.log" 2>&1 &); done
(cd "$W"; L2A_SECS=$DUR stdbuf -oL -eL timeout -s INT $((DUR+40)) $TS "$XAPP" -c "$FC" -p "$SM" 2>&1 | python3 -u "$TSL" > "$W/xapp.log") &
XP=$!
echo "# t_rel hub_ue rrc src predicted_tgt cu_pci match complete t_trigger t_complete" > "$W/ho_log.txt"
sort -n "$HOFILE" | while read -r trel hu; do
  [ -z "$trel" ] && continue
  now=$(( $(date +%s) - TUP )); [ $trel -gt $now ] && sleep $((trel - now))
  r=${RRC[$hu]}; src=${CUR[$hu]}; tgt=$(next_du "$src")
  setgain "$hu" "$tgt" "$HO_DB"; kill -HUP "$HP"; sleep 2
  h0=$(grep -c "handover for UE $r/.*complete" "$W/cu/cu.log"); tt=$(date +%s.%N)
  echo "ci trigger_f1_ho $r" | nc -q 2 127.0.0.1 9090 >> "$W/ho_telnet.out" 2>&1
  done_=0; for k in $(seq $HO_WAIT); do [ "$(grep -c "handover for UE $r/.*complete" "$W/cu/cu.log")" -gt "$h0" ] && { done_=1; break; }; sleep 1; done
  pci=$(grep "Handover triggered for UE $r/" "$W/cu/cu.log" | tail -1 | sed -E 's/.*PCI ([0-9]+).*/\1/')
  if [ $done_ = 1 ]; then setgain "$hu" "$tgt" 0; setgain "$hu" "$src" "$HO_DB"; kill -HUP "$HP"; CUR[$hu]=$tgt; fi
  echo "$trel $hu $r $src $tgt ${pci:-NA} $([ "${pci:-x}" = "$tgt" ] && echo 1 || echo 0) $done_ $tt $(date +%s.%N)" >> "$W/ho_log.txt"
done
wait $XP
echo "R_DONE $(date +%s) load=$(cut -d' ' -f1 /proc/loadavg)"
# 停止：bash ~/oai_c_feas/bin/down.sh（只停 zt-feas-* 與 oai_c_feas 之行程）
