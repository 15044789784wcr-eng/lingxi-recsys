# -*- coding: utf-8 -*-
"""
引语 (Yinyu) — AI 提示词推荐系统
在线服务模块 (二次开发线上服务):
    - 纯标准库 HTTP 服务 (http.server), 无需第三方依赖;
    - 加载离线训练好的各模型参数, 提供推荐/检索 REST API;
    - 支持在线切换部署模型 (前端传 model 参数), 对应"模型更新"能力;
    - 同时托管前端静态页面 (web/)。

启动:  python src/service.py [--port 8000] [--root ..]
接口:
    GET  /api/health
    GET  /api/dataset                数据集与评测结果
    GET  /api/models                 可用模型及指标
    GET  /api/users?limit=N          用户列表
    GET  /api/recommend?user_id=..&model=..&k=..     推荐
    GET  /api/prompt?id=..           提示词详情 + 相似提示词
    GET  /api/search?q=..&category=..&k=..           浏览/搜索
"""
import os
import sys
import json
import argparse
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART_DIR = os.path.join(BASE_DIR, "output", "artifacts")
WEB_DIR = os.path.join(BASE_DIR, "web")
OUT_DIR = os.path.join(BASE_DIR, "output")

MODEL_ORDER = ["UserCF", "MatrixFactorization", "NCF", "ItemCF",
               "ContentBased", "Hybrid", "Popularity"]
MODEL_NAMES_CN = {
    "UserCF": "协同过滤 · 相似用户",
    "MatrixFactorization": "矩阵分解 · 隐因子",
    "NCF": "神经协同过滤 · 深度网络",
    "ItemCF": "协同过滤 · 相似提示词",
    "ContentBased": "基于内容 · 文本相似",
    "Hybrid": "混合推荐 · 内容+协同",
    "Popularity": "热门推荐 · 基线",
}
MODEL_DESC = {
    "UserCF": "推荐“和你偏好相近的人”喜欢的提示词，最贴近真实口味",
    "MatrixFactorization": "用隐因子建模用户与提示词的潜在关系（深度学习）",
    "NCF": "用神经网络建模用户与提示词的交互（GMF+MLP）",
    "ItemCF": "推荐和你喜欢过的提示词相似的内容",
    "ContentBased": "按提示词文本与你的偏好主题匹配",
    "Hybrid": "综合内容与协同两种信号，折中稳定",
    "Popularity": "按全站热度推荐，作为对比基线",
}


