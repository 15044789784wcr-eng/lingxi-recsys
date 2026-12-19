# -*- coding: utf-8 -*-
"""生成《引语 Yinyu · AI 提示词推荐系统》答辩 PPT (16:9, 简洁专业风, 15 页答辩汇报节奏)."""
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
import os

INK   = RGBColor(0x23, 0x23, 0x23)
MINT  = RGBColor(0xA1, 0xFF, 0xCB)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
GREY  = RGBColor(0x68, 0x68, 0x68)
SURF  = RGBColor(0xF3, 0xF3, 0xF3)
LGREY = RGBColor(0xC9, 0xC9, 0xC9)

W, H = Inches(13.333), Inches(7.5)
prs = Presentation()
prs.slide_width, prs.slide_height = W, H
BLANK = prs.slide_layouts[6]

def rect(slide, x, y, w, h, fill, line=None):
    sp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, w, h)
    sp.fill.solid(); sp.fill.fore_color.rgb = fill
    if line is None: sp.line.fill.background()
    else: sp.line.color.rgb = line; sp.line.width = Pt(1)
    sp.shadow.inherit = False
    return sp

def text(slide, x, y, w, h, s, size=18, bold=False, color=INK, align=PP_ALIGN.LEFT,
         font="Microsoft YaHei", anchor=MSO_ANCHOR.TOP, space_after=6):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame; tf.word_wrap = True; tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    lines = s.split("\n")
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align; p.space_after = Pt(space_after)
        r = p.add_run(); r.text = ln
        r.font.size = Pt(size); r.font.bold = bold; r.font.color.rgb = color; r.font.name = font
    return tb

def slide_bg(slide, color=WHITE):
    rect(slide, 0, 0, W, H, color)

def header(slide, num, title, sub=None):
    rect(slide, 0, 0, W, Inches(1.05), WHITE)
    rect(slide, Inches(0.75), Inches(0.55), Inches(0.09), Inches(0.5), MINT)
    text(slide, Inches(1.0), Inches(0.5), Inches(9), Inches(0.6), title, 26, True, INK)
    if sub:
        text(slide, Inches(1.0), Inches(1.02), Inches(11), Inches(0.4), sub, 13, False, GREY)
    text(slide, Inches(12.2), Inches(0.4), Inches(0.7), Inches(0.5), str(num), 16, True, GREY, PP_ALIGN.RIGHT)
    rect(slide, Inches(0.75), Inches(1.42), W - Inches(1.5), Pt(1), SURF)

def footer(slide, label="引语 Yinyu · 学科实践三"):
    text(slide, Inches(0.75), Inches(7.05), Inches(6), Inches(0.3), label, 10, False, GREY)

def kpi(slide, x, y, w, big, small):
    rect(slide, x, y, w, Inches(1.5), SURF)
    text(slide, x + Inches(0.2), y + Inches(0.2), w - Inches(0.4), Inches(0.6), big, 34, True, INK)
    text(slide, x + Inches(0.2), y + Inches(0.85), w - Inches(0.4), Inches(0.5), small, 13, False, GREY)

