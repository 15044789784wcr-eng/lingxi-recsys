# -*- coding: utf-8 -*-
"""
引语 (Yinyu) — AI 提示词推荐系统
模型层: 实现一组可比较的推荐算法, 用于「各类模型性能比较研究」。

实现的模型:
  1. Popularity      —— 热门/流行度基线
  2. ContentBased    —— 基于内容(提示词文本 TF-IDF + 余弦相似度)
  3. UserCF          —— 基于用户的协同过滤
  4. ItemCF          —— 基于物品的协同过滤
  5. MatrixFactorization —— 隐因子/矩阵分解(二元隐式反馈 + SGD)
  6. NCF             —— 神经协同过滤(嵌入 + MLP, 纯 numpy 实现)
  7. Hybrid          —— 内容 + 协同 加权混合

统一接口:
    fit(R, train_ctx) 训练
    recommend(user_idx, top_n, exclude_seen=True) -> [(item_idx, score)]
"""
import math
import random
import numpy as np

random.seed(2024)
np.random.seed(2024)


# ---------------------------------------------------------------- 工具
def l2_normalize(mat, eps=1e-9):
    """按行 L2 归一化 (float32, 低内存)。"""
    mat = np.asarray(mat, dtype=np.float32)
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms[norms < eps] = 1.0
    return mat / norms


def cosine_sim_rows(mat):
    """行向量两两余弦相似度(已 L2 归一化则直接为内积), float32。"""
    m = l2_normalize(mat)
    return m @ m.T


def softmax(x):
    e = np.exp(x - np.max(x, axis=-1, keepdims=True))
    return e / np.sum(e, axis=-1, keepdims=True)


class BaseRec:
    name = "Base"

    def __init__(self, n_users, n_items):
        self.n_users = n_users
        self.n_items = n_items

    def fit(self, R, ctx):
        raise NotImplementedError

    def recommend(self, user_idx, top_n=10, exclude_seen=True):
        raise NotImplementedError


# ---------------------------------------------------------------- 1 流行度
class Popularity(BaseRec):
    """按物品被正反馈的次数(热度)排序的基线模型。"""
    name = "流行度基线"

    def fit(self, R, ctx):
        self.pop = np.asarray(R.sum(axis=0), dtype=np.float64)
        self.pop = self.pop / (self.pop.max() + 1e-9)

    def recommend(self, user_idx, top_n=10, exclude_seen=True):
        order = np.argsort(-self.pop)
        if exclude_seen:
            order = np.asarray([i for i in order if self.seen_mask is None or i not in self.seen_mask[user_idx]])
        return [(int(i), float(self.pop[i])) for i in order[:top_n]]

    def set_seen(self, seen_mask):
        self.seen_mask = seen_mask


# ---------------------------------------------------------------- 2 内容
class ContentBased(BaseRec):
    """基于内容: 用提示词文本(TF-IDF)表达物品, 按用户正反馈物品的加权质心召回相似物品。"""
    name = "基于内容"

    def fit(self, R, ctx):
        self.R = R
        self.tfidf = ctx["tfidf"]  # (n_items, vocab)
        self.item_cos = cosine_sim_rows(self.tfidf)
        # 各物品的正反馈用户数, 用于物品先验(避免全零质心)
        self.item_hot = np.asarray(R.sum(axis=0), dtype=np.float64)

    def recommend(self, user_idx, top_n=10, exclude_seen=True):
        pos = np.where(self.R[user_idx] > 0)[0]
        if len(pos) == 0:
            # 冷启动: 回退到全局平均内容中心
            center = self.tfidf.mean(axis=0)
        else:
            w = self.R[user_idx, pos].astype(np.float64)
            center = (self.tfidf[pos] * w[:, None]).sum(axis=0) / (w.sum() + 1e-9)
        scores = self.tfidf @ (center / (np.linalg.norm(center) + 1e-9))
        order = np.argsort(-scores)
        if exclude_seen:
            order = np.asarray([i for i in order if i not in self.seen_mask[user_idx]])
        return [(int(i), float(scores[i])) for i in order[:top_n]]

    def set_seen(self, seen_mask):
        self.seen_mask = seen_mask