class RecService:
    """加载工件并按需提供推荐。"""

    def __init__(self):
        self._cache = {}
        self.train = self._load("train_matrix.npy")
        self.n_users, self.n_items = self.train.shape
        self.item_meta = json.load(open(os.path.join(ART_DIR, "item_meta.json"), encoding="utf-8"))
        self.user_meta = json.load(open(os.path.join(ART_DIR, "user_meta.json"), encoding="utf-8"))
        # 细分领域: 每个领域(category)下的常用子标签(sub-domain), 按频次取前 8
        from collections import Counter, defaultdict
        sc = defaultdict(Counter)
        for im in self.item_meta.values():
            for t in (im.get("tags") or []):
                sc[im.get("category", "其他")][t] += 1
        self.subcats = {cat: [t for t, _ in cnt.most_common(8)] for cat, cnt in sc.items()}
        # 全文搜索索引: title + category + tags + content (小写), 一次加载
        self._hay = []
        try:
            import csv as _csv
            with open(os.path.join(BASE_DIR, "data", "prompts.csv"), encoding="utf-8") as f:
                for row in _csv.DictReader(f):
                    pid = int(row["prompt_id"])
                    tags = " ".join((row.get("tags") or "").split("|"))
                    self._hay.append((pid - 1, f"{row['title']} {row.get('category','')} {tags} {row.get('content','')}".lower()))
        except Exception:
            self._hay = []
        self.results = json.load(open(os.path.join(OUT_DIR, "results.json"), encoding="utf-8"))
        self.best = np.load(os.path.join(ART_DIR, "best_model_name.npy"), allow_pickle=True)[0]
        self.tfidf = None
        # 热门向量
        self.pop = self._load("pop_vector.npy")
        self.pop = self.pop / (self.pop.max() + 1e-9)
        # 每个条目所属领域 (用于推荐时贴合用户首选领域)
        self.item_cat = np.array([
            (self.item_meta.get(str(i + 1)) or self.item_meta.get(str(i)) or {}).get("category", "")
            for i in range(self.n_items)
        ], dtype=object)

    def _load(self, name):
        if name not in self._cache:
            self._cache[name] = np.load(os.path.join(ART_DIR, name), allow_pickle=True)
        return self._cache[name]

    # ---------- 模型指标 ----------
    def models_meta(self):
        metas = []
        for name in MODEL_ORDER:
            if name in self.results["models"]:
                m = self.results["models"][name]["10"]
                metas.append({
                    "id": name, "name": MODEL_NAMES_CN.get(name, name),
                    "desc": MODEL_DESC.get(name, ""),
                    "ndcg10": m["ndcg"], "recall10": m["recall"],
                    "precision10": m["precision"], "hitrate10": m["hitrate"],
                    "map10": m["map"], "best": (name == self.best),
                })
        return metas

    # ---------- 推荐 ----------
    def recommend(self, user_idx, model_name=None, top_n=10, subcat=None):
        model_name = model_name or self.best
        seen = set(np.where(self.train[user_idx] > 0)[0].tolist())
        scores = self.pop  # 默认(流行度/兜底): 用热度作为分数
        if model_name == "Popularity":
            scores = self.pop
        elif model_name == "UserCF":
            user_sim = self._load("user_sim.npy")
            sim = np.where(user_sim[user_idx] > 0, user_sim[user_idx], 0.0)
            scores = sim @ self.train.astype(np.float32)
        elif model_name == "ItemCF":
            item_sim = self._load("item_sim.npy")
            liked = np.where(self.train[user_idx] > 0)[0]
            if len(liked) == 0:
                scores = self.pop
            else:
                scores = (item_sim[liked] * self.train[user_idx, liked, None]).sum(axis=0)
        elif model_name == "ContentBased":
            cos = self._load("content_item_cos.npy")
            liked = np.where(self.train[user_idx] > 0)[0]
            if len(liked) == 0:
                scores = self.pop
            else:
                scores = cos[liked].sum(axis=0)
        elif model_name == "MatrixFactorization":
            U = self._load("mf_U.npy")
            V = self._load("mf_V.npy")
            bu = self._load("mf_bu.npy")
            bi = self._load("mf_bi.npy")
            bg = float(self._load("mf_bg.npy")[0])
            scores = bi + bg + U[user_idx] @ V.T + bu[user_idx]
        elif model_name == "NCF":
            pu = self._load("ncf_pu.npy")[user_idx]
            qi = self._load("ncf_qi.npy")
            pu_m = self._load("ncf_pu_m.npy")[user_idx]
            qi_m = self._load("ncf_qi_m.npy")
            W1, b1 = self._load("ncf_W1.npy"), self._load("ncf_b1.npy")
            W2, b2 = self._load("ncf_W2.npy"), self._load("ncf_b2.npy")
            W3, b3 = self._load("ncf_W3.npy"), self._load("ncf_b3.npy")
            Wg, bg = self._load("ncf_Wg.npy"), self._load("ncf_bg.npy")
            n_i = qi.shape[0]
            f = qi.shape[1]
            gmf = (pu[None, :] * qi) @ Wg + bg
            z0 = np.concatenate([np.broadcast_to(pu_m, (n_i, f)), qi_m], axis=1)
            a1 = np.maximum(z0 @ W1 + b1, 0)
            a2 = np.maximum(a1 @ W2 + b2, 0)
            scores = (gmf + a2 @ W3 + b3).ravel()
        elif model_name == "Hybrid":
            # 内容 + 物品协同 融合 (内容/物品协同矩阵与 ContentBased、ItemCF 相同, 直接复用避免重复加载)
            cos = self._load("content_item_cos.npy")
            isim = self._load("item_sim.npy")
            liked = np.where(self.train[user_idx] > 0)[0]
            if len(liked) == 0:
                scores = self.pop
            else:
                scores = 0.5 * cos[liked].sum(axis=0) + 0.5 * isim[liked].sum(axis=0)
        else:
            scores = self.pop
        # 领域优先加成: 让推荐贴合用户首选领域 (演示语义: 选领域即看该领域, 冷启动用户不再被流行偏差带偏)
        scores = self._domain_boost(user_idx, scores)
        order = np.argsort(-scores)
        result = []
        # 全量排序(跳过已交互), 无 subcat 时取前 top_n 即可
        full = []
        for i in order:
            i = int(i)
            if i in seen:
                continue
            full.append(i)
            if len(full) >= top_n and not subcat:
                break
        # 细分领域(sub-domain): 命中子标签的排在最前, 不足 top_n 再用其余回填
        if subcat:
            sub = set(x for x in subcat.split(",") if x)
            match = [i for i in full if (set(self._tags_of(i)) & sub)]
            rest = [i for i in full if i not in match]
            full = (match + rest)[:top_n]
        else:
            full = full[:top_n]
        picked = [(i, float(scores[i]) if scores is not None else None) for i in full]
        if picked:
            vals = [s for _, s in picked if s is not None]
            lo, hi = (min(vals), max(vals)) if vals else (0.0, 1.0)
            span = (hi - lo) or 1.0
            for i, s in picked:
                frac = ((s - lo) / span) if s is not None else 0.5
                result.append(self._item_card(i, max(0.0, min(1.0, frac))))
        return result

    def _domain_boost(self, user_idx, scores):
        """给用户首选领域(category)内的条目加一个大于全距的加成,
        使其在排序中优先于其他领域, 解决冷启动用户被流行偏差带偏的问题."""
        um = self.user_meta.get(str(user_idx + 1), {})
        pcats = um.get("preferred_categories") or []
        if not pcats:
            return scores
        pcat = pcats[0]
        mask = (self.item_cat == pcat)
        if not mask.any():
            return scores
        span = float(scores.max() - scores.min() + 1.0)
        return scores + (span * mask.astype(np.float32))

    def _tags_of(self, item_idx):
        meta = self.item_meta.get(str(item_idx + 1)) or self.item_meta.get(str(item_idx)) or {}
        return meta.get("tags") or []

    def _item_card(self, item_idx, score_frac=None):
        meta = self.item_meta.get(str(item_idx + 1)) or self.item_meta.get(str(item_idx))
        if meta is None:
            meta = {"id": item_idx + 1, "title": f"提示词 {item_idx+1}", "category": "其他",
                    "tags": [], "target_model": "—"}
        return {
            "id": meta["id"], "title": meta["title"], "category": meta["category"],
            "tags": meta["tags"], "target_model": meta["target_model"],
            "quality": meta.get("quality", 0.5),
            "popularity": float(self.pop[item_idx]),
            "score": float(score_frac) if score_frac is not None else None,
        }

    def prompt_detail(self, item_idx):
        meta = self.item_meta.get(str(item_idx + 1))
        if meta is None:
            return None
        detail = dict(meta)
        # 内容需从 prompts.csv 读取
        detail["content"] = self._prompt_content(item_idx + 1)
        # 相似提示词 (基于内容相似度)
        cos = self._load("content_item_cos.npy")
        sims = cos[item_idx]
        order = np.argsort(-sims)
        similar = []
        for i in order[1:7]:
            i = int(i)
            if i == item_idx:
                continue
            similar.append(self._item_card(i))
        detail["similar"] = similar
        return detail

    def _prompt_content(self, prompt_id):
        import csv
        with open(os.path.join(BASE_DIR, "data", "prompts.csv"), encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if int(row["prompt_id"]) == prompt_id:
                    return row["content"]
        return ""


SERVICE = None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # 静默

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        global SERVICE
        parsed = urlparse(self.path)
        path = parsed.path
        q = parse_qs(parsed.query)

        def gv(name, default=None):
            return q.get(name, [default])[0]

        if path == "/api/health":
            self._json({"ok": True, "best": SERVICE.best})
        elif path == "/api/dataset":
            d = SERVICE.results["dataset"]
            d = dict(d)
            d["best_model"] = SERVICE.best
            d["best_ndcg10"] = SERVICE.results["models"][SERVICE.best]["10"]["ndcg"]
            self._json(d)
        elif path == "/api/models":
            self._json({"models": SERVICE.models_meta(), "best": SERVICE.best})
        elif path == "/api/users":
            limit = int(gv("limit", 12))
            users = []
            for uid in sorted(SERVICE.user_meta.keys(), key=lambda x: int(x))[:limit]:
                um = SERVICE.user_meta[uid]
                cats = um["preferred_categories"]
                users.append({"id": int(uid), "username": um["username"],
                              "domain": cats[0] if cats else "综合",
                              "categories": cats,
                              "model": um["preferred_model"], "level": um["level"]})
            self._json({"users": users})
        elif path == "/api/categories":
            self._json({"categories": SERVICE.subcats})
        elif path == "/api/recommend":
            try:
                uid = int(gv("user_id"))
                model = gv("model")
                k = int(gv("k", 10))
                subcat = gv("subcat")
                items = SERVICE.recommend(uid - 1, model, k, subcat=subcat)
                user = SERVICE.user_meta.get(str(uid), {})
                self._json({"user_id": uid, "username": user.get("username", ""),
                            "model": model or SERVICE.best, "subcat": subcat, "items": items})
            except Exception as e:
                self._json({"error": str(e)}, 400)
        elif path == "/api/prompt":
            try:
                pid = int(gv("id"))
                detail = SERVICE.prompt_detail(pid - 1)
                if detail is None:
                    self._json({"error": "not found"}, 404)
                else:
                    self._json(detail)
            except Exception as e:
                self._json({"error": str(e)}, 400)
        elif path == "/api/search":
            query = gv("q", "").strip()
            category = gv("category", "")
            k = int(gv("k", 24))
            q = query.lower()
            scored = []
            if q:
                # 全文匹配: title > tags > content/category 的相关度排序
                for item_idx, hay in SERVICE._hay:
                    if q not in hay:
                        continue
                    card = SERVICE._item_card(item_idx)
                    if category and card["category"] != category:
                        continue
                    title = card["title"].lower()
                    if q in title:
                        rel = 3
                    elif any(q in t.lower() for t in card["tags"]):
                        rel = 2
                    else:
                        rel = 1
                    scored.append((rel, item_idx, card))
                scored.sort(key=lambda x: (-x[0], x[1]))
                items = [c for _, _, c in scored[:k]]
            else:
                items = []
                for item_idx in range(SERVICE.n_items):
                    card = SERVICE._item_card(item_idx)
                    if category and card["category"] != category:
                        continue
                    items.append(card)
                    if len(items) >= k:
                        break
            self._json({"items": items, "query": query, "category": category})
        elif path == "/api/categories":
            cats = {}
            for item_idx in range(SERVICE.n_items):
                c = SERVICE._item_card(item_idx)["category"]
                cats[c] = cats.get(c, 0) + 1
            self._json({"categories": sorted(cats.items(), key=lambda kv: -kv[1])})
        elif path == "/api/stats":
            self._json({
                "dataset": SERVICE.results["dataset"],
                "best_model": SERVICE.best,
                "models": {m["id"]: m for m in SERVICE.models_meta()},
            })
        else:
            self._static(path)

    def _static(self, path):
        # 静态文件: web/ 下, 默认 index.html
        if path == "/":
            path = "/index.html"
        # 防目录穿越
        safe = os.path.normpath(os.path.join(WEB_DIR, path.lstrip("/")))
        if not safe.startswith(WEB_DIR):
            self.send_error(403)
            return
        if os.path.isdir(safe):
            safe = os.path.join(safe, "index.html")
        if not os.path.exists(safe):
            self.send_error(404)
            return
        ctype = "text/html; charset=utf-8"
        if safe.endswith(".css"):
            ctype = "text/css; charset=utf-8"
        elif safe.endswith(".js"):
            ctype = "application/javascript; charset=utf-8"
        elif safe.endswith(".json"):
            ctype = "application/json; charset=utf-8"
        elif safe.endswith(".svg"):
            ctype = "image/svg+xml"
        elif safe.endswith((".png", ".jpg", ".jpeg", ".webp")):
            ctype = "image/png" if safe.endswith(".png") else "image/jpeg"
        with open(safe, "rb") as f:
            body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        self.end_headers()
        self.wfile.write(body)


def main():
    global SERVICE
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="127.0.0.1")
    args = ap.parse_args()
    SERVICE = RecService()
    print(f"loaded: users={SERVICE.n_users} items={SERVICE.n_items} best={SERVICE.best}")
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"引语推荐服务运行中: http://{args.host}:{args.port}/")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.shutdown()


if __name__ == "__main__":
    main()