def chip(slide, x, y, w, h, label, fsize=11, fill=SURF, color=INK, bold=False):
    rect(slide, x, y, w, h, fill)
    text(slide, x + Inches(0.04), y, w - Inches(0.08), h, label, fsize, bold, color,
         PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

def table(slide, x, y, w, rows, cols, data, colw=None, hdr_fill=INK, hdr_color=WHITE, fsize=12, rh=Inches(0.48)):
    shp = slide.shapes.add_table(rows, cols, x, y, w, rh * rows)
    tbl = shp.table
    if colw:
        total = sum(colw)
        for i, cw in enumerate(colw):
            tbl.columns[i].width = Emu(int(w * cw / total))
    for r in range(rows):
        for c in range(cols):
            cell = tbl.cell(r, c)
            cell.margin_left = cell.margin_right = Inches(0.06)
            cell.margin_top = cell.margin_bottom = Inches(0.02)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = hdr_fill if r == 0 else (WHITE if r % 2 else SURF)
            tf = cell.text_frame; tf.word_wrap = True
            p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER if c > 0 else PP_ALIGN.LEFT
            rn = p.add_run(); rn.text = str(data[r][c])
            rn.font.size = Pt(fsize); rn.font.name = "Microsoft YaHei"
            rn.font.bold = (r == 0)
            rn.font.color.rgb = hdr_color if r == 0 else INK
    return tbl

def card(slide, x, y, w, h, title, body, tsize=15, bsize=13):
    rect(slide, x, y, w, h, SURF)
    text(slide, x + Inches(0.25), y + Inches(0.2), w - Inches(0.5), Inches(0.4), title, tsize, True, INK)
    text(slide, x + Inches(0.25), y + Inches(0.68), w - Inches(0.5), h - Inches(0.9), body, bsize, False, INK, space_after=6)

# ---------- 1 封面 ----------
s = prs.slides.add_slide(BLANK); slide_bg(s, INK)
rect(s, 0, Inches(5.7), W, Inches(0.06), MINT)
rect(s, Inches(1.2), Inches(1.75), Inches(1.1), Inches(0.12), MINT)
text(s, Inches(1.2), Inches(2.05), Inches(10), Inches(1.2), "引语 Yinyu", 58, True, WHITE)
text(s, Inches(1.2), Inches(3.2), Inches(11.4), Inches(0.9), "AI 提示词推荐系统 —— 一个推荐系统的新领域", 26, False, MINT)
text(s, Inches(1.2), Inches(4.25), Inches(11.4), Inches(1.2),
     "厦门大学信息学院《学科实践三》期末项目\n推荐系统工程指引：选项（一）模型性能比较研究 +（二）重训练/二次开发/扩容汉化 +（三）新领域推荐系统", 16, False, LGREY, space_after=4)
text(s, Inches(1.2), Inches(6.15), Inches(9), Inches(0.5), "团队成员：____ / ____    指导教师：____", 14, False, LGREY)

# ---------- 2 选题背景与意义 ----------
s = prs.slides.add_slide(BLANK); slide_bg(s)
header(s, 2, "选题背景与意义", "为什么「提示词推荐」是一个值得做的新领域")
text(s, Inches(0.75), Inches(1.72), Inches(7.1), Inches(4.9),
     "生成式 AI 已深入创作、办公、学习与开发，但「会不会提问」直接决定产出质量——用好 AI 的关键输入是「提示词」。\n\n"
     "然而网上提示词海量、质量参差、主题混杂，用户很难在正确场景找到对的话；「给 AI 找对的话」成为真实痛点。\n\n"
     "提示词天然适配推荐建模：物品有丰富的文本特征（标题/正文/类别/标签/目标模型），用户有明确的交互历史（评分/使用/收藏）。\n\n"
     "选题定位：把「提示词」作为推荐物品，属于推荐系统的新领域——音乐、商品、视频推荐已有成熟研究，提示词推荐几乎空白。",
     15, False, INK, space_after=8)
card(s, Inches(8.1), Inches(1.72), Inches(4.45), Inches(2.5),
     "推荐问题设定",
     "物品 = 提示词（3200 条）\n用户 = 创作者（1200 位）\n反馈 = 评分（60366 条）\n正向 = 评分 ≥ 4\n目标 = Top-K 提示词排序", 15, 13)
card(s, Inches(8.1), Inches(4.4), Inches(4.45), Inches(2.2),
     "新领域判定",
     "音乐 / 商品 / 视频推荐 → 已有成熟系统\n\n提示词推荐 → 几乎空白，选题新颖\n（符合工程指引「新领域推荐系统」）", 15, 13)
footer(s)

# ---------- 3 数据集 ----------
s = prs.slides.add_slide(BLANK); slide_bg(s)
header(s, 3, "数据集", "随机种子 2024 · 扩容与汉化 · 完全可复现")
kpi(s, Inches(0.75), Inches(1.72), Inches(3.9), "3200", "中文提示词（全部汉化）")
kpi(s, Inches(4.85), Inches(1.72), Inches(3.9), "1200", "用户（偏好+活跃度）")
kpi(s, Inches(8.95), Inches(1.72), Inches(3.9), "60366", "评分交互（1–5 分）")
kpi(s, Inches(0.75), Inches(3.42), Inches(3.9), "12854", "正向交互（≥4 分）")
kpi(s, Inches(4.85), Inches(3.42), Inches(3.9), "0.33%", "矩阵密度（稀疏）")
kpi(s, Inches(8.95), Inches(3.42), Inches(3.9), "16 领域", "写作/编程/游戏/金融/设计/电商…")
text(s, Inches(0.75), Inches(5.2), Inches(11.8), Inches(0.4), "领域分布（16 个，覆盖创作、开发、设计、金融、法律等方向）", 13, True, INK)
domains = [("编程开发", 390), ("游戏开发", 229), ("数据分析", 219), ("写作创作", 218),
           ("市场营销", 215), ("艺术设计", 205), ("办公效率", 205), ("电商运营", 199),
           ("金融投资", 188), ("学术研究", 187), ("教育培训", 178), ("音乐创作", 164),
           ("翻译润色", 162), ("生活助手", 159), ("影视娱乐", 151), ("法律合规", 131)]
cw = Inches(1.42); gap = Inches(0.06)
for i, (name, cnt) in enumerate(domains):
    row, col = divmod(i, 8)
    x = Inches(0.75) + col * (cw + gap)
    chip(s, x, Inches(5.62) + row * Inches(0.52), cw, Inches(0.44), f"{name} {cnt}", 11)
text(s, Inches(0.75), Inches(6.68), Inches(11.8), Inches(0.35),
     "字段：id, title, content, category, tags[], target_model, difficulty, rating_avg, popularity, rating_count", 12, False, GREY)
footer(s)

# ---------- 4 特征工程 ----------
s = prs.slides.add_slide(BLANK); slide_bg(s)
header(s, 4, "特征工程", "把提示词文本变成可计算的物品向量")
rect(s, Inches(0.75), Inches(1.72), Inches(7.4), Inches(4.4), SURF)
steps = [("① 分词", "中文按二元词组切分，英文按单词切分，得到词元序列"),
         ("② TF-IDF", "构造词表 1840 维，TF-IDF 加权后 L2 归一化 → 每件物品一个向量"),
         ("③ 高权重融合", "类别 / 标签 / 目标模型以更高权重叠加进物品向量，突出语义角色"),
         ("④ 相似度", "物品向量两两余弦相似度 → content_item_cos（3200×3200），供内容模型使用")]
for i, (t, d) in enumerate(steps):
    y = Inches(1.95) + i * Inches(1.05)
    text(s, Inches(1.0), y, Inches(2.0), Inches(0.4), t, 15, True, INK)
    text(s, Inches(3.0), y + Inches(0.02), Inches(4.9), Inches(0.8), d, 13, False, INK)
card(s, Inches(8.4), Inches(1.72), Inches(4.15), Inches(4.4),
     "为什么这么设计？",
     "纯文本相似只能反映「用词相近」；\n\n叠加类别/标签/目标模型后，物品向量能捕捉「任务场景」这一语义角色。\n\n同一场景（如“写小说的开头”）的提示词会被拉近，内容模型才真正可用。", 15, 13)
footer(s)

# ---------- 5 推荐模型 ----------
s = prs.slides.add_slide(BLANK); slide_bg(s)
header(s, 5, "7 种推荐模型", "统一接口 fit(R, ctx) / recommend(user, top_n, exclude_seen) · 全部纯 NumPy 实现，无 sklearn/torch/scipy")
data = [["模型", "类别", "原理与实现要点"],
        ["Popularity", "基线", "按物品热度排序（对比基线）"],
        ["ContentBased", "内容", "物品 TF-IDF 余弦 × 用户历史加权"],
        ["UserCF", "协同过滤", "用户-用户余弦相似度，Top-K 近邻加权"],
        ["ItemCF", "协同过滤", "物品-物品相似度，按已交互物品召回"],
        ["MatrixFactorization", "隐因子/深度", "logistic MF：score = bu+bi+bg+<U,V>，BCE + Adam"],
        ["NCF", "深度学习", "GMF + MLP 联合打分，纯 NumPy，Adam"],
        ["Hybrid", "混合", "0.5 × 内容分支 + 0.5 × ItemCF 分支"]]
table(s, Inches(0.75), Inches(1.72), Inches(11.8), 8, 3, data, colw=[3.0, 2.2, 6.6], fsize=13, rh=Inches(0.52))
text(s, Inches(0.75), Inches(6.1), Inches(11.8), Inches(0.8),
     "设计要点：隐式反馈下 MF 采用 logistic（BCE）损失而非 MSE；NCF 用 GMF+MLP 融合而非单一分支；Hybrid 均衡内容与协同两种信号，折中稳定。",
     13, False, GREY, space_after=4)
footer(s)

# ---------- 6 评测方案 ----------
s = prs.slides.add_slide(BLANK); slide_bg(s)
header(s, 6, "评测方案", "隐式反馈 · 逐用户切分 · 五项指标 × K")
text(s, Inches(0.75), Inches(1.72), Inches(11.8), Inches(0.5),
     "隐式反馈：rating ≥ 4 记为正向，其余为候选负向；逐用户 80/20 切分（训练正向 10185 / 测试正向 2669）",
     14, True, INK)
data = [["指标", "含义"],
        ["Precision@K", "推荐列表中真正相关的比例"],
        ["Recall@K", "相关物品被推荐到的比例"],
        ["NDCG@K", "位置加权的排序质量（主要择优依据）"],
        ["HitRate@K", "至少命中一个相关物品的用户比例"],
        ["MAP@K", "平均精度均值"],
        ["K", "取 5 / 10 / 20"]]
table(s, Inches(0.75), Inches(2.45), Inches(6.4), 7, 2, data, colw=[2.6, 3.8], fsize=13, rh=Inches(0.5))
card(s, Inches(7.5), Inches(2.45), Inches(5.05), Inches(3.5),
     "为什么用这些指标？",
     "推荐的核心是「排序」而非「分类」。\n\nPrecision/Recall 衡量命中量，NDCG 衡量排序质量，HitRate/MAP 衡量覆盖与整体表现。\n\n以 NDCG@10 作为最终择优标准。", 15, 13)
text(s, Inches(0.75), Inches(6.1), Inches(11.8), Inches(0.8),
     "对照工程指引（一）：7 模型 × 5 指标 × 3 个 K 值，系统性比较研究；结果用于择优部署到在线服务。",
     13, False, GREY, space_after=4)
footer(s)

# ---------- 7 实验结果 ----------
s = prs.slides.add_slide(BLANK); slide_bg(s)
header(s, 7, "实验结果（K=10）", "7 模型 × 5 指标 · NDCG@10 择优")
data = [["模型", "Precision@10", "Recall@10", "NDCG@10", "HitRate@10", "MAP@10"],
        ["UserCF ★", "0.0267", "0.1210", "0.0682", "0.2412", "0.0368"],
        ["MatrixFactorization", "0.0241", "0.1105", "0.0663", "0.2151", "0.0386"],
        ["NCF", "0.0214", "0.0939", "0.0543", "0.1941", "0.0294"],
        ["ItemCF", "0.0189", "0.0832", "0.0459", "0.1782", "0.0235"],
        ["Hybrid", "0.0190", "0.0813", "0.0459", "0.1773", "0.0234"],
        ["ContentBased", "0.0105", "0.0450", "0.0246", "0.0975", "0.0122"],
        ["Popularity", "0.0024", "0.0128", "0.0074", "0.0235", "0.0044"]]
table(s, Inches(0.75), Inches(1.72), Inches(11.8), 8, 6, data, colw=[3.0,2.0,2.0,2.0,2.0,2.0], fsize=12, rh=Inches(0.5))
rect(s, Inches(0.75), Inches(5.95), Inches(11.8), Inches(0.9), SURF)
text(s, Inches(1.0), Inches(6.1), Inches(11.3), Inches(0.7),
     "★ 最优：UserCF，NDCG@10 = 0.0682。深度模型（MF 0.0663、NCF 0.0543）约为流行度基线（0.0074）的 9 倍，并与 UserCF 竞争——重训练后效果显著优于基线，满足工程指引（二）。",
     14, False, INK, space_after=2)
footer(s)

# ---------- 8 结果分析 ----------
s = prs.slides.add_slide(BLANK); slide_bg(s, INK)
rect(s, Inches(0.75), Inches(0.7), Inches(11.8), Inches(0.12), MINT)
text(s, Inches(0.75), Inches(1.1), Inches(11.8), Inches(0.8), "结果分析：提示词推荐有规律可循", 32, True, WHITE)
text(s, Inches(0.75), Inches(2.0), Inches(11.8), Inches(3.6),
     "① 协同过滤与深度模型显著优于基线：UserCF / MF / NCF 的 NDCG@10 均在 0.05 以上，流行度基线仅 0.0074。\n\n"
     "② 深度学习与协同过滤竞争：MF（0.0663）与 NCF（0.0543）紧追 UserCF（0.0682），隐因子表征能捕捉用户-提示词交互的潜在结构。\n\n"
     "③ 纯内容模型偏弱（0.0246）：提示词推荐更依赖「谁喜欢什么」的协同信号，而非单纯文本相似。\n\n"
     "④ 工程意义：重训练后深度模型效果约为基线 9 倍，达到「重新训练且效果更好」要求。", 17, False, WHITE, space_after=16)
rect(s, Inches(0.75), Inches(5.95), Inches(11.8), Inches(0.9), RGBColor(0x2E,0x2E,0x2E))
text(s, Inches(1.0), Inches(6.15), Inches(11.3), Inches(0.6),
     "结论：提示词推荐存在可学习的模式；协同信号比文本相似更重要。最佳模型 UserCF 部署为在线服务。",
     15, True, MINT, space_after=2)
footer(s)

# ---------- 9 系统架构 ----------
s = prs.slides.add_slide(BLANK); slide_bg(s)
header(s, 9, "系统架构", "数据 → 特征 → 模型 → 评测 → 在线服务")
steps = [("数据生成", "data_gen.py\n3200/1200/60366"), ("特征工程", "features.py\nTF-IDF 1840维"),
         ("模型训练", "models.py\n7 种模型"), ("离线评测", "evaluate.py\n5 指标×K"),
         ("在线服务", "service.py\nREST+静态"), ("前端展示", "web/\n实时推荐")]
for i, (t, d) in enumerate(steps):
    x = Inches(0.75 + i * 2.05)
    rect(s, x, Inches(1.95), Inches(1.85), Inches(2.0), SURF)
    rect(s, x, Inches(1.95), Inches(1.85), Inches(0.12), MINT)
    text(s, x + Inches(0.15), Inches(2.3), Inches(1.55), Inches(0.4), t, 15, True, INK)
    text(s, x + Inches(0.15), Inches(2.85), Inches(1.55), Inches(1.0), d, 12, False, GREY)
    if i < 5:
        ar = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, x + Inches(1.87), Inches(2.8), Inches(0.18), Inches(0.4))
        ar.fill.solid(); ar.fill.fore_color.rgb = MINT; ar.line.fill.background(); ar.shadow.inherit = False
