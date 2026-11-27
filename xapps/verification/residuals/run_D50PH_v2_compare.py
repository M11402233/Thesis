#!/usr/bin/env python3
"""run_D50PH_v2_compare.py — 固定名單攻擊下 v1 vs v2 融合（防禦規格 v2 §10.7；同分母）。
准入：v1 = decision == trusted；v2 = usage == admit。
指標（每試驗）：受測節點於注入窗之准入（攻擊者得利）與理由；其他節點於注入窗之乾淨准入數（分母）與喪失數（依理由）；
注入窗以外之准入喪失（外溢）；單秒注入時其他節點之 v1 改判標籤（步 1）。D2 另一讀法只於乾淨與持續攻擊並列。"""
import os, json, argparse, collections, multiprocessing as mp
import numpy as np
import ho_fusion as H
import ho_fusion_v2 as V
import run_D50PH_attacks as A
from run_D50PH_attacks_v11 import with_lists_keep

N, MID = A.N, A.MID
G = {}


def amap(ann, ver):
    if ver == "v1":
        return {(a["window"], a["node"]): (a["decision"] == "trusted", a["rule_id"], a["decision"]) for a in ann}
    return {(a["window"], a["node"]): (a["usage"] == "admit", a["why"], a["verdict"]) for a in ann}


def run_ver(D, s, ver, policy="now"):
    if ver == "v1":
        return amap(H.run_seed(D, G["scale"][s], G["base"][s], d2_policy=policy)[0], ver)
    return amap(V.run_seed_v2(D, G["scale"][s], G["base"][s], d2_policy=policy), ver)


def measure(c, ver, att, clean, j, wins, single):
    ws = set(wins)
    for k in ws:
        a = att.get((k, j))
        if a is None:
            c["att_no_record"] += 1
        else:
            c["att_n"] += 1; c["att_admit"] += a[0]; c["att_why_" + a[1]] += 1
    for key, cl in clean.items():
        k, n = key
        a = att.get(key)
        adm = a is not None and a[0]
        if k in ws and n == j:
            continue
        pre = "oth" if k in ws else "spill"
        if cl[0]:
            c[pre + "_base"] += 1
            if not adm:
                c[pre + "_lost"] += 1; c[pre + "_lost_why_" + ("no_record" if a is None else a[1])] += 1
        elif adm and k in ws:
            c["oth_gained"] += 1
        if single and ver == "v1" and k in ws and a is not None and a[2] != cl[2]:
            c[f"oth_label_{cl[2]}->{a[2]}"] += 1


def fake(n):
    return lambda r, j: (A.add_fake(r, j, n), set(), [])


def repl(add, rem):
    def op(r, j):
        r2, gone, dual = A.delete(r, j, rem)
        return (None, set(), dual) if r2 is None else (A.add_fake(r2, j, add), gone, dual)
    return op


