#!/bin/bash
# O-1–O-4 情境 R-A／R-B（同一次 run）：UE 持續 ping，t=70、140、210 s 各做一次 F1 換手；
# 未持有 UE 之 DU 不送報告（R-B）。時間戳 UTC epoch；事件寫 events.log。
W=$1; SM=$2; X=~/oai_o1o4/bin/xapp_kpm_l2a
ev(){ echo "$(date +%s.%N | cut -c1-14) $*" >> $W/events.log; }
cd $W; : > events.log
ev xapp_start
L2A_SECS=330 setsid stdbuf -oL -eL timeout -s INT 360 $X -c $W/flexric.conf -p $SM 2>&1 | python3 -u $W/tsl.py > $W/xapp.log &
sleep 8
ev ping_start; sg docker -c "docker exec oai-ext-dn ping -i 0.05 -s 1000 -c 6400 10.0.0.2" > $W/ping.log 2>&1 &
sleep 62
for k in 1 2 3; do ev ho${k}_trigger; echo ci trigger_f1_ho | nc -q 2 127.0.0.1 9090 > $W/ho$k.out 2>&1; ev ho${k}_cmd_returned; [ $k = 3 ] || sleep 68; done
sleep 100
ev scenario_end
wait