text(s, Inches(0.75), Inches(4.45), Inches(11.8), Inches(0.4), "关键设计", 15, True, INK)
bullets = [("纯 NumPy 实现", "无 sklearn/torch/scipy 依赖，7 个模型统一接口，保证可比性"),
           ("隐式反馈切分", "评分 ≥ 4 记为正向，逐用户 80/20 切分，训练/测试正向 10185/2669"),
           ("工件导出", "训练结果与模型参数导出到 output/artifacts/，供在线服务热加载"),
           ("模型在线切换", "前端可实时切换部署模型，实现「前端更新 + 模型更新」双重二次开发")]
for i, (t, d) in enumerate(bullets):
    y = Inches(4.9) + i * Inches(0.5)
    rect(s, Inches(0.75), y, Inches(0.09), Inches(0.36), MINT)
    text(s, Inches(1.0), y, Inches(3.0), Inches(0.4), t, 13, True, INK)
    text(s, Inches(4.0), y + Inches(0.02), Inches(8.5), Inches(0.4), d, 12, False, GREY)
footer(s)

# ---------- 10 在线服务与前端 ----------
s = prs.slides.add_slide(BLANK); slide_bg(s)
header(s, 10, "二次开发：在线服务 + 前端", "纯标准库 http.server · 前端更新与模型更新")
data = [["REST 端点", "作用"],
        ["/api/health", "健康检查（返回当前部署模型）"],
        ["/api/recommend", "实时推荐：?user_id=&model=&k=&subcat=（细分领域可选）"],
        ["/api/search", "提示词全文检索：?q=（标题/标签/正文，相关度排序）"],
        ["/api/categories", "领域 → 细分领域（子类目）两级分类"],
        ["/api/models · /api/users", "在线模型列表 · 用户列表"],
        ["/api/dataset · /api/stats", "数据统计 · 全局指标"]]
