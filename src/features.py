# -*- coding: utf-8 -*-
"""
引语 (Yinyu) — AI 提示词推荐系统
特征工程: 把提示词文本转为 TF-IDF 向量 (纯 numpy, 不依赖 sklearn)。

分词说明: 中文按字符二元组(bigram) + 类别/标签/模型作为强特征, 英文按词。
提示词标题与标签权重更高, 正文权重较低, 以突出语义主题。
"""
import re
import math
import numpy as np
from collections import Counter


def _tokenize(text):
    """简单分词: 中文 bigram + 英文单词 + 数字串。"""
    tokens = []
    text = text.lower()
    # 英文单词
    for w in re.findall(r"[a-z][a-z0-9_\-]{1,}", text):
        if w not in ("the", "and", "for", "with", "you", "your", "this", "that"):
            tokens.append(w)
    # 中文 bigram
    zh = re.findall(r"[\u4e00-\u9fff]+", text)
    for seg in zh:
        if len(seg) == 1:
            tokens.append(seg)
        for i in range(len(seg) - 1):
            tokens.append(seg[i:i + 2])
    return tokens


def build_tfidf(prompts, vocab_size=6000):
    """prompts: list[dict] 含 title/category/tags/content/target_model。
    返回 (tfidf_matrix, vocab, terms) —— (n_items, vocab_size) L2 归一化。
    """
    doc_tokens = []
    for p in prompts:
        tokens = []
        # 标题与标签、类别、模型: 高权重
        tokens += _tokenize(p["title"]) * 3
        for tag in p["tags"].split("|"):
            tokens += _tokenize(tag) * 4
        tokens += _tokenize(p["category"]) * 5
        tokens += _tokenize(p["target_model"]) * 2
        # 正文: 低权重
        tokens += _tokenize(p["content"])
        doc_tokens.append(Counter(tokens))

    # 构建词表 (按文档频率排序, 截取 vocab_size)
    df = Counter()
    for c in doc_tokens:
        for w in c:
            df[w] += 1
    n_doc = len(doc_tokens)
    # 过滤过于普遍/稀有的词
    candidates = [(w, d) for w, d in df.items() if 2 <= d <= n_doc * 0.6]
    candidates.sort(key=lambda kv: (-kv[1], kv[0]))
    vocab = [w for w, _ in candidates[:vocab_size]]
    w2i = {w: i for i, w in enumerate(vocab)}
    # idf
    idf = {w: math.log((n_doc + 1) / (df[w] + 0.5)) + 1 for w in vocab}

    mat = np.zeros((n_doc, len(vocab)), dtype=np.float32)
    for di, c in enumerate(doc_tokens):
        for w, cnt in c.items():
            if w in w2i:
                mat[di, w2i[w]] += cnt * idf[w]
    # L2 归一化
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms[norms < 1e-9] = 1.0
    mat = mat / norms
    return mat, vocab, w2i


def build_item_meta(prompts):
    """提示词元数据字典, 供服务层/前端使用。"""
    meta = {}
    for p in prompts:
        meta[p["prompt_id"]] = {
            "id": p["prompt_id"],
            "title": p["title"],
            "category": p["category"],
            "tags": p["tags"].split("|"),
            "target_model": p["target_model"],
            "quality": p["quality"],
        }
    return meta
