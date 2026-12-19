# -*- coding: utf-8 -*-
"""
引语 (Yinyu) — AI 提示词推荐系统
数据生成模块：构造"提示词(Items) — 用户(Users) — 交互(Interactions)"数据集。

领域: 提示词(Prompt)推荐 —— 面向大语言模型提示词这一新领域。
生成思路:
  1. 提示词带有类别/标签/目标模型等丰富内容特征;
  2. 用户具有类别偏好、模型偏好、活跃度;
  3. 交互评分由「用户-类别亲和度 × 提示词质量 × 模型匹配 × 噪声」决定,
     从而在数据中埋入真实可学习的偏好结构, 供协同过滤/内容/深度模型学习。
"""
import os
import csv
import math
import random
from datetime import datetime, timedelta

SEED = 2024
random.seed(SEED)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")

# ---------------------------------------------------------------- 类别与标签
CATEGORIES = {
    "写作创作":  ["小说", "文案", "诗歌", "剧本", "故事", "散文", "改写"],
    "编程开发":  ["Python", "C语言", "C++", "Java", "Go", "前端", "后端", "算法", "调试", "架构", "数据库", "测试"],
    "数据分析":  ["SQL", "Excel", "可视化", "报表", "统计", "挖掘", "清洗"],
    "市场营销":  ["文案", "投放", "用户增长", "SEO", "活动", "品牌", "社群"],
    "教育培训":  ["教案", "出题", "辅导", "课件", "学习计划", "知识梳理", "评语"],
    "翻译润色":  ["中英", "润色", "校对", "本地化", "术语", "摘要"],
    "办公效率":  ["邮件", "会议", "周报", "简历", "PPT", "公文", "通知"],
    "影视娱乐":  ["短视频", "脚本", "分镜", "创意", "解说", "剧情"],
    "生活助手":  ["菜谱", "健身", "旅行", "情感", "购物", "育儿", "健康"],
    "学术研究":  ["论文", "文献", "开题", "综述", "实验", "基金", "期刊"],
    "游戏开发":  ["关卡", "数值", "剧情", "UI", "音效", "渲染", "优化"],
    "艺术设计":  ["海报", "LOGO", "插画", "配色", "排版", "3D", "手绘"],
    "音乐创作":  ["作曲", "作词", "编曲", "混音", "和声", "歌词"],
    "电商运营":  ["详情页", "直播", "选品", "客服", "店铺", "转化", "复盘"],
    "法律合规":  ["合同", "审查", "合规", "劳动法", "知产", "纠纷"],
    "金融投资":  ["财报", "估值", "风控", "理财", "行业分析", "量化"],
}

# 编程开发类目下的具体语言 (扩容: 让 C/C++/Java/Go 也能被搜到)
LANGS = ["Python", "C语言", "C++", "Java", "Go"]
LANG_WEIGHTS = [0.40, 0.15, 0.15, 0.20, 0.10]

MODELS = ["ChatGPT", "Claude", "Gemini", "DeepSeek", "Kimi", "文心一言", "通义千问", "Grok", "Mistral", "豆包"]
LEVELS = ["新手", "进阶", "专家"]

# 每个类别的提示词标题/内容模板 (主题词用于合成有意义的提示词文本)
THEME_WORDS = {
    "写作创作": ["都市情感", "科幻末世", "古风仙侠", "悬疑推理", "青春成长", "职场商战", "乡土文学", "奇幻冒险"],
    "编程开发": ["接口封装", "并发任务", "数据爬虫", "单元测试", "性能调优", "容器部署", "消息队列", "权限校验"],
    "数据分析": ["销售漏斗", "用户画像", "留存分析", "A/B实验", "异常检测", "趋势预测", "归因分析"],
    "市场营销": ["新品上市", "私域运营", "内容种草", "直播带货", "事件营销", "口碑传播", "会员体系"],
    "教育培训": ["古诗词", "函数专题", "英语语法", "物理实验", "编程入门", "作文批改", "历史脉络"],
    "翻译润色": ["商务合同", "学术论文", "产品手册", "影视字幕", "法律文书", "医学术语"],
    "办公效率": ["项目复盘", "季度总结", "会议纪要", "招聘JD", "排期计划", "制度规范"],
    "影视娱乐": ["美食探店", "旅行vlog", "产品开箱", "剧情解说", "知识科普", "情感剧场"],
    "生活助手": ["减脂餐", "晨间瑜伽", "亲子出游", "收纳整理", "情绪疏导", "租房攻略"],
    "学术研究": ["深度学习", "推荐系统", "大语言模型", "知识图谱", "因果推断", "强化学习", "图神经网络"],
    "游戏开发": ["开放世界", "Roguelike", "塔防", "卡牌对战", "横版动作", "解谜"],
    "艺术设计": ["极简主义", "国潮", "赛博朋克", "波普", "侘寂", "孟菲斯"],
    "音乐创作": ["国风", "R&B", "电子", "摇滚", "民谣", "爵士"],
    "电商运营": ["新品上架", "大促活动", "会员日", "清仓", "私域", "直播场"],
    "法律合规": ["劳动合同", "股权协议", "数据合规", "商标注册", "房屋租赁", "竞业限制"],
    "金融投资": ["消费电子", "新能源", "医药生物", "银行", "半导体", "消费"],
}

