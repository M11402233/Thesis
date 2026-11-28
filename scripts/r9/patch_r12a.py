#!/usr/bin/env python3
"""r12a = r11 + LTE 錨點（協調端）事件紀錄（docs/thesis/defense_spec_v2_draft.md §13.2）。只觀測、不改行為；套用於 r11 之副本。
僅於 ZT_R12_ANCHOR_LOG=1 時輸出 R12_anchor_events.txt（工作目錄）：
  timeNs  event            imsi  a            b
          CMD_CONNECT      x     targetCell   site(1..3)      錨點指示 UE 連 mmWave（SendRrcConnectToMmWave）
          UE_INIT_ACCESS   x     mmCell       mmRnti          錨點收到 UE 經 LTE RRC 之初次連線成功回報
          CMD_HO           x     oldCell      targetCell      錨點送出 McHandoverRequest（EpcX2::DoSendMcHandoverRequest）
          GNB_HO_COMPLETE  x     senderCell   mmRnti          錨點收到目的 mmWave eNB 之 SecondaryCellHandoverCompleted（sender = X2 對端）
          CMD_SWITCH       x     useMmWave    rnti            錨點 SendRrcConnectionSwitch
          UE_REMOVED       x     rnti         0               錨點 RemoveUe
所有新增程式只讀取既有變數；map 以 find() 讀取；不呼叫隨機數、不排程事件。"""
import re
import sys

root = sys.argv[1].rstrip('/') + '/src/lte/model/'


def rd(n):
    return open(root + n).read()


def wr(n, s):
    open(root + n, 'w').write(s)


def once(s, old, new):
    assert s.count(old) == 1, (old[:90], s.count(old))
    return s.replace(old, new)


LOG = ('if (auto* zf = ZtR12AnchorLog())\n{IND}{{\n{IND}    *zf << Simulator::Now().GetNanoSeconds() << "\\t{EV}\\t" << {X} << "\\t" << {A} << "\\t" << {B} << std::endl;\n{IND}}}\n{IND}')


def log(ind, ev, x, a, b):
    return LOG.format(IND=' ' * ind, EV=ev, X=x, A=a, B=b)


# ---------------- lte-enb-rrc.cc ----------------
n = 'lte-enb-rrc.cc'
s = rd(n)
assert 'ZtR12AnchorLog' not in s
s = once(s, 'NS_LOG_COMPONENT_DEFINE("LteEnbRrc");\n',
         'NS_LOG_COMPONENT_DEFINE("LteEnbRrc");\n\n'
         '// R12a：錨點事件紀錄（只觀測）\n'
         'std::ofstream*\nZtR12AnchorLog()\n{\n'
         '    static int s_en = -1;\n    static std::ofstream s_f;\n'
         '    if (s_en < 0)\n    {\n'
         '        const char* e = std::getenv("ZT_R12_ANCHOR_LOG");\n'
         '        s_en = (e != nullptr && std::string(e) == "1") ? 1 : 0;\n'
         '        if (s_en)\n        {\n'
         '            s_f.open("R12_anchor_events.txt");\n'
         '            s_f << "% timeNs\\tevent\\timsi\\ta\\tb" << std::endl;\n'
         '        }\n    }\n'
         '    return s_en ? &s_f : nullptr;\n}\n')

# CMD_CONNECT site 1（UeManager，初次連線時）
old = ('                        m_rrc->m_rrcSapUser->SendRrcConnectToMmWave(\n'
       '                            m_rnti,\n'
       '                            m_rrc->m_bestMmWaveCellForImsiMap.find(m_imsi)->second);\n')
s = once(s, old, '                        ' + log(24, 'CMD_CONNECT', 'm_imsi',
                                                 'm_rrc->m_bestMmWaveCellForImsiMap.find(m_imsi)->second', '1') + old.lstrip(' '))
# CMD_CONNECT sites 2–3（LteEnbRrc，outage 後首次可連）
pat = re.compile(r'\n( +)m_rrcSapUser->SendRrcConnectToMmWave\(GetRntiFromImsi\(imsi\), maxSinrCellId\);\n')
ms = list(pat.finditer(s))
assert len(ms) == 2, len(ms)
for site, m in zip((3, 2), reversed(ms)):
    ind = len(m.group(1))
    rep = '\n' + ' ' * ind + log(ind, 'CMD_CONNECT', 'imsi', 'maxSinrCellId', str(site)) + \
          'm_rrcSapUser->SendRrcConnectToMmWave(GetRntiFromImsi(imsi), maxSinrCellId);\n'
    s = s[:m.start()] + rep + s[m.end():]

# UE_INIT_ACCESS
old = ('    NS_LOG_FUNCTION(this << rnti);\n'
       '    GetUeManager(rnti)->RecvRrcSecondaryCellInitialAccessSuccessful(mmWaveRnti, mmWaveCellId);\n')
s = once(s, old, '    NS_LOG_FUNCTION(this << rnti);\n    ' +
         log(4, 'UE_INIT_ACCESS', 'GetUeManager(rnti)->GetImsi()', 'mmWaveCellId', 'mmWaveRnti') +
         'GetUeManager(rnti)->RecvRrcSecondaryCellInitialAccessSuccessful(mmWaveRnti, mmWaveCellId);\n')

# GNB_HO_COMPLETE
old = '        "Only the LTE cell (coordinator) can receive a SecondaryCellHandoverCompleted message");\n'
s = once(s, old, old + '    ' + log(4, 'GNB_HO_COMPLETE', 'params.imsi', 'params.cellId', 'params.mmWaveRnti').rstrip(' '))

# CMD_SWITCH
old = 'UeManager::SendRrcConnectionSwitch(bool useMmWaveConnection)\n{\n'
s = once(s, old, old + '    if (!m_rrc->m_ismmWave)\n    {\n        ' +
         log(8, 'CMD_SWITCH', 'm_imsi', '(useMmWaveConnection ? 1 : 0)', 'm_rnti').rstrip(' ') + '    }\n')

# UE_REMOVED
old = ('LteEnbRrc::RemoveUe(uint16_t rnti)\n{\n    NS_LOG_FUNCTION(this << (uint32_t)rnti);\n'
       '    std::map<uint16_t, Ptr<UeManager>>::iterator it = m_ueMap.find(rnti);\n')
s = once(s, old, old + '    if (!m_ismmWave && it != m_ueMap.end())\n    {\n        ' +
         log(8, 'UE_REMOVED', 'it->second->GetImsi()', 'rnti', '0').rstrip(' ') + '    }\n')
wr(n, s)

# ---------------- epc-x2.cc ----------------
n = 'epc-x2.cc'
s = rd(n)
assert 'ZtR12AnchorLog' not in s
s = once(s, '#include "ns3/packet.h"\n', '#include "ns3/packet.h"\n\n#include <fstream>\n')
s = once(s, 'NS_LOG_COMPONENT_DEFINE("EpcX2");\n',
         'NS_LOG_COMPONENT_DEFINE("EpcX2");\n\nstd::ofstream* ZtR12AnchorLog(); // 定義於 lte-enb-rrc.cc（R12a）\n')
old = 'EpcX2::DoSendMcHandoverRequest(EpcX2SapProvider::SecondaryHandoverParams params)\n{\n    NS_LOG_FUNCTION(this);\n'
s = once(s, old, old + '    ' + log(4, 'CMD_HO', 'params.imsi', 'params.oldCellId', 'params.targetCellId').rstrip(' '))
wr(n, s)
print("patched", root)