# ---------------------------------------------------------------- 3 用户协同
class UserCF(BaseRec):
    """基于用户的协同过滤(余弦相似度)。"""
    name = "UserCF 用户协同"

    def fit(self, R, ctx):
        self.R = R
        self.user_sim = cosine_sim_rows(R.astype(np.float64))
        np.fill_diagonal(self.user_sim, 0.0)

    def recommend(self, user_idx, top_n=10, exclude_seen=True):
        sim = self.user_sim[user_idx]
        # 只保留正相似邻居
        sim = np.where(sim > 0, sim, 0.0)
        scores = sim @ self.R.astype(np.float64)
        order = np.argsort(-scores)
        if exclude_seen:
            order = np.asarray([i for i in order if i not in self.seen_mask[user_idx]])
        return [(int(i), float(scores[i])) for i in order[:top_n]]

    def set_seen(self, seen_mask):
        self.seen_mask = seen_mask


# ---------------------------------------------------------------- 4 物品协同
class ItemCF(BaseRec):
    """基于物品的协同过滤(调整后余弦相似度)。"""
    name = "ItemCF 物品协同"

    def fit(self, R, ctx):
        self.R = R
        Rt = R.astype(np.float64).T
        self.item_sim = cosine_sim_rows(Rt)
        np.fill_diagonal(self.item_sim, 0.0)

    def recommend(self, user_idx, top_n=10, exclude_seen=True):
        liked = np.where(self.R[user_idx] > 0)[0]
        if len(liked) == 0:
            return []
        sims = self.item_sim[liked]  # (n_liked, n_items)
        w = self.R[user_idx, liked].astype(np.float64)
        scores = (sims * w[:, None]).sum(axis=0)
        order = np.argsort(-scores)
        if exclude_seen:
            order = np.asarray([i for i in order if i not in self.seen_mask[user_idx]])
        return [(int(i), float(scores[i])) for i in order[:top_n]]

    def set_seen(self, seen_mask):
        self.seen_mask = seen_mask