table(s, Inches(0.75), Inches(1.72), Inches(6.9), 7, 2, data, colw=[3.2, 3.7], fsize=12, rh=Inches(0.52))
card(s, Inches(7.95), Inches(1.72), Inches(4.6), Inches(4.9),
     "前端（design-taste-frontend）",
     "software 页型 · white-mint-tiles\ngeist 字体 · hero split + nav-cards\nclose-type + footer-statement\n\n演示区即产品本体：选用户、选模型，立即得到服务端 Top-10 推荐排序，每条可展开原文并一键复制。\n\n7 屏一屏一节，实时推荐界面即产品 UI。", 15, 13)
footer(s)

# ---------- 11 系统演示 ----------
s = prs.slides.add_slide(BLANK); slide_bg(s)
header(s, 11, "系统演示", "web/ · 真实推荐引擎，非静态占位")
BASE = os.path.dirname(os.path.abspath(__file__))
shots = [("hero.png", "首页 · 品牌文案 + 实时预览"),
         ("demo.png", "选用户 → 选细分领域 → 选模型 → 实时推荐"),
         ("research.png", "研究区 · 7 模型 NDCG 对比 + 指标表")]
for i, (img, cap) in enumerate(shots):
    x = Inches(0.75 + i * 4.01)
    try:
        s.shapes.add_picture(os.path.join(BASE, "shots", img), x, Inches(1.75), Inches(3.81), Inches(2.38))
    except Exception:
        rect(s, x, Inches(1.75), Inches(3.81), Inches(2.38), SURF)
        text(s, x + Inches(0.15), Inches(2.6), Inches(3.5), Inches(0.6), "截图", 14, True, GREY, PP_ALIGN.CENTER)
    text(s, x, Inches(4.25), Inches(3.81), Inches(0.5), cap, 12, False, GREY, space_after=2)