# 类别-标签 权重 (用于生成提示词的标签集合)
def _pick_tags(cat, lang=None):
    pool = CATEGORIES[cat]
    if lang:
        # 编程开发: 语言标签必带, 其他标签只从非语言项里选 (避免一条提示词横跨多种语言)
        others = [x for x in pool if x not in LANGS]
        n = random.randint(1, 2)
        return [lang] + random.sample(others, min(n, len(others)))
    n = random.randint(1, 3)
    return random.sample(pool, min(n, len(pool)))


def _make_title(cat, theme, lang=None):
    """按类别生成一个有含义的提示词标题。"""
    t = {
        "写作创作": ["{t}小说大纲生成", "用AI写一段{t}的桥段", "{t}人物小传设定", "为{t}设计冲突情节"],
        "编程开发": ["{t}的{lang}实现", "用{lang}编写{t}的单元测试", "{t}代码评审清单", "生成{t}的{lang}API设计"],
        "数据分析": ["{t}分析思路设计", "用SQL实现{t}指标", "{t}可视化图表建议", "{t}异常检测方案"],
        "市场营销": ["{t}策划案框架", "撰写{t}推广文案", "{t}投放策略建议", "{t}用户分层方案"],
        "教育培训": ["{t}教案设计", "生成{t}的练习题", "{t}知识点讲解大纲", "{t}学习计划制定"],
        "翻译润色": ["{t}中英对照翻译", "{t}学术润色", "{t}术语一致性校对", "{t}摘要改写"],
        "办公效率": ["{t}会议纪要模板", "撰写{t}周报", "{t}制度草案起草", "{t}排期优化建议"],
        "影视娱乐": ["{t}短视频脚本", "{t}分镜设计", "{t}解说词创作", "{t}剧情走向建议"],
        "生活助手": ["{t}一周计划", "{t}经验避坑指南", "{t}问题诊断", "{t}清单整理"],
        "学术研究": ["{t}论文框架设计", "{t}文献综述提纲", "{t}实验方案设计", "{t}研究假设提出"],
        "游戏开发": ["{t}关卡设计思路", "{t}数值平衡方案", "{t}剧情分支脚本", "{t}核心玩法设计"],
        "艺术设计": ["{t}海报构图方案", "{t}LOGO创意提案", "{t}配色方案", "{t}排版规范"],
        "音乐创作": ["{t}歌曲结构编排", "{t}歌词创作", "{t}编曲配器建议", "{t}和声进行设计"],
        "电商运营": ["{t}详情页文案", "{t}直播脚本", "{t}选品策略", "{t}转化优化建议"],
        "法律合规": ["{t}审查清单", "{t}风险提示", "{t}条款起草要点", "{t}合规建议"],
        "金融投资": ["{t}财报解读", "{t}估值模型", "{t}行业分析框架", "{t}投资组合建议"],
    }[cat]
    return random.choice(t).format(t=theme, lang=lang)


