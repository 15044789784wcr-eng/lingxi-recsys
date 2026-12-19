# -*- coding: utf-8 -*-
"""
引语 (Yinyu) — AI 提示词推荐系统
离线评测模块: 隐式反馈设定, 按用户 80/20 切分, 计算 Top-K 排序指标。

指标:
    Precision@K  精确率
    Recall@K     召回率
    NDCG@K       归一化折损累计增益
    HitRate@K    命中率 (每用户至少命中一个)
    MAP@K        平均精度均值
"""
import numpy as np


def _split_by_user(R, test_ratio=0.2, seed=2024):
    """按用户切分正反馈(评分>=4 视为正反馈, 由外部传入二值矩阵)。返回 (train, test)。"""
    rng = np.random.default_rng(seed)
    train = np.zeros_like(R)
    test = np.zeros_like(R)
    n_users = R.shape[0]
    for u in range(n_users):
        pos = np.where(R[u] > 0)[0]
        if len(pos) == 0:
            continue
        k = max(1, int(round(len(pos) * test_ratio)))
        test_items = rng.choice(pos, size=min(k, len(pos)), replace=False)
        train[u, pos] = 1
        train[u, test_items] = 0
        test[u, test_items] = 1
    return train, test


def dcg_at_k(relevant, k):
    """relevant: 排序后位置上的相关标签(0/1)列表。"""
    if len(relevant) == 0:
        return 0.0
    return sum(rel / np.log2(idx + 2) for idx, rel in enumerate(relevant[:k]))


def evaluate_rec(model, test, top_k_list=(5, 10, 20), exclude_seen_mask=None):
    """对测试用户评估模型, 返回 {k: {metric: value}} 与逐用户命中率统计。"""
    n_users = test.shape[0]
    k_list = list(top_k_list)
    metrics = {k: {"precision": [], "recall": [], "ndcg": [], "hit": [], "ap": []}
               for k in k_list}
    tested = 0
    for u in range(n_users):
        pos = np.where(test[u] > 0)[0]
        if len(pos) == 0:
            continue
        tested += 1
        n_pos = len(pos)
        rec_items = model.recommend(u, top_n=max(k_list), exclude_seen=True)
        rec_pos = {i for i, _ in rec_items}
        # 排序后位置 -> 相关标签
        for k in k_list:
            top = rec_items[:k]
            rel = [1 if i in pos else 0 for i, _ in top]
            tp = sum(rel)
            metrics[k]["precision"].append(tp / k)
            metrics[k]["recall"].append(tp / n_pos)
            metrics[k]["ndcg"].append(dcg_at_k(rel, k) / dcg_at_k([1] * min(n_pos, k), k))
            metrics[k]["hit"].append(1 if tp > 0 else 0)
            # AP
            hits = 0
            ap = 0.0
            for idx, r in enumerate(rel, start=1):
                if r:
                    hits += 1
                    ap += hits / idx
            metrics[k]["ap"].append(ap / min(n_pos, k))
    result = {}
    for k in k_list:
        result[k] = {
            "precision": float(np.mean(metrics[k]["precision"])) if tested else 0.0,
            "recall": float(np.mean(metrics[k]["recall"])) if tested else 0.0,
            "ndcg": float(np.mean(metrics[k]["ndcg"])) if tested else 0.0,
            "hitrate": float(np.mean(metrics[k]["hit"])) if tested else 0.0,
            "map": float(np.mean(metrics[k]["ap"])) if tested else 0.0,
        }
    result["_tested_users"] = tested
    return result


def evaluate_all(models, R, test_ratio=0.2, top_k_list=(5, 10, 20), ctx=None):
    """对多个模型统一切分并评测。models: list[(name, model)]。"""
    train, test = _split_by_user(R, test_ratio)
    # seen_mask: 训练集中出现过的物品 (推荐时排除)
    seen = {u: set(np.where(train[u] > 0)[0].tolist()) for u in range(train.shape[0])}
    results = {}
    for name, model in models:
        model.set_seen(seen)
        model.fit(train, ctx or {})
        results[name] = evaluate_rec(model, test, top_k_list)
    return results, train, test


if __name__ == "__main__":
    pass
