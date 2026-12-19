# -*- coding: utf-8 -*-
"""
引语 (Yinyu) — AI 提示词推荐系统
训练与评测流水线:
    1. 读取数据, 构造隐式反馈矩阵 (评分 >= 4 视为正反馈);
    2. 构建 TF-IDF 内容特征;
    3. 训练全部候选模型并做离线评测 (Precision/Recall/NDCG/HitRate/MAP);
    4. 输出结果 JSON + 选出最佳模型, 导出服务端工件。

内存说明: 运行环境对单进程内存有上限, 因此逐模型训练并在评测后立即释放,
          仅对最终选出的最佳模型重新训练一次以导出服务端参数。
"""
import os
import csv
import json
import time
import gc
import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUT_DIR = os.path.join(BASE_DIR, "output")
ART_DIR = os.path.join(OUT_DIR, "artifacts")

from features import build_tfidf, build_item_meta
from models import (Popularity, ContentBased, UserCF, ItemCF,
                    MatrixFactorization, NCF, Hybrid)
from evaluate import _split_by_user, evaluate_rec


def load_data():
    prompts = []
    with open(os.path.join(DATA_DIR, "prompts.csv"), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            row["prompt_id"] = int(row["prompt_id"])
            row["quality"] = float(row["quality"])
            prompts.append(row)
    users = []
    with open(os.path.join(DATA_DIR, "users.csv"), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            row["user_id"] = int(row["user_id"])
            row["activity"] = float(row["activity"])
            users.append(row)
    interactions = []
    with open(os.path.join(DATA_DIR, "interactions.csv"), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            row["user_id"] = int(row["user_id"])
            row["prompt_id"] = int(row["prompt_id"])
            row["rating"] = int(row["rating"])
            interactions.append(row)
    return prompts, users, interactions


def build_implicit_matrix(users, prompts, interactions, threshold=4):
    """评分 >= threshold 视为正反馈; 返回二值矩阵 (n_users, n_items)。"""
    n_users = len(users)
    n_items = len(prompts)
    R = np.zeros((n_users, n_items), dtype=np.float32)
    for r in interactions:
        if r["rating"] >= threshold:
            R[r["user_id"] - 1, r["prompt_id"] - 1] = 1.0
    return R


def save_model_artifacts(name, m):
    """把已训练模型的参数导出为 .npy, 供在线服务加载。"""
    if name == "Popularity":
        np.save(os.path.join(ART_DIR, "pop_vector.npy"), m.pop)
    elif name == "ContentBased":
        np.save(os.path.join(ART_DIR, "content_item_cos.npy"), m.item_cos)
        np.save(os.path.join(ART_DIR, "content_item_hot.npy"), m.item_hot)
    elif name == "UserCF":
        np.save(os.path.join(ART_DIR, "user_sim.npy"), m.user_sim)
    elif name == "ItemCF":
        np.save(os.path.join(ART_DIR, "item_sim.npy"), m.item_sim)
    elif name == "MatrixFactorization":
        np.save(os.path.join(ART_DIR, "mf_U.npy"), m.U)
        np.save(os.path.join(ART_DIR, "mf_V.npy"), m.V)
        np.save(os.path.join(ART_DIR, "mf_bu.npy"), m.bu)
        np.save(os.path.join(ART_DIR, "mf_bi.npy"), m.bi)
        np.save(os.path.join(ART_DIR, "mf_bg.npy"), np.array([m.bg]))
    elif name == "NCF":
        for k in ["pu", "qi", "pu_m", "qi_m", "W1", "b1", "W2", "b2", "W3", "b3", "Wg", "bg"]:
            np.save(os.path.join(ART_DIR, f"ncf_{k}.npy"), getattr(m, k))
    elif name == "Hybrid":
        np.save(os.path.join(ART_DIR, "hybrid_item_cos.npy"), m.content.item_cos)
        np.save(os.path.join(ART_DIR, "hybrid_item_sim.npy"), m.itemcf.item_sim)


def main():
    os.makedirs(ART_DIR, exist_ok=True)
    prompts, users, interactions = load_data()
    print(f"prompts={len(prompts)} users={len(users)} interactions={len(interactions)}")

    R = build_implicit_matrix(users, prompts, interactions, threshold=4)
    print(f"implicit positive ratings: {int(R.sum())} ({100*R.sum()/(R.shape[0]*R.shape[1]):.2f}% density)")

    tfidf, vocab, w2i = build_tfidf(prompts)
    tfidf = np.asarray(tfidf, dtype=np.float32)
    ctx = {"tfidf": tfidf, "R": R}
    print(f"tfidf shape={tfidf.shape}")

    n_users, n_items = R.shape
    train, test = _split_by_user(R, 0.2)
    # 完整 R 仅在切分时需要; 之后模型只用 train/test, 释放以降低内存峰值
    del R
    ctx.pop("R", None)
    seen = {u: set(np.where(train[u] > 0)[0].tolist()) for u in range(train.shape[0])}
    np.save(os.path.join(ART_DIR, "train_matrix.npy"), train)
    np.save(os.path.join(ART_DIR, "test_matrix.npy"), test)
    np.save(os.path.join(ART_DIR, "tfidf.npy"), tfidf)

    model_specs = [
        ("Popularity", lambda: Popularity(n_users, n_items)),
        ("ContentBased", lambda: ContentBased(n_users, n_items)),
        ("UserCF", lambda: UserCF(n_users, n_items)),
        ("ItemCF", lambda: ItemCF(n_users, n_items)),
        ("MatrixFactorization", lambda: MatrixFactorization(n_users, n_items, factors=32, epochs=30)),
        ("NCF", lambda: NCF(n_users, n_items, factors=32, hidden=128, epochs=40, batch_size=1024, lr=3e-3)),
        ("Hybrid", lambda: Hybrid(n_users, n_items, alpha=0.5)),
    ]

    t0 = time.time()
    results = {}
    # 逐模型: fit -> eval -> 导出参数 -> 释放, 控制内存峰值
    for name, factory in model_specs:
        m = factory()
        m.set_seen(seen)
        m.fit(train, ctx)
        results[name] = evaluate_rec(m, test, top_k_list=(5, 10, 20))
        save_model_artifacts(name, m)
        del m
        gc.collect()
        r = results[name][10]
        print(f"  {name:<22} NDCG@10={r['ndcg']:.4f}  Recall@10={r['recall']:.4f}  HitRate@10={r['hitrate']:.4f}")
    elapsed = time.time() - t0
    print(f"evaluation done in {elapsed:.1f}s")

    # ---------- 结果 JSON ----------
    summary = {}
    for name, res in results.items():
        summary[name] = {str(k): res[k] for k in res if not (isinstance(k, str) and k.startswith("_"))}
        summary[name]["_tested_users"] = res["_tested_users"]
    n_u, n_i = train.shape
    pos = int(train.sum() + test.sum())
    out = {
        "dataset": {"prompts": len(prompts), "users": len(users),
                    "interactions": len(interactions),
                    "positive_ratings": pos,
                    "density": float(pos / (n_u * n_i))},
        "models": summary,
        "top_k": [5, 10, 20],
        "elapsed_seconds": round(elapsed, 1),
    }
    with open(os.path.join(OUT_DIR, "results.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    # ---------- 选出最佳模型 (按 NDCG@10) ----------
    best_name = max(results, key=lambda n: results[n][10]["ndcg"])
    print(f"best model by NDCG@10: {best_name} ({results[best_name][10]['ndcg']:.4f})")

    # ---------- 导出服务端工件 ----------
    item_meta = build_item_meta(prompts)
    with open(os.path.join(ART_DIR, "item_meta.json"), "w", encoding="utf-8") as f:
        json.dump(item_meta, f, ensure_ascii=False)
    with open(os.path.join(ART_DIR, "vocab.json"), "w", encoding="utf-8") as f:
        json.dump(vocab, f, ensure_ascii=False)
    user_meta = {u["user_id"]: {"username": u["username"],
                                "preferred_categories": u["preferred_categories"].split("|"),
                                "preferred_model": u["preferred_model"],
                                "level": u["level"]} for u in users}
    with open(os.path.join(ART_DIR, "user_meta.json"), "w", encoding="utf-8") as f:
        json.dump(user_meta, f, ensure_ascii=False)

    np.save(os.path.join(ART_DIR, "best_model_name.npy"), np.array([best_name]))

    # 打印摘要表
    print("\n=== 模型性能比较 (NDCG@10 / Recall@10 / Precision@10 / HitRate@10 / MAP@10) ===")
    print(f"{'Model':<22}{'NDCG@10':>9}{'Recall@10':>10}{'Precision@10':>13}{'HitRate@10':>11}{'MAP@10':>9}")
    for name in summary:
        m = summary[name]["10"]
        print(f"{name:<22}{m['ndcg']:>9.4f}{m['recall']:>10.4f}{m['precision']:>13.4f}{m['hitrate']:>11.4f}{m['map']:>9.4f}")
    print(f"\nSaved results to {OUT_DIR}/results.json")
    print(f"Best model: {best_name}, artifacts in {ART_DIR}")


if __name__ == "__main__":
    main()