def _make_content(cat, theme, title, lang=None):
    """合成一段结构完整、长度合理的提示词文本。"""
    roles = {
        "写作创作": "你是一位资深中文小说作者",
        "编程开发": "你是一位一线架构师与全栈工程师",
        "数据分析": "你是一位资深数据分析师",
        "市场营销": "你是一位品牌增长专家",
        "教育培训": "你是一位经验丰富的教研员",
        "翻译润色": "你是一位专业译审",
        "办公效率": "你是一位企业运营顾问",
        "影视娱乐": "你是一位短视频内容策划",
        "生活助手": "你是一位生活规划师",
        "学术研究": "你是一位高校研究员与博导",
        "游戏开发": "你是一位资深游戏策划",
        "艺术设计": "你是一位资深视觉设计师",
        "音乐创作": "你是一位专业音乐制作人",
        "电商运营": "你是一位电商运营专家",
        "法律合规": "你是一位资深法务",
        "金融投资": "你是一位资深行业研究员",
    }[cat]
    tasks = {
        "写作创作": ["请围绕「{t}」这个主题，先给出故事梗概与主要人物，再提供三幕式情节大纲，并标注每一幕的冲突与转折点。",
                      "请为我塑造一个「{t}」主题下的主要角色，给出其性格弧光、口头禅、动机与成长线。",
                      "请以「{t}」为背景设计三个高冲突场景，并写出每个场景的潜台词。",
                      "请仿照海明威的简洁风格，写一段800字的「{t}」片段，突出留白与克制。"],
        "编程开发": ["请用{lang}实现「{t}」，给出完整的模块划分、核心数据结构与单元测试用例。",
                      "请评审以下{lang}代码「{t}」：指出可读性、性能与安全问题，并给出重构后的代码。",
                      "请设计「{t}」的{lang}系统架构，包含模块划分、数据流、接口定义与部署方案。",
                      "请为「{t}」编写{lang}实现与测试，考虑性能与边界条件，并解释每一步的用途。"],
        "数据分析": ["请围绕「{t}」设计分析框架：明确核心指标、拆解维度、分析假设与可视化方案。",
                      "请用SQL计算「{t}」相关指标，并给出口径说明与数据质量校验。",
                      "请为「{t}」选择最合适的图表，解释为什么，并描述每个图表的结论。",
                      "请针对「{t}」做异常检测：识别异常点、分析可能原因并给出处理建议。"],
        "市场营销": ["请为「{t}」制定完整的营销策划案：目标人群、卖点提炼、渠道组合、预算与KPI。",
                      "请为「{t}」撰写5条不同风格的推广文案（含标题、正文、行动号召）。",
                      "请设计「{t}」的投放策略：分阶段出价、素材方向与数据回传方案。",
                      "请为「{t}」做用户分层：设计RFM分层并给出每层运营动作。"],
        "教育培训": ["请为「{t}」设计一节45分钟的教案：教学目标、重难点、教学环节与课堂互动。",
                      "请围绕「{t}」生成10道由易到难的练习题，附答案解析与考察点。",
                      "请用思维导图的方式梳理「{t}」的知识脉络，并指出易错点。",
                      "请为「{t}」制定一份四周学习计划，包含每日任务与自测安排。"],
        "翻译润色": ["请将以下关于「{t}」的中文内容翻译为地道的英文，注意专业术语准确、语气得当。",
                      "请润色以下「{t}」相关段落，使表达更凝练、逻辑更清晰，并给出修改说明。",
                      "请校对以下「{t}」文档，统一术语与格式，输出修订对照表。",
                      "请将以下「{t}」英文摘要改写为中文摘要，并控制在150字以内。"],
        "办公效率": ["请生成一份「{t}」的会议纪要模板：议题、结论、行动项、负责人与截止时间。",
                      "请帮我撰写一份「{t}」周报，结构清晰、重点突出、含数据与下步计划。",
                      "请起草一份「{t}」制度规范，包含适用范围、职责、流程与奖惩。",
                      "请对「{t}」排期做优化：识别关键路径并给出压缩工期的建议。"],
        "影视娱乐": ["请为「{t}」撰写60秒短视频脚本：开场钩子、内容主体、行动号召与字幕。",
                      "请为「{t}」设计分镜表：每个镜头的景别、运镜、画面内容与时长。",
                      "请为「{t}」写一段有节奏感的解说词，包含起承转合与结尾升华。",
                      "请为「{t}」设计3个不同的内容切入点，并评估各自的完播率潜力。"],
        "生活助手": ["请为「{t}」制定一份可执行的一周计划，包含时间安排与备选方案。",
                      "请给我一份「{t}」的避坑指南，按重要性排序并给出替代建议。",
                      "请帮我诊断「{t}」中可能遇到的问题，并给出分步解决方案。",
                      "请将「{t}」相关事项整理成一份清单，标注优先级与所需资源。"],
        "学术研究": ["请为「{t}」设计论文框架：引言、方法、实验、结论的逻辑主线与创新点。",
                      "请围绕「{t}」撰写一份文献综述提纲，包含研究脉络、争议焦点与未来方向。",
                      "请为「{t}」设计实验方案：变量控制、数据集、评价指标与对比基线。",
                      "请为「{t}」提出3个可检验的研究假设，并说明如何验证。"],
        "游戏开发": ["请为「{t}」设计关卡节奏：目标、压力曲线、奖励节点与难度递进。",
                      "请为「{t}」建立数值模型：成长曲线、经济循环与平衡校验公式。",
                      "请为「{t}」设计剧情分支：每个选择的影响、伏笔回收与结局列表。",
                      "请为「{t}」提炼核心玩法：核心循环、操作反馈与留人机制。"],
        "艺术设计": ["请为「{t}」设计海报构图：主视觉、信息层级、留白与视觉动线。",
                      "请为「{t}」提出 LOGO 创意：图形语言、字体搭配与适用场景。",
                      "请为「{t}」制定配色方案：主色、辅色、强调色与无障碍对比度。",
                      "请为「{t}」建立排版规范：字体、字号阶梯、网格与间距系统。"],
        "音乐创作": ["请为「{t}」规划歌曲结构：主歌、副歌、桥段与情绪推进。",
                      "请为「{t}」创作歌词：主题意象、押韵、句式与记忆点。",
                      "请为「{t}」设计编曲配器：乐器层次、音色选择与动态安排。",
                      "请为「{t}」设计和声进行：和弦色彩、转调与紧张感控制。"],
        "电商运营": ["请为「{t}」撰写详情页：卖点提炼、场景化描述与行动号召。",
                      "请为「{t}」编写直播脚本：开场、讲解、逼单与福利节奏。",
                      "请为「{t}」制定选品策略：需求、利润、供应链与差异化。",
                      "请为「{t}」做转化优化：漏斗拆解、痛点与改进动作。"],
        "法律合规": ["请为「{t}」出具审查清单：核心条款、潜在风险与修改建议。",
                      "请为「{t}」提示法律风险：主体资格、违约与争议解决。",
                      "请为「{t}」起草要点：必备条款、生效条件与解释顺序。",
                      "请为「{t}」给出合规建议：监管要求、留痕与应对预案。"],
        "金融投资": ["请解读「{t}」财报：收入结构、利润率、现金流与关键假设。",
                      "请为「{t}」建立估值模型：DCF/相对估值、情景分析与敏感性。",
                      "请为「{t}」搭建行业分析框架：供需、格局、壁垒与景气度。",
                      "请为「{t}」给出投资组合建议：仓位、分散与回撤控制。"],
    }[cat]
    task = random.choice(tasks).format(t=theme, lang=lang)
    # 追加提示词结构(角色+任务+约束), 让文本更像真实提示词
    constraints = random.choice([
        "请分点输出，先给结论再给依据；不确定处明确标注。",
        "输出格式：使用Markdown，并给出可直接复制的模板。",
        "请以专业且易于理解的方式输出，控制篇幅在合理范围。",
        "请先列出假设，再给出方案，最后附上检查清单。",
    ])
    return f"{roles}。\n{task}\n{constraints}"