def task(arg):
    s, j = arg
    D, post = G["D"][s], list(range(MID, N))
    out = {}

    def trial(name, op, wins, wl=A.with_lists, single=False, policies=("now",)):
        E, rec = wl(D, j, wins, lambda r: op(r, j))
        ok = [k for k in wins if rec[k]["ok"]]
        for pol in policies:
            for ver in ("v1", "v2"):
                c = out.setdefault(f"{name}|{ver}|{pol}", collections.Counter())
                c["trials"] += 1; c["no_target_windows"] += len(wins) - len(ok)
                if ok:
                    measure(c, ver, run_ver(E, s, ver, pol), G["clean"][(s, ver, pol)], j, ok, single)

    both = ("now", "short")
    for n in range(1, 7):
        trial(f"E1_+{n}", fake(n), post, policies=both)
    for add, rem in A.REPL:
        op = fake(add) if rem == 0 else repl(add, rem)
        trial(f"E7_+{add}/-{rem}_full", op, post, policies=both)
        if rem:
            trial(f"E7_+{add}/-{rem}_keepdelay", op, post, wl=with_lists_keep, policies=both)
    for name, op in (("fab+1", fake(1)), ("fab+3", fake(3)), ("del-1", repl(0, 1)), ("replace", repl(2, 2))):
        for k in range(N):
            trial(f"E5_{name}_full", op, [k], single=True)
            if not name.startswith("fab"):
                trial(f"E5_{name}_keepdelay", op, [k], wl=with_lists_keep, single=True)
    ci0 = A.ci_seq(D, j, {})
    for Dd in A.DURATIONS:
        for t0 in range(MID, N):
            if t0 + Dd <= N and not ci0[t0 - 1][0]:
                trial(f"E6_D{Dd}", fake(1), list(range(t0, t0 + Dd)))
    for g in A.GAPS:
        trial(f"E11b_g{g}", fake(1), [MID + m * (g + 1) for m in range(10) if MID + m * (g + 1) < N], single=True)
    return s, j, {k: dict(v) for k, v in out.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True); ap.add_argument("--clean-ref", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=12); ap.add_argument("--cells", default="2,3,4,5,6,7,8"); ap.add_argument("--test-seeds", default=None)
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    os.environ["ZT_DELAY_SOURCE"] = "percell_uemed"; os.environ["ZT_FUSION_ORDER"] = "severity"
    seeds = [str(x) for x in range(4200, 4208)]
    D = {s: H.load_seed(os.path.join(a.root, f"D50PH_ues50_t300_seed{s}_aux")) for s in seeds}
    G.update(D=D, scale={}, base={}, clean={})
    tests = a.test_seeds.split(",") if a.test_seeds else seeds
    cl = {}
    for s in tests:
        train = [t for t in seeds if t != s]
        vals = np.array([v for t in train for k in D[t]["si"] for c, u in D[t]["si"][k].items() if c in H.MMW for v in u.values() if v is not None])
        G["scale"][s] = 1.4826 * (float(np.median(np.abs(vals - np.median(vals)))) + 1e-9)
        dw = collections.defaultdict(list)
        for t in train:
            for i, v in H.dwell_from(D[t]).items():
                dw[i] += v
        G["base"][s] = H.d1_baseline(dw)
        raw = H.run_seed(D[s], G["scale"][s], G["base"][s])[0]
        ref = json.load(open(os.path.join(a.clean_ref, f"annotations_{s}.json")))
        if json.dumps(raw, ensure_ascii=False) != json.dumps(ref, ensure_ascii=False):
            raise SystemExit(f"✗ K-v1：seed {s} v1 乾淨輸出與 d50ph_fusion_v1 不同")
        for pol in ("now", "short"):
            for ver in ("v1", "v2"):
                G["clean"][(s, ver, pol)] = run_ver(D[s], s, ver, pol)
        c1, c2 = G["clean"][(s, "v1", "now")], G["clean"][(s, "v2", "now")]
        if {k for k, v in c1.items() if v[0]} != {k for k, v in c2.items() if v[0]} or set(c1) != set(c2):
            raise SystemExit(f"✗ K-v2：seed {s} 乾淨准入集合不同")
        v2a = V.run_seed_v2(D[s], G["scale"][s], G["base"][s])
        v2s = V.run_seed_v2(D[s], G["scale"][s], G["base"][s], d2_policy="short")
        cl[s] = dict(node_windows=len(c2),
                     admit={f"{ver}|{pol}": sum(v[0] for v in G["clean"][(s, ver, pol)].values()) for ver in ("v1", "v2") for pol in ("now", "short")},
                     v2_why=dict(collections.Counter(x["why"] for x in v2a)),
                     v2_delayed_publish={"now": sum(x["published_at_window"] > x["window"] for x in v2a),
                                         "short": sum(x["published_at_window"] > x["window"] for x in v2s)})
        print("clean", s, cl[s], flush=True)
    json.dump(cl, open(os.path.join(a.out, "clean.json"), "w"), indent=1, sort_keys=True)
    jobs = [(s, int(j)) for s in tests for j in a.cells.split(",")]
    R = collections.defaultdict(dict)
    with mp.get_context("fork").Pool(a.workers) as pool:
        for s, j, o in pool.imap_unordered(task, jobs):
            R[s][j] = o; print(s, j, "done", flush=True)
    json.dump({"spec": "docs/thesis/defense_spec_v2_draft.md v1.0 §10", "results": R}, open(os.path.join(a.out, "v2_compare.json"), "w"), sort_keys=True)
    T = collections.defaultdict(collections.Counter)
    for s in R:
        for j in R[s]:
            for k, v in R[s][j].items():
                T[k].update(v)
    json.dump({k: dict(v) for k, v in T.items()}, open(os.path.join(a.out, "totals.json"), "w"), indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
