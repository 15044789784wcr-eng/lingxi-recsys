# -*- coding: utf-8 -*-
"""Rebuild the first N demo users so that each covers one category (all 56),
with interactions drawn from that category's prompts. Keeps the remaining
users (id > N) and their interactions unchanged.
Run: python rebuild_demo_users.py ; then src/train.py ; restart service.
"""
import csv, io, os, random, sys
from datetime import datetime, timedelta
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

BASE = r"C:\Users\15044\Documents\deepseek-harness\default-workspace\lingxi-recsys"
DATA = os.path.join(BASE, "data")

random.seed(2024)
MODELS = ["ChatGPT", "Claude", "Gemini", "DeepSeek", "Kimi",
          "文心一言", "通义千问", "Grok", "Mistral", "豆包"]
LEVELS = ["新手", "进阶", "专家"]

def rand_ts():
    start = datetime(2024, 1, 1)
    end = datetime(2026, 12, 31)
    delta = end - start
    return (start + timedelta(seconds=random.randint(0, int(delta.total_seconds())))).strftime("%Y-%m-%d %H:%M:%S")

def main():
    # read prompts -> category -> prompt ids
    with open(os.path.join(DATA, "prompts.csv"), encoding="utf-8", newline="") as f:
        prompts = list(csv.DictReader(f))
    from collections import defaultdict
    cat_prompts = defaultdict(list)
    for p in prompts:
        cat_prompts[p["category"]].append(int(p["prompt_id"]))
    cats = sorted(cat_prompts.keys())
    n = len(cats)
    print("categories:", n)

    # new demo users: one per category
    new_users = []
    new_interactions = []
    for i, cat in enumerate(cats):
        uid = i + 1
        username = f"用户{i+1:02d}"
        model = MODELS[i % len(MODELS)]
        level = LEVELS[i % len(LEVELS)]
        activity = round(0.40 + 0.55 * random.random(), 3)
        new_users.append([uid, username, cat, model, level, activity])
        # interactions: 按领域规模取本领域条目, 留足未看条目; 其余跨领域(低分, view)
        pool = cat_prompts[cat]
        own_n = min(max(int(round(0.30 * len(pool))), 15), 40)
        own_n = min(own_n, len(pool) - 20)  # 至少留 20 个未看条目
        own_n = max(own_n, 1)
        own = random.sample(pool, own_n)
        for pid in own:
            rating = random.choice([4, 4, 5, 5, 4])
            new_interactions.append([uid, pid, rating, "use", rand_ts()])
        # a few across other categories (rating 1-3, view)
        others = [p["prompt_id"] for p in prompts if p["category"] != cat]
        for pid in random.sample(others, min(10, len(others))):
            rating = random.choice([1, 2, 3, 2])
            new_interactions.append([uid, pid, rating, "view", rand_ts()])

    # keep existing users with id > n
    with open(os.path.join(DATA, "users.csv"), encoding="utf-8", newline="") as f:
        users = list(csv.DictReader(f))
    keep_users = [u for u in users if int(u["user_id"]) > n]
    # keep interactions for users > n
    with open(os.path.join(DATA, "interactions.csv"), encoding="utf-8", newline="") as f:
        ints = list(csv.DictReader(f))
    keep_ints = [r for r in ints if int(r["user_id"]) > n]

    # write users.csv
    with open(os.path.join(DATA, "users.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["user_id", "username", "preferred_categories", "preferred_model", "level", "activity"])
        for row in new_users:
            w.writerow(row)
        for u in keep_users:
            w.writerow([u["user_id"], u["username"], u["preferred_categories"],
                        u["preferred_model"], u["level"], u["activity"]])
    # write interactions.csv
    with open(os.path.join(DATA, "interactions.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["user_id", "prompt_id", "rating", "action", "timestamp"])
        for row in new_interactions:
            w.writerow(row)
        for r in keep_ints:
            w.writerow([r["user_id"], r["prompt_id"], r["rating"], r["action"], r["timestamp"]])

    print(f"rebuilt {n} demo users (1..{n}), each one category; kept users > {n}")
    print(f"new interactions: {len(new_interactions)}, kept: {len(keep_ints)}")
    # show domains of first 12
    for u in new_users[:12]:
        print(f"  u{u[0]}: {u[2]}")

if __name__ == "__main__":
    main()
