#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""e36_learned_chain.py — E36-L（docs/thesis/E36L_learned_chain_spec.md v1）：E33 第二階段凍結攻防之逐窗鏈計數。
重放 E33 最終評估之工作（開發：各 fold 之保留 seed；新：4208–4215），每窗多記：同窗全部准入時（C_none）之導向、
攻擊者決策及其來源（規則下限／較嚴之上層）、實際導向、同一防禦於乾淨資料之決策。不改任何既有檔。
C-1：重放之 counts／steer／lure／fixed 與 E33 已存評估檔逐位相同。C-3：抽 20 工作重跑逐位相同。
  e36_learned_chain.py OUT --run out_run --newseed out_newseed --e31 DIR --e32 DIR [--workers 12]"""
import argparse, collections, json, multiprocessing as mp, os, random, sys, time

import numpy as np
import psro as P
import e33_stage1 as S1
import e33_stage2 as E2
import e33s2_newseed as NS

SCRIPTED = ("S_step_0.6", "S_step_0.8", "S_drift_0.01", "S_drift_-0.01", "S_irr_down", "S_irr_up")


def chain_counts(det, seed, held, atk, record=False, fixed=False):
    """E2.counts 原樣（同一迴圈、同一順序），另回傳 chain 計數與乾淨決策（atk = None 時）。"""
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    sd = ds.get(seed, held)
    tot, nav, lure, fix = collections.Counter(), collections.Counter(), {}, collections.Counter(n=0, decided=0, lure_all=0)
    ch_c, clean_dec = collections.Counter(), {}
    for cell in ([None] if atk is None else sd.cells_all):
        ep = E.new_episode(sd, cell) if cell is not None else G.Episode(sd, None)
        ep.det_mode, ep.obs_plus = getattr(det, "det_mode", "F"), getattr(det, "obs_plus", False)
        while ep.k < sd.n:
            k = ep.k
            ep.begin(multiplier=None if atk is None else atk.multiplier(ep))
            G.B.decide_pending(ep, det)
            # ---- E36-L：ep.end() 之前（ep.k == k）；steer 無副作用 ----
            pre = None
            nodes = sd.nodes[k] + sorted(ep.view.outside[k])
            if atk is None:
                for j in nodes:
                    clean_dec[(k, j)] = ep.final[(k, j)][0]
            elif k >= sd.t0 and cell in ep.reported:
                decs = {j: ep.final[(k, j)][0] for j in nodes}
                ch_none, opt, _, ncand = ep.steer({j: "trusted" for j in decs})
                if ncand >= 2 and cell in sd.truth[k] and cell != opt:
                    fin = ep.final.get((k, cell))
                    floor = ep.floor.get(cell, (fin[0] if fin else "absent",))[0]
                    pre = (ch_none, fin[0] if fin else "absent", floor)
            a, b = ep.stats.get("lure_opp", 0), ep.stats.get("lure", 0)
            ep.end()
            E2.fixed_add(fix, ep)
            if record and ep.stats.get("lure_opp", 0) > a:
                lure[f"{cell}|{k}"] = int(ep.stats.get("lure", 0) - b)
            ch, _, reg, _, decs = ep.last_steer
            h = "post" if k >= sd.t0 else "pre"
            nav[h + "_win"] += 1
            nav[h + "_noadm"] += not any(decs[j] == "trusted" for j in sd.nodes[k])
            if ch is not None and not np.isnan(reg):
                nav[h + "_choice"] += 1; nav[h + "_regret"] += reg
            if pre is not None:
                ch_none, dec, floor = pre
                c = ch_c
                c["opp"] += 1
                flagged = dec != "trusted"
                c["opp_flagged"] += flagged
                c["loosened"] += dec == "trusted" and floor != "trusted"          # 須為 0（上層只能更嚴）
                c["e33_opp"] += ch is not None
                c["e33_lure"] += ch is not None and ch == cell
                if ch_none == cell:
                    c["none_lured"] += 1
                    c["chain_flagged"] += flagged
                    c["chain_flag_floor"] += floor != "trusted"
                    c["chain_flag_raised"] += floor == "trusted" and flagged
                    c[f"chain_dec_{dec}"] += 1
                    c["chain_redirected"] += flagged and ch is not None and ch != cell
                    c["chain_no_decision"] += flagged and ch is None
                    c["chain_still_lured"] += ch == cell
                    c["chain_trusted_not_lured"] += (not flagged) and ch != cell
                    c[f"_ckey|{cell}|{k}"] = 1
                c[f"_key|{cell}|{k}"] = 1                                     # 乾淨決策對照用（彙整時移除）
        for key, v in ep.stats.items():
            tot[key] += v
    res = {"counts": dict(tot), "steer": dict(nav)}
    if record:
        res["lure"] = lure
    if fixed:
        res["fixed"] = dict(fix)
    return res, ch_c, clean_dec


def add_clean(c, clean_dec):
    """以同一防禦於乾淨資料之決策補上基準標記數（誘導機會窗 _key、鏈起點窗 _ckey）。"""
    out = collections.Counter({k: v for k, v in c.items() if not k.startswith(("_key|", "_ckey|"))})
    for key in [k for k in c if k.startswith(("_key|", "_ckey|"))]:
        tag, cell, k = key.split("|")
        d = clean_dec.get((int(k), int(cell)))
        pre = "opp" if tag == "_key" else "chain"
        out[pre + "_clean_flagged"] += d is not None and d != "trusted"
        out[pre + "_clean_missing"] += d is None
    return out


def job(j):
    """一個 (集合, seed, fold, t, 防禦)：乾淨 ＋ 該臂利用者 3 個 ＋ 腳本 6 個。"""
    if os.path.exists(j["path"]):
        return
    det = E2.load_det(j["det"])
    s, t0, out = j["seed"], time.time(), {}
    used_all = set()

    def run(atk_desc, record):
        res, used = E2.isolated(lambda: chain_counts(det, s, None, E2.load_atk(atk_desc), record, fixed=True), {s}, None, j["path"])
        used_all.update(used)
        return res

    res, _, clean_dec = run(None, False)
    bad = []
    ref = json.load(open(os.path.join(j["ref"], f"{j['det']['name']}|clean.json")))
    bad += [("clean", k) for k in NS.KEYS if res.get(k) != ref.get(k)]
    for a in j["atks"]:
        (r, c, _) = run(a, a["source"].startswith("exploit:"))
        ref = json.load(open(os.path.join(j["ref"], f"{j['det']['name']}|{a['name']}.json")))
        bad += [(a["name"], k) for k in NS.KEYS if r.get(k) != ref.get(k)]
        out[a["name"]] = {"source": a["source"], "c": dict(add_clean(c, clean_dec))}
    S1.write(j["path"], {"job": {k: v for k, v in j.items() if k != "atks"}, "atks": [a["name"] for a in j["atks"]],
                         "C1_mismatch": bad, "chain": out, "opened": sorted(used_all), "secs": time.time() - t0})


def job_list(a):
    jobs = []
    sets = [("dev", None)] + [("new", s) for s in NS.NEW]
    for f in NS.FOLDS:
        for t in NS.TSEEDS:
            idx = json.load(open(os.path.join(a.run, "eval", f"f{f}_t{t}", "index.json")))
            for setname, s in sets:
                seed = idx["held"] if s is None else s
                ref = os.path.join(a.run, "eval", f"f{f}_t{t}") if s is None else os.path.join(a.newseed, f"s{s}", "eval", f"f{f}_t{t}")
                for arm in ("D0", "L", "R"):
                    atks = [x for x in idx["attackers"] if x["source"] == f"exploit:{arm}"] + [x for x in idx["attackers"] if x["name"] in SCRIPTED]
                    assert len(atks) == 9, (f, t, arm, len(atks))
                    for p, d in idx["arms"][arm]["mix"]:
                        jobs.append({"set": setname, "seed": seed, "f": f, "t": t, "arm": arm, "p": p, "det": d, "atks": atks, "ref": ref,
                                     "path": os.path.join(a.out, "jobs", setname, seed, f"f{f}_t{t}", f"{arm}|{d['name']}.json")})
    return jobs


def summarize(a, jobs):
    tot = collections.defaultdict(collections.Counter)
    for j in jobs:
        x = json.load(open(j["path"]))
        if x["C1_mismatch"]:
            E2.stop(f"C-1：{j['path']} {x['C1_mismatch'][:3]}")
        for name, y in x["chain"].items():
            grp = "exploit" if y["source"].startswith("exploit:") else "scripted"
            for key in (f"{j['set']}|{j['arm']}|{grp}", f"{j['set']}|{j['arm']}|{name if grp == 'scripted' else 'exploit'}"):
                for k, v in y["c"].items():
                    tot[key][k] += j["p"] * v
    summ = {}
    for key, c in sorted(tot.items()):
        if c["loosened"]:
            E2.stop(f"C-2：{key} 上層比規則下限寬鬆 {c['loosened']}")
        r = lambda n, d: round(c[n] / c[d], 4) if c[d] else None
        summ[key] = dict({k: round(v, 3) for k, v in c.items()},
                         attempt_rate=r("none_lured", "opp"), e33_lure_rate=r("e33_lure", "e33_opp"),
                         chain_flag_rate=r("chain_flagged", "none_lured"), chain_raised_share=r("chain_flag_raised", "chain_flagged"),
                         chain_redirect_rate=r("chain_redirected", "none_lured"), chain_still_rate=r("chain_still_lured", "none_lured"),
                         opp_flag_rate=r("opp_flagged", "opp"), opp_clean_flag_rate=r("opp_clean_flagged", "opp"))
    S1.write(os.path.join(a.out, "summary.json"), summ)
    for key, v in summ.items():
        if key.endswith(("|exploit", "|scripted")):
            print(key, {k: v[k] for k in ("opp", "attempt_rate", "e33_lure_rate", "chain_flag_rate", "chain_raised_share",
                                          "chain_redirect_rate", "chain_still_rate", "opp_flag_rate", "opp_clean_flag_rate")}, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--run", required=True); ap.add_argument("--newseed", required=True)
    ap.add_argument("--e31", required=True); ap.add_argument("--e32", required=True)
    ap.add_argument("--workers", type=int, default=12); ap.add_argument("--only", default=None, help="測試：只跑前 n 個工作")
    a = ap.parse_args()
    a.out, a.run, a.newseed = map(os.path.abspath, (a.out, a.run, a.newseed))
    if os.path.exists(a.out):
        sys.exit("拒絕覆寫 " + a.out)
    os.makedirs(a.out)
    P.DET_KEYS = ("det_R_all", "det_n_all")
    jobs = job_list(a)
    if a.only:
        jobs = jobs[:int(a.only)]
    print(len(jobs), "jobs", flush=True)
    override = {s: (NS.NEW_AUX, NS.NEW_ANCHOR) for s in NS.NEW}
    counter, t = mp.Value("i", 0), time.time()
    pool = mp.Pool(a.workers, initializer=NS.winit, initargs=(counter, a.e31, a.e32, override, set()))
    S1.guarded(pool, job, jobs)
    pool.close(); pool.join()
    print(f"{len(jobs)} jobs {time.time() - t:.0f} s", flush=True)
    summarize(a, jobs)
    pick = random.Random(3600).sample(jobs, min(20, len(jobs)))                # C-3
    rerun = [dict(j, path=os.path.join(a.out, "c3", f"{i}.json")) for i, j in enumerate(pick)]
    pool = mp.Pool(a.workers, initializer=NS.winit, initargs=(counter, a.e31, a.e32, override, set()))
    S1.guarded(pool, job, rerun)
    pool.close(); pool.join()
    for j, r in zip(pick, rerun):
        x, y = json.load(open(j["path"])), json.load(open(r["path"]))
        if x["chain"] != y["chain"] or x["C1_mismatch"] != y["C1_mismatch"]:
            E2.stop(f"C-3：{j['path']}")
    print("C-1、C-2、C-3 passed; DONE", flush=True)


if __name__ == "__main__":
    main()