# ---------------------------------------------------------------- 5 矩阵分解
class MatrixFactorization(BaseRec):
    """隐因子/矩阵分解模型 (Logistic MF): score = bu_u + bi_i + <U_u, V_i>。

    采用二元交叉熵损失 + 负采样 + Adam 优化, 是隐式反馈下最经典的隐因子模型。
    """
    name = "矩阵分解"

    def __init__(self, n_users, n_items, factors=32, lr=3e-3, reg=1e-5, epochs=30,
                 neg_ratio=3, batch_size=1024, seed=2024):
        super().__init__(n_users, n_items)
        self.factors = factors
        self.lr = lr
        self.reg = reg
        self.epochs = epochs
        self.neg_ratio = neg_ratio
        self.batch_size = batch_size
        self.rng = np.random.default_rng(seed)

    def fit(self, R, ctx):
        self.R = R
        n_u, n_i = self.R.shape
        scale = 0.05
        self.U = self.rng.normal(0, scale, (n_u, self.factors)).astype(np.float32)
        self.V = self.rng.normal(0, scale, (n_i, self.factors)).astype(np.float32)
        self.bu = np.zeros(n_u, dtype=np.float32)
        self.bi = np.zeros(n_i, dtype=np.float32)
        self.bg = np.float32(0.0)
        rows, cols = np.nonzero(self.R)
        pos_pairs = list(zip(rows.tolist(), cols.tolist()))
        n_pos = len(pos_pairs)
        adam = {k: [np.zeros_like(getattr(self, k)), np.zeros_like(getattr(self, k))]
                for k in ["U", "V", "bu", "bi", "bg"]}
        b1, b2, eps = 0.9, 0.999, 1e-8
        t = 0
        for ep in range(self.epochs):
            random.shuffle(pos_pairs)
            for start in range(0, n_pos, self.batch_size):
                batch = pos_pairs[start:start + self.batch_size]
                neg = [(random.randrange(n_u), random.randrange(n_i)) for _ in range(len(batch) * self.neg_ratio)]
                pairs = batch + neg
                labels = np.array([1.0] * len(batch) + [0.0] * len(neg), dtype=np.float32).reshape(-1, 1)
                us = np.array([p[0] for p in pairs])
                is_ = np.array([p[1] for p in pairs])
                pred = self.bu[us, None] + self.bi[is_, None] + self.bg + \
                       np.einsum('nk,nk->n', self.U[us], self.V[is_])[:, None]
                sig = 1.0 / (1.0 + np.exp(-pred))
                dlogit = (sig - labels) / len(pairs)
                dU = dlogit * self.V[is_]
                dV = dlogit * self.U[us]
                dbu = dlogit.sum(axis=0)
                dbi = dlogit.sum(axis=0)
                dbg = dlogit.sum()
                gU = np.zeros((n_u, self.factors), dtype=np.float32)
                gV = np.zeros((n_i, self.factors), dtype=np.float32)
                gbu = np.zeros(n_u, dtype=np.float32)
                gbi = np.zeros(n_i, dtype=np.float32)
                np.add.at(gU, us, dU)
                np.add.at(gV, is_, dV)
                np.add.at(gbu, us, dbu)
                np.add.at(gbi, is_, dbi)
                gU += self.reg * self.U
                gV += self.reg * self.V
                t += 1
                for key, g_arr in [("U", gU), ("V", gV), ("bu", gbu), ("bi", gbi), ("bg", np.array([dbg], dtype=np.float32))]:
                    m, v = adam[key]
                    m = b1 * m + (1 - b1) * g_arr
                    v = b2 * v + (1 - b2) * (g_arr ** 2)
                    mhat = m / (1 - b1 ** t)
                    vhat = v / (1 - b2 ** t)
                    update = self.lr * mhat / (np.sqrt(vhat) + eps)
                    if key == "bg":
                        self.bg = (self.bg - update).astype(np.float32)
                    else:
                        setattr(self, key, getattr(self, key) - update)
                    adam[key] = [m, v]
        return self

    def recommend(self, user_idx, top_n=10, exclude_seen=True):
        scores = self.bi + self.bg + self.U[user_idx] @ self.V.T + self.bu[user_idx]
        order = np.argsort(-scores)
        if exclude_seen:
            order = np.asarray([i for i in order if i not in self.seen_mask[user_idx]])
        return [(int(i), float(scores[i])) for i in order[:top_n]]

    def set_seen(self, seen_mask):
        self.seen_mask = seen_mask