text(s, Inches(0.75), Inches(4.95), Inches(11.8), Inches(1.6),
     "演示即真实推荐引擎：切换模型即切换在线部署算法，结果来自服务端训练好的参数；演示区搜索框支持全文检索，命中即展开复制。\n"
     "数据与指标来自同一份 3200 提示词 / 1200 用户 / 60366 交互的真实工件，非静态占位。",
     13, False, GREY, space_after=6)
footer(s)

# ---------- 12 功能改进 ----------
s = prs.slides.add_slide(BLANK); slide_bg(s)
header(s, 12, "功能改进", "对照工程指引（二）· 数据扩容 / 汉化 / 重训练 / 二次开发 · 每项都有可量化的前后对比")
data = [["方面", "改进前", "改进后", "依据"],
        ["数据扩容", "2500 提示词 / 700 用户 / 37445 交互", "3200 / 1200 / 60366（+28% / +71% / +61%）", "指引（二）扩容"],
        ["汉化", "中英混杂，标签多为英文", "全中文：16 领域，编程细分到 Python/C++/Java/Go", "指引（二）汉化"],
        ["内容表征", "纯 TF-IDF，仅反映用词相近", "TF-IDF 1840 维 + 类别/标签/目标模型高权重融合", "特征工程改进"],
        ["模型族", "仅流行度基线", "7 模型统一接口 + Hybrid 混合分支（纯 NumPy）", "指引（一）比较"],
        ["重训练", "流行度基线 NDCG@10 = 0.0074", "UserCF 0.0682、MF 0.0663（≈9× 基线）", "指引（二）效果更好"],
        ["在线服务", "单一 /recommend 接口", "REST 全套 + 模型在线切换 + 全文检索 + 参数热加载", "指引（二）二次开发"],
        ["前端", "静态占位页", "实时推荐 + 模型对比 + 全文搜索 + 一键复制（design-taste）", "指引（二）二次开发"]]