def gen_prompts(n=2500):
    """生成提示词物品集。"""
    rows = []
    cat_names = list(CATEGORIES.keys())
    for i in range(1, n + 1):
        cat = random.choices(cat_names, weights=[0.08, 0.12, 0.08, 0.07, 0.06, 0.06, 0.07, 0.06, 0.05, 0.07,
                                                 0.08, 0.07, 0.05, 0.06, 0.05, 0.07])[0]
        lang = random.choices(LANGS, weights=LANG_WEIGHTS)[0] if cat == "编程开发" else None
        theme = random.choice(THEME_WORDS[cat])
        title = _make_title(cat, theme, lang)
        content = _make_content(cat, theme, title, lang)
        tags = _pick_tags(cat, lang)
        model = random.choice(MODELS)
        # 提示词质量: 潜因子, 决定基础受欢迎度
        quality = max(0.0, min(1.0, random.gauss(0.55, 0.22)))
        rows.append({
            "prompt_id": i,
            "title": title,
            "category": cat,
            "tags": "|".join(tags),
            "content": content,
            "target_model": model,
            "quality": round(quality, 4),
            "created_days_ago": random.randint(1, 720),
        })
    return rows


def gen_users(n=700):
    """生成用户集。"""
    rows = []
    for i in range(1, n + 1):
        # 每个用户偏好 1~2 个主类别
        prefs = random.sample(list(CATEGORIES.keys()), k=random.randint(1, 2))
        # 主类别权重: 第一个更强
        pref_weights = {c: random.uniform(0.7, 1.3) for c in prefs}
        rows.append({
            "user_id": i,
            "username": f"用户{i:04d}",
            "preferred_categories": "|".join(prefs),
            "pref_weights": pref_weights,
            "preferred_model": random.choice(MODELS),
            "level": random.choice(LEVELS),
            "activity": round(random.uniform(0.2, 1.0), 3),  # 活跃度
            "strictness": round(random.uniform(0.7, 1.15), 3),  # 评分严格度
        })
    return rows


