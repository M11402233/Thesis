# -*- coding: utf-8 -*-
"""check_e30v2.py — E30 v2 規格 §2 之 V-2（限制項）與 V-3（切分）。只寫標準輸出；任一失敗 exit 1。
環境同 psro.py（ZT_DATASET=d50ph …）。用法：python check_e30v2.py [--episodes 3]"""
import os
import sys
import numpy as np
import psro as P


def fail(m):
    print("✗", m)
    sys.exit(1)


def main():
    P._init_worker()
    G, E, ds = P._W["G"], P._W["E"], P._W["ds"]
    files = ds.files
    if len(files) != 8:
        fail(f"seed 數 {len(files)} ≠ 8")
    # V-3
    for f in range(8):
        tr, val, test = P.split_v2(f, files)
        if len(tr) != 6 or val in tr or test in tr or val == test or set(tr) | {val, test} != set(files):
            fail(f"V-3 fold {f}")
        if test != files[f] or val != files[(f + 1) % 8]:
            fail(f"V-3 fold {f} 順序")
    print("V-3 ✓ 8 個 fold：訓練 6／驗證 1／測試 1 互斥、聯集為全部")
    # V-2：T 偵測端恆選「門檻不動、不加標籤」（= 規則版判定）→ c 恆 0、λ 恆 0
    tr, val, test = P.split_v2(0, files)
    opps = [G.ScriptedAttack("step", 0.6), G.ScriptedAttack("drift", 0.01)]
    cls = P.lag_env_class(E, G)
    for mode, act in (("T", 4), ("TL", 4 * 3 + 0)):
        env = cls(ds, tr, test, opps, [0.5, 0.5], seed=7, det_mode=mode, obs_plus=True)
        env._lag_init()
        log = []
        n_clean = 0
        for e in range(int(sys.argv[sys.argv.index("--episodes") + 1]) if "--episodes" in sys.argv else 3):
            env.reset()
            done = False
            while not done:
                tam = env.ep.is_tampered(env.j)
                _, _, done, _, info = env.step(act)
                n_clean += not tam
            g = [env.c_sum[i] / max(env.c_n, 1) for i in (0, 1)]
            env.lam = [max(0.0, env.lam[i] + P.ETA_V2 * g[i]) for i in (0, 1)]
            log.append((env.c_sum[:], env.c_n, env.lam[:]))
            if env.c_sum != [0, 0] or env.lam != [0.0, 0.0]:
                fail(f"V-2 {mode}：恆選規則版判定時 c_sum={env.c_sum} λ={env.lam}")
            env.c_sum, env.c_n = [0, 0], 0
        print(f"V-2 ✓ {mode}：規則版動作 {len(log)} 個 episode、乾淨決定 {n_clean}，c 與 λ 恆 0")
    # V-2b：TL 於乾淨節點恆加 rejected 標籤 → c_rej > 0、c_nt ≥ 0，λ 遞增
    env = cls(ds, tr, test, opps, [0.5, 0.5], seed=7, det_mode="TL", obs_plus=True)
    env._lag_init()
    env.reset()
    done, k = False, 0
    while not done and k < 3000:
        a = 4 * 3 + 2 if env.action_masks()[4 * 3 + 2] else 4 * 3
        _, _, done, _, _ = env.step(a)
        k += 1
    if not (env.c_n > 0 and env.c_sum[1] > 0 and env.c_sum[0] >= 0):
        fail(f"V-2b：c_sum={env.c_sum} c_n={env.c_n}")
    lam = [max(0.0, P.ETA_V2 * env.c_sum[i] / env.c_n) for i in (0, 1)]
    if not lam[1] > 0:
        fail("V-2b λ_rej 未增加")
    print(f"V-2b ✓ 恆加 rejected：c_sum={env.c_sum}／{env.c_n}，λ 更新後 {np.round(lam, 4).tolist()}")
    print("ALL PASS")


if __name__ == "__main__":
    main()