table(s, Inches(0.75), Inches(1.72), Inches(11.8), 8, 4, data, colw=[2.0, 3.0, 4.8, 2.0], fsize=12, rh=Inches(0.46))
text(s, Inches(0.75), Inches(5.55), Inches(11.8), Inches(1.4),
     "改进主线：从「能跑通」到「可交付」。\n"
     "• 数据扩容与汉化让推荐真正贴合中文提示词场景；特征改进让内容表征从「用词相近」升级为「场景相近」。\n"
     "• 重训练使深度模型（MF/NCF）达到流行度基线的约 9 倍；在线服务与前端二次开发让研究结果变成可操作的产品。",
     13, False, GREY, space_after=6)
footer(s)

# ---------- 13 错误总结 ----------
s = prs.slides.add_slide(BLANK); slide_bg(s)
header(s, 13, "错误总结", "开发中遇到的问题 · 每项都定位到根因并修复，过程可复现")
data = [["问题", "表现", "根因", "修复"],
        ["静态副本过期", "首页仍显示 2500/700/37445", "前端静态 copy 未与最新数据同步", "全站同步为 3200/1200/60366"],
        ["条形图挤压", "放大后 7 条紧贴无间距", "CSS 选择器与容器 id 不匹配（.bars vs #research-bars）", "修正选择器，加 gap 12px"],
        ["导航下拉空框", "卡片只有米色占位", ".ui-body/.ui-line 无样式，窗口主体塌陷为 0 高", "补骨架线样式（8px 圆角条）"],
        ["导航下拉厚米色条", "窗口底部露约 42px 米色", "panel（min-height 160px）高于窗口（118px）", "panel 改 flex，窗口填满"],
        ["模型芯片被裁", "「选择模型」第 2/3 行裁半", "桌面档 section 固定 1 屏高，overflow:hidden 裁内容", "#demo 改随内容长高"],
        ["训练内存近上限", "Hybrid 训练峰值约 166MB / 184MB", "物品×物品相似度矩阵驻留内存", "float32 存储 + del R 及时释放"],
        ["PPT 重建失败", "保存报 PermissionError", "答辩PPT.pptx 被打开占用", "关闭文件后重建"]]