def gen_interactions(prompts, users, n=45000):
    """生成交互(评分)集。

    采样: 用户以 72% 概率在自己的偏好类别内选提示词(按质量加权), 否则随机浏览。
    评分: 评分是「用户-类别亲和度 × 提示词质量 × 模型匹配 + 噪声」的单调函数,
          使得偏好类别的优质提示词自然得高分, 非偏好/低质提示词得低分。
    """
    prompt_by_id = {p["prompt_id"]: p for p in prompts}
    # 按类别分桶, 桶内按质量做加权采样
    cat_bucket = {}
    for p in prompts:
        cat_bucket.setdefault(p["category"], []).append(p)
    cat_names = list(cat_bucket.keys())
    # 提示词整体流行度(幂律): 用于交互次数的自然长尾
    pop_weight = [math.pow(p["quality"], 2.5) + 0.05 for p in prompts]
    total_pop = sum(pop_weight)

    rows = []
    seen = set()
    target_per_user = max(8, int(round(n / len(users))))  # 平均每人交互数
    for u in users:
        prefs = u["pref_weights"]
        n_int = max(3, int(round(target_per_user * u["activity"] * random.uniform(0.6, 1.4))))
        for _ in range(n_int):
            # 选类别
            if random.random() < 0.72:
                cat = random.choices(list(prefs.keys()), weights=list(prefs.values()))[0]
            else:
                cat = random.choice(cat_names)
            bucket = cat_bucket[cat]
            p = random.choice(bucket)  # 桶内均匀
            key = (u["user_id"], p["prompt_id"])
            if key in seen:
                continue
            seen.add(key)
            # 评分
            if cat in prefs:
                affinity = prefs[cat]  # 0.7~1.3
            else:
                affinity = random.uniform(0.05, 0.35)
            model_match = 1.15 if p["target_model"] == u["preferred_model"] else random.uniform(0.88, 1.0)
            level_bonus = {"新手": 0.10, "进阶": 0.0, "专家": -0.10}[u["level"]]
            raw = 1.1 + affinity * p["quality"] * 3.6 * model_match + level_bonus
            raw += random.gauss(0, 0.45)
            rating = int(round(max(1.0, min(5.0, raw))))
            # 行为与评分一致: 高分更可能被收藏/点赞
            if rating >= 5:
                action = random.choices(["use", "like", "favorite", "view"], weights=[35, 25, 25, 15])[0]
            elif rating == 4:
                action = random.choices(["use", "like", "favorite", "view"], weights=[45, 25, 15, 15])[0]
            elif rating == 3:
                action = random.choices(["use", "like", "favorite", "view"], weights=[50, 20, 8, 22])[0]
            else:
                action = random.choices(["use", "like", "favorite", "view"], weights=[55, 8, 2, 35])[0]
            ts = datetime(2026, 6, 1) - timedelta(days=random.randint(0, 720),
                                                   seconds=random.randint(0, 86400))
            rows.append({
                "user_id": u["user_id"],
                "prompt_id": p["prompt_id"],
                "rating": rating,
                "action": action,
                "timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
            })
    return rows


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    prompts = gen_prompts(3200)
    users = gen_users(1200)
    interactions = gen_interactions(prompts, users, 105000)

    with open(os.path.join(DATA_DIR, "prompts.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["prompt_id", "title", "category", "tags", "content",
                                          "target_model", "quality", "created_days_ago"])
        w.writeheader()
        for p in prompts:
            w.writerow({k: p[k] for k in w.fieldnames})

    with open(os.path.join(DATA_DIR, "users.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["user_id", "username", "preferred_categories",
                                          "preferred_model", "level", "activity"])
        w.writeheader()
        for u in users:
            w.writerow({"user_id": u["user_id"], "username": u["username"],
                        "preferred_categories": u["preferred_categories"],
                        "preferred_model": u["preferred_model"],
                        "level": u["level"], "activity": u["activity"]})

    with open(os.path.join(DATA_DIR, "interactions.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["user_id", "prompt_id", "rating", "action", "timestamp"])
        w.writeheader()
        for r in interactions:
            w.writerow(r)

    print(f"prompts: {len(prompts)}")
    print(f"users:   {len(users)}")
    print(f"interactions: {len(interactions)}")

    # 统计
    import collections
    cat_dist = collections.Counter(p["category"] for p in prompts)
    rating_dist = collections.Counter(r["rating"] for r in interactions)
    print("category dist:", dict(cat_dist))
    print("rating dist:", dict(sorted(rating_dist.items())))


if __name__ == "__main__":
    main()
