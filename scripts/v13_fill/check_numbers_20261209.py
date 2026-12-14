"""Recompute E36-L / E35v2 numbers cited in thesis_v13.md from script outputs and assert they appear in text."""
import json,re,sys
T=open('docs/thesis/thesis_v13.md',encoding='utf8').read()
P='data/results/phase2/'
bad=0
def chk(label,val,fmt):
    global bad
    s=fmt%val
    ok=s in T
    if not ok: bad+=1
    print(('OK  ' if ok else 'MISS'),label,s)
S=json.load(open(P+'e36l_learned_chain/summary.json'))
for ds in('dev','new'):
    for a in('D0','L','R'):
        d=S[f'{ds}|{a}|exploit']
        chk(f'{ds} {a} attempt',100*d['none_lured']/d['e33_opp'] if 'e33_opp' in d else 0,'%.1f')
        chk(f'{ds} {a} opp_flag vs clean',100*d['opp_flagged']/d['opp'],'%.1f')
        chk(f'{ds} {a} opp_clean',100*d['opp_clean_flagged']/d['opp'],'%.1f')
        if d.get('none_lured'): chk(f'{ds} {a} flagged among attempt',100*d['chain_flagged']/d['none_lured'],'%.1f')
for ds in('dev','new'):
    for a in('L','R'):
        d=S[f'{ds}|{a}|scripted']
        chk(f'{ds} {a} scripted flagged share',100*d['chain_flagged']/d['none_lured'],'%.1f')
print('MISSING',bad)