table(s, Inches(0.75), Inches(1.72), Inches(11.8), 8, 4, data, colw=[1.9, 2.7, 3.6, 3.6], fsize=11, rh=Inches(0.46))
text(s, Inches(0.75), Inches(5.55), Inches(11.8), Inches(1.4),
     "小结：问题集中在「数据同步」与「样式布局」两类。\n"
     "• 数据同步：前端展示的数字必须与训练产物同一来源，杜绝静态副本漂移。\n"
     "• 样式布局：桌面档 section 固定一屏高是裁切问题的共因，改为随内容长高后各区域不再相互覆盖。",
     13, False, GREY, space_after=6)
footer(s)

# ---------- 14 总结与展望 ----------
s = prs.slides.add_slide(BLANK); slide_bg(s)
header(s, 14, "总结与展望", "对照课程工程指引（一）（二）（三）")
text(s, Inches(0.75), Inches(1.72), Inches(11.8), Inches(2.3),
     "完成内容：\n"
     "• 数据扩容与汉化：3200 提示词 / 1200 用户 / 60366 交互，16 领域全中文，编程开发细分到 Python/C/C++/Java/Go\n"
     "• 模型性能比较研究：7 模型 × 5 指标 × K=5/10/20，纯 NumPy 实现，NDCG@10 择优\n"
     "• 重训练效果更好：深度模型（MF/NCF）NDCG@10 ≈ 流行度基线 9 倍\n"
     "• 二次开发在线服务：REST + 模型在线切换 + 展示网站（design-taste-frontend）",
     15, False, INK, space_after=6)
