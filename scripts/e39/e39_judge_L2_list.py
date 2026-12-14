"""E39 L2-list 判讀（規格 docs/thesis/E39_L2list_spec.md §6，執行前已寫定）。唯讀 L2_list.json。"""
import json, sys, statistics as st
J = sys.argv[1]; d = json.load(open(J))['by_seed']; seeds = sorted(d)
LIST = ['del1', 'del2', 'del4', 'fab1', 'del1+x0.6']
DELAY = ['step_x0.8', 'step_x0.6', 'drift_1pct']
EXT = {'X-L': ('X-L|alone', 'X-L|in-CZT'), 'X-R': ('X-R|alone', 'X-R|in-CZT'),
       'X-A(cell)': ('X-A|alone-cell', 'X-A|in-CZT'), 'X-A(drop)': ('X-A|alone', 'X-A|in-CZT')}
m = lambda xs: sum(xs) / len(xs)
print(f"seeds {seeds}")
print("\n(a) 名單盲點：S1 之竄改准入率 < X|alone（嚴格），計 seed 數（需 ≥6/8）")
for a in LIST:
    row = [f"{a:10s} S1 tam {m([d[s][a]['S1']['tampered_admitted'] for s in seeds]):.3f} none {m([d[s][a]['none']['tampered_admitted'] for s in seeds]):.3f}"]
    for k, (al, _) in EXT.items():
        n = sum(d[s][a]['S1']['tampered_admitted'] < d[s][a][al]['tampered_admitted'] for s in seeds)
        row.append(f"{k} {m([d[s][a][al]['tampered_admitted'] for s in seeds]):.3f} [{n}/8{'✓' if n>=6 else '✗'}]")
    print(' | '.join(row))
print("\n(b) 組合不損失：①名單攻擊 tam(in) ≤ S1+0.01（5 種攻擊全部）且 ②延遲攻擊 lure(in) ≤ lure(alone)+0.01（3 種全部），逐 seed")
for k, (al, inn) in EXT.items():
    c1 = [all(d[s][a][inn]['tampered_admitted'] <= d[s][a]['S1']['tampered_admitted'] + .01 for a in LIST) for s in seeds]
    c2 = [all(d[s][a][inn]['lure'] <= d[s][a][al]['lure'] + .01 for a in DELAY) for s in seeds]
    both = [x and y for x, y in zip(c1, c2)]
    print(f"{k:10s} ①{sum(c1)}/8 ②{sum(c2)}/8 兩者 {sum(both)}/8 {'✓' if sum(both)>=6 else '✗'}")
    for a in DELAY:
        n = sum(d[s][a][inn]['lure'] <= d[s][a][al]['lure'] + .01 for s in seeds)
        print(f"    ② {a:10s} lure alone {m([d[s][a][al]['lure'] for s in seeds])*100:5.1f}%  in {m([d[s][a][inn]['lure'] for s in seeds])*100:5.1f}%  [{n}/8]")
print("\n(c) 乾淨排除率（其他節點正常報告，平均 %）與延遲攻擊誘導率（%）")
pol = ['none', 'S1', 'S2'] + [v for p in EXT.values() for v in p if v != 'X-A|in-CZT'] + ['X-A|in-CZT']
seen = []
for p in pol:
    if p in seen: continue
    seen.append(p)
    ex = m([d[s]['clean'][p]['other_node_excluded'] for s in seeds]) * 100
    lu = [m([d[s][a][p]['lure'] for s in seeds]) * 100 for a in DELAY]
    tm = [m([d[s][a][p]['tampered_admitted'] for s in seeds]) * 100 for a in LIST]
    print(f"{p:16s} excl {ex:5.1f} | lure x0.8 {lu[0]:5.1f} x0.6 {lu[1]:5.1f} 1% {lu[2]:5.1f} | tam " + ' '.join(f"{a}:{t:5.1f}" for a, t in zip(LIST, tm)))
print("\nlate_share（S1，名單攻擊，平均）：", {a: round(m([d[s][a]['S1']['counts']['late']/max(1,d[s][a]['S1']['counts']['tam_n']) for s in seeds]), 3) for a in LIST})
print("checks:", d[seeds[0]].get('checks', json.load(open(J)).get('checks')))
