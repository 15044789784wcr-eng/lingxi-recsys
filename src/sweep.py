# -*- coding: utf-8 -*-
"""快速调参: NCF / MF 不同配置下的 NDCG@10 / Recall@10。"""
import os, sys, time, numpy as np
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "src"))
from models import MatrixFactorization, NCF
from evaluate import _split_by_user, evaluate_rec
from train import load_data, build_implicit_matrix

prompts, users, interactions = load_data()
R = build_implicit_matrix(users, prompts, interactions)
train, test = _split_by_user(R, 0.2)
seen = {u: set(np.where(train[u] > 0)[0].tolist()) for u in range(train.shape[0])}
n_u, n_i = R.shape
print(f"n_u={n_u} n_i={n_i} train_pos={int(train.sum())}")

configs = [
    ("MF f=32 ep=40 lr=.05 bs=512", lambda: MatrixFactorization(n_u, n_i, factors=32, epochs=40, lr=0.05, batch_size=512)),
    ("MF f=48 ep=40 lr=.1  bs=256", lambda: MatrixFactorization(n_u, n_i, factors=48, epochs=40, lr=0.1, batch_size=256)),
    ("NCF f=32 h=128 ep=40 lr=3e-3", lambda: NCF(n_u, n_i, factors=32, hidden=128, epochs=40, batch_size=1024, lr=3e-3)),
    ("NCF f=48 h=128 ep=30 lr=5e-3", lambda: NCF(n_u, n_i, factors=48, hidden=128, epochs=30, batch_size=1024, lr=5e-3)),
]
for label, factory in configs:
    t0 = time.time()
    m = factory()
    m.set_seen(seen)
    m.fit(train, {})
    r = evaluate_rec(m, test, top_k_list=(5, 10))
    dt = time.time() - t0
    print(f"{label:<34} NDCG@10={r[10]['ndcg']:.4f} Recall@10={r[10]['recall']:.4f} "
          f"Hit@10={r[10]['hitrate']:.4f}  ({dt:.0f}s)")