data = [["工程指引", "完成情况"],
        ["（一）各类模型性能比较研究", "7 模型 × 5 指标 × 3 个 K，NDCG@10 择优 ✅"],
        ["（二）重训练且效果更好", "深度模型 NDCG@10 ≈ 9× 基线，MF/NCF 与 UserCF 竞争 ✅"],
        ["（二）二次开发线上服务", "前端更新 + 模型在线切换更新 ✅"],
        ["（二）数据扩容与汉化", "3200/1200/60366，16 领域全中文 ✅"],
        ["（三）新领域推荐系统", "AI 提示词推荐（音乐/商品之外的新领域）✅"]]
table(s, Inches(0.75), Inches(4.1), Inches(11.8), 6, 2, data, colw=[5.4, 6.4], fsize=13, rh=Inches(0.44))
text(s, Inches(0.75), Inches(6.7), Inches(11.8), Inches(0.35),
     "展望：引入大模型语义向量提升内容表征；探索冷启动与在线学习，让推荐随用户反馈实时进化。", 12, False, GREY)
footer(s)

# ---------- 15 致谢 ----------
s = prs.slides.add_slide(BLANK); slide_bg(s, INK)
rect(s, Inches(1.2), Inches(2.6), Inches(1.1), Inches(0.12), MINT)
text(s, Inches(1.2), Inches(2.9), Inches(11), Inches(1.2), "谢谢，请多指教", 48, True, WHITE)
text(s, Inches(1.2), Inches(4.1), Inches(11), Inches(0.7), "引语 Yinyu · 为你的 AI 找到对的话", 20, False, MINT)
text(s, Inches(1.2), Inches(5.0), Inches(11), Inches(0.5), "团队成员：____ / ____    指导教师：____", 15, False, LGREY)
text(s, Inches(1.2), Inches(5.5), Inches(11), Inches(0.5), "厦门大学信息学院《学科实践三》期末项目", 13, False, LGREY)

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "答辩PPT.pptx")
prs.save(out)
print("saved", out, "slides:", len(prs.slides._sldIdLst))
