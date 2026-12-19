# -*- coding: utf-8 -*-
"""调试: 检查 MF / NCF 是否真的学习到了判别性 (正样本分 > 负样本分)。"""
import os, csv, numpy as np
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import sys
sys.path.insert(0, BASE)
from models import MatrixFactorization, NCF
from evaluate import _split_by_user
from train import load_data, build_implicit_matrix

prompts, users, interactions = load_data()
R = build_implicit_matrix(users, prompts, interactions)
train, test = _split_by_user(R, 0.2)
n_u, n_i = R.shape
print(f"R={R.shape} train_pos={int(train.sum())} test_pos={int(test.sum())}")

for name, model in [("MF", MatrixFactorization(n_u, n_i, factors=32, epochs=12, lr=0.05)),
                    ("NCF", NCF(n_u, n_i, factors=24, hidden=64, epochs=12, batch_size=1024))]:
    seen = {u: set(np.where(train[u] > 0)[0].tolist()) for u in range(n_u)}
    model.set_seen(seen)
    model.fit(train, {})
    if hasattr(model, 'U'):
        print(f"  U norm={np.linalg.norm(model.U):.4f} V norm={np.linalg.norm(model.V):.4f}")
    if hasattr(model, 'pu'):
        print(f"  pu norm={np.linalg.norm(model.pu):.4f} qi norm={np.linalg.norm(model.qi):.4f}")
    # 对前 50 个有正样本的用户, 检查正样本分 vs 随机负样本分
    pos_scores, neg_scores = [], []
    for u in range(50):
        pos = np.where(test[u] > 0)[0]
        if len(pos) == 0:
            continue
        rec = dict(model.recommend(u, top_n=200, exclude_seen=True))
        s = model.recommend(u, top_n=2500, exclude_seen=False)
        scores = {i: v for i, v in s}
        for p in pos:
            if p in scores:
                pos_scores.append(scores[p])
        # 随机 20 个非正样本
        neg_items = np.random.choice(n_i, size=20, replace=False)
        for ni in neg_items:
            if ni not in pos and ni in scores:
                neg_scores.append(scores[ni])
    pos_scores = np.array(pos_scores); neg_scores = np.array(neg_scores)
    print(f"{name}: pos_mean={pos_scores.mean():.4f} neg_mean={neg_scores.mean():.4f} "
          f"pos>neg frac={(pos_scores[:, None] > neg_scores[None, :]).mean():.3f}")