# ---------------------------------------------------------------- 6 NCF
class NCF(BaseRec):
    """神经协同过滤 (He et al., 2017) 的 GMF+MLP 混合, 纯 numpy 前向/反向实现。"""
    name = "NCF 神经协同"

    def __init__(self, n_users, n_items, factors=24, hidden=64, lr=1e-3, epochs=12,
                 batch_size=1024, neg_ratio=4, seed=2024):
        super().__init__(n_users, n_items)
        self.factors = factors
        self.hidden = hidden
        self.lr = lr
        self.epochs = epochs
        self.batch_size = batch_size
        self.neg_ratio = neg_ratio
        self.rng = np.random.default_rng(seed)

    def _init_weights(self):
        # 用户/物品嵌入 (GMF 与 MLP 各一套)
        scale = 0.05
        self.pu = self.rng.normal(0, scale, (self.n_users, self.factors)).astype(np.float32)
        self.qi = self.rng.normal(0, scale, (self.n_items, self.factors)).astype(np.float32)
        self.pu_m = self.rng.normal(0, scale, (self.n_users, self.factors)).astype(np.float32)
        self.qi_m = self.rng.normal(0, scale, (self.n_items, self.factors)).astype(np.float32)
        # MLP 权重
        in_dim = self.factors * 2
        self.W1 = self.rng.normal(0, 0.08, (in_dim, self.hidden)).astype(np.float32)
        self.b1 = np.zeros(self.hidden, dtype=np.float32)
        self.W2 = self.rng.normal(0, 0.08, (self.hidden, self.hidden // 2)).astype(np.float32)
        self.b2 = np.zeros(self.hidden // 2, dtype=np.float32)
        self.W3 = self.rng.normal(0, 0.08, (self.hidden // 2, 1)).astype(np.float32)
        self.b3 = np.zeros(1, dtype=np.float32)
        self.Wg = self.rng.normal(0, 0.08, (self.factors, 1)).astype(np.float32)
        self.bg = np.zeros(1, dtype=np.float32)

    def _forward(self, u_idx, i_idx):
        """前向传播, 返回各层中间量用于反向。"""
        u, i = u_idx, i_idx
        # GMF
        p = self.pu[u] * self.qi[i]                      # (n, factors)
        gmf = p @ self.Wg + self.bg                      # (n, 1)
        # MLP
        z0 = np.concatenate([self.pu_m[u], self.qi_m[i]], axis=1)  # (n, 2f)
        a1 = np.maximum(z0 @ self.W1 + self.b1, 0)       # ReLU
        a2 = np.maximum(a1 @ self.W2 + self.b2, 0)       # ReLU
        mlp = a2 @ self.W3 + self.b3                     # (n, 1)
        logit = gmf + mlp
        return {"u": u, "i": i, "p": p, "z0": z0, "a1": a1, "a2": a2,
                "gmf": gmf, "mlp": mlp, "logit": logit}

    def fit(self, R, ctx):
        self.R = R
        self._init_weights()
        rows, cols = np.nonzero(self.R)
        pos_pairs = list(zip(rows.tolist(), cols.tolist()))
        n_pos = len(pos_pairs)
        n_u, n_i = self.R.shape
        # Adam 状态
        adam = {}
        for key in ["pu", "qi", "pu_m", "qi_m", "W1", "b1", "W2", "b2", "W3", "b3", "Wg", "bg"]:
            adam[key] = [np.zeros_like(getattr(self, key)), np.zeros_like(getattr(self, key))]
        b1 = 0.9
        b2 = 0.999
        eps = 1e-8
        t = 0
        for ep in range(self.epochs):
            random.shuffle(pos_pairs)
            for start in range(0, n_pos, self.batch_size):
                batch = pos_pairs[start:start + self.batch_size]
                nb = len(batch) * self.neg_ratio
                neg = [(random.randrange(n_u), random.randrange(n_i)) for _ in range(nb)]
                pairs = batch + neg
                labels = np.array([1.0] * len(batch) + [0.0] * len(neg), dtype=np.float64).reshape(-1, 1)
                u_idx = np.array([p[0] for p in pairs])
                i_idx = np.array([p[1] for p in pairs])
                fw = self._forward(u_idx, i_idx)
                # BCE 梯度 dL/dlogit
                sig = 1.0 / (1.0 + np.exp(-fw["logit"]))
                dlogit = (sig - labels) / len(pairs)      # (n, 1)
                dg = dlogit
                dmlp = dlogit
                # GMF 回传
                dWg = fw["p"].T @ dg
                dbg = dg.sum(axis=0)
                dp = dg @ self.Wg.T
                # GMF: p = pu ⊙ qi, 故 d(p)/d(pu)=qi, d(p)/d(qi)=pu
                dpu = dp * self.qi[i_idx]
                dqi = dp * self.pu[u_idx]
                # MLP 回传
                dW3 = fw["a2"].T @ dmlp
                db3 = dmlp.sum(axis=0)
                da2 = dmlp @ self.W3.T
                da2 = np.where(fw["a2"] > 0, da2, 0)
                dW2 = fw["a1"].T @ da2
                db2 = da2.sum(axis=0)
                da1 = da2 @ self.W2.T
                da1 = np.where(fw["a1"] > 0, da1, 0)
                dW1 = fw["z0"].T @ da1
                db1 = da1.sum(axis=0)
                dz0 = da1 @ self.W1.T
                dpu_m, dqi_m = dz0[:, :self.factors], dz0[:, self.factors:]
                # 嵌入梯度聚合
                g_pu = np.zeros((len(pairs), self.factors))
                g_qi = np.zeros((len(pairs), self.factors))
                g_pu += dpu
                g_qi += dqi
                # 更新
                grads = {
                    "pu": (u_idx, g_pu), "qi": (i_idx, g_qi),
                    "pu_m": (u_idx, dpu_m), "qi_m": (i_idx, dqi_m),
                    "W1": (None, dW1), "b1": (None, db1), "W2": (None, dW2), "b2": (None, db2),
                    "W3": (None, dW3), "b3": (None, db3), "Wg": (None, dWg), "bg": (None, dbg),
                }
                t += 1
                for key, (idx, g) in grads.items():
                    if idx is None:
                        g_arr = g
                    else:
                        g_arr = np.zeros_like(getattr(self, key))
                        np.add.at(g_arr, idx, g)
                    m, v = adam[key]
                    m = b1 * m + (1 - b1) * g_arr
                    v = b2 * v + (1 - b2) * (g_arr ** 2)
                    mhat = m / (1 - b1 ** t)
                    vhat = v / (1 - b2 ** t)
                    update = self.lr * mhat / (np.sqrt(vhat) + eps)
                    if idx is None:
                        setattr(self, key, getattr(self, key) - update)
                    else:
                        arr = getattr(self, key)
                        arr[idx] -= update[idx]
                    adam[key] = [m, v]
        return self

    def recommend(self, user_idx, top_n=10, exclude_seen=True):
        # 完整 NCF 打分 = GMF + MLP (对所有物品向量化)
        n_i = self.qi.shape[0]
        pu = self.pu[user_idx]
        pu_m = self.pu_m[user_idx]
        # GMF
        gmf = (pu[None, :] * self.qi) @ self.Wg + self.bg       # (n_i, 1)
        # MLP (广播 user 嵌入)
        z0 = np.concatenate([np.broadcast_to(pu_m, (n_i, self.factors)), self.qi_m], axis=1)
        a1 = np.maximum(z0 @ self.W1 + self.b1, 0)
        a2 = np.maximum(a1 @ self.W2 + self.b2, 0)
        mlp = a2 @ self.W3 + self.b3                              # (n_i, 1)
        scores = (gmf + mlp).ravel()
        order = np.argsort(-scores)
        if exclude_seen:
            order = np.asarray([i for i in order if i not in self.seen_mask[user_idx]])
        return [(int(i), float(scores[i])) for i in order[:top_n]]

    def set_seen(self, seen_mask):
        self.seen_mask = seen_mask


# ---------------------------------------------------------------- 7 混合
class Hybrid(BaseRec):
    """混合推荐: 内容(基于内容) + 物品协同 的加权融合, 权重可调。"""
    name = "混合推荐"

    def __init__(self, n_users, n_items, alpha=0.5):
        super().__init__(n_users, n_items)
        self.alpha = alpha  # 内容权重; (1-alpha) 为协同权重

    def fit(self, R, ctx):
        self.R = R
        self.content = ContentBased(self.n_users, self.n_items)
        self.content.set_seen(self.seen_mask)
        self.content.fit(R, ctx)
        self.itemcf = ItemCF(self.n_users, self.n_items)
        self.itemcf.set_seen(self.seen_mask)
        self.itemcf.fit(R, ctx)

    def recommend(self, user_idx, top_n=10, exclude_seen=True):
        a = self.content.recommend(user_idx, top_n * 4, exclude_seen)
        b = self.itemcf.recommend(user_idx, top_n * 4, exclude_seen)
        score = {}
        for i, s in a:
            score[i] = score.get(i, 0) + self.alpha * s
        for i, s in b:
            score[i] = score.get(i, 0) + (1 - self.alpha) * s
        ranked = sorted(score.items(), key=lambda kv: -kv[1])
        return [(int(i), float(s)) for i, s in ranked[:top_n]]

    def set_seen(self, seen_mask):
        self.seen_mask = seen_mask
