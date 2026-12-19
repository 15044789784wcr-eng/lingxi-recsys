# -*- coding: utf-8 -*-
"""修改答辩PPT：按工程类项目必含内容大纲重组。
必含章节：选题背景、分工、工具链、架构与实现、实机演示、AI 协同开发说明、问题与改进。
原文件保留，输出新文件。"""
import io, sys, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn

SRC = r"C:\Users\15044\Documents\deepseek-harness\default-workspace\lingxi-recsys\report\答辩PPT.pptx"
DST = r"C:\Users\15044\Documents\deepseek-harness\default-workspace\lingxi-recsys\report\答辩PPT_必含内容版.pptx"

INK = "232323"
MUTED = "686868"
MINT = "A1FFCB"
CARD = "F3F3F3"
FONT = "Microsoft YaHei"

def set_cjk(run, name=FONT):
    run.font.name = name
    rPr = run._r.get_or_add_rPr()
    ea = rPr.find(qn('a:ea'))
    if ea is None:
        ea = rPr.makeelement(qn('a:ea'), {})
        rPr.append(ea)
    ea.set('typeface', name)

def add_rect(slide, x, y, w, h, fill=CARD):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid(); sh.fill.fore_color.rgb = RGBColor.from_string(fill)
    sh.line.fill.background(); sh.shadow.inherit = False
    return sh

def add_text(slide, x, y, w, h, text, size, bold=False, color=INK, align=None, name=None):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name: tb.name = name
    tf = tb.text_frame; tf.word_wrap = True
    lines = text.split("\n")
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        if align: p.alignment = align
        r = p.add_run(); r.text = line
        r.font.size = Pt(size); r.font.bold = bold
        r.font.color.rgb = RGBColor.from_string(color)
        set_cjk(r)
    return tb

def add_card(slide, x, y, w, h, title, desc, strip=True):
    add_rect(slide, x, y, w, h, CARD)
    if strip:
        add_rect(slide, x, y, w, 0.10, MINT)
    add_text(slide, x+0.22, y+0.22, w-0.44, 0.42, title, 15, True, INK)
    add_text(slide, x+0.22, y+0.68, w-0.44, h-0.8, desc, 12, False, INK)

def new_content_slide(prs, title, subtitle, num):
    """新建一页 Blank 内容页, 复刻原设计: 白底+强调条+标题+副题+页码+分隔线+页脚."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])  # Blank
    # 移除版式占位符
    for ph in list(slide.placeholders):
        ph._element.getparent().remove(ph._element)
    add_rect(slide, 0, 0, 13.33, 7.5, "FFFFFF")      # 全页白底
    add_rect(slide, 0, 0, 13.33, 1.05, "FFFFFF")     # 页头白
    add_rect(slide, 0.75, 0.55, 0.09, 0.5, MINT)     # 强调条
    add_text(slide, 1.0, 0.5, 9.0, 0.6, title, 26, True, INK, name="TextBox 4")
    add_text(slide, 1.0, 1.02, 11.0, 0.4, subtitle, 13, False, MUTED, name="TextBox 5")
    add_text(slide, 12.2, 0.4, 0.7, 0.5, str(num), 16, True, MUTED, name="TextBox 6", align=PP_ALIGN.RIGHT)
    add_rect(slide, 0.75, 1.42, 11.83, 0.012, "F3F3F3")  # 分隔线
    add_text(slide, 0.75, 7.05, 6.0, 0.3, "引语 Yinyu · 学科实践三", 10, False, MUTED, name="TextBox footer")
    return slide

prs = Presentation(SRC)

# ---------- 1) 重命名既有页 (匹配必含章节命名) ----------
def set_title(slide, new_title):
    for sh in slide.shapes:
        if sh.name == "TextBox 4" and sh.has_text_frame:
            # 只替换第一行 (标题), 保留原字体
            tf = sh.text_frame
            p = tf.paragraphs[0]
            if p.runs:
                p.runs[0].text = new_title
                for r in p.runs[1:]:
                    r.text = ""
            else:
                r = p.add_run(); r.text = new_title; set_cjk(r)
            return True
    return False

# 索引(0基): 8=系统架构, 10=系统演示, 11=功能改进, 12=错误总结
set_title(prs.slides[8], "架构与实现")
set_title(prs.slides[10], "实机演示")
set_title(prs.slides[11], "问题与改进 · 功能改进")
set_title(prs.slides[12], "问题与改进 · 问题总结")

# ---------- 2) 新建 3 页 ----------
s_work = new_content_slide(prs, "分工", "模块化分工 · 团队协作与 AI 协同角色", 3)
add_card(s_work, 0.75, 1.78, 5.8, 2.28,
    "数据与特征工程",
    "数据集生成 / 扩容 / 汉化（6300 条、56 领域）\nTF-IDF 特征（1840 维）与相似度矩阵\n内容 + 类别 / 标签 / 目标模型语义融合")
add_card(s_work, 6.85, 1.78, 5.8, 2.28,
    "模型与评测",
    "7 种推荐模型（纯 NumPy 统一接口）\n5 指标 × K=5/10/20 系统性比较评测\nNDCG@10 择优与结果分析")
add_card(s_work, 0.75, 4.28, 5.8, 2.28,
    "服务与前端",
    "service.py REST API（http.server，8022）\nweb/ 前端：实时推荐 / 全文搜索 / 模型切换\n展示网站（design-taste-frontend）")
add_card(s_work, 6.85, 4.28, 5.8, 2.28,
    "AI 协同与质量",
    "语料批量生成与汉化（AI 辅助）\n缺陷定位与根因修复\n语法检查 / 单元测试 / 服务健康检查")
add_text(s_work, 0.75, 6.72, 11.8, 0.3,
    "分工说明：每人负责一条主线，AI 承担语料生成、代码辅助与缺陷定位（详见 AI 协同开发说明）；成员姓名可按实际填写。",
    11, False, MUTED)

s_tool = new_content_slide(prs, "工具链", "从数据到在线服务的完整工具栈 · 全开源 / 标准库优先", 4)
add_card(s_tool, 0.75, 1.78, 3.8, 2.28,
    "语言与运行时", "Python 3.8\n纯标准库 + NumPy 2.x\n无 sklearn / torch / scipy")
add_card(s_tool, 4.78, 1.78, 3.8, 2.28,
    "数据处理", "pandas 语料管理与统计\n自实现 TF-IDF（1840 维）\n词表 / 向量化 / 归一化")
add_card(s_tool, 8.81, 1.78, 3.8, 2.28,
    "建模与训练", "7 模型纯 NumPy\nlogistic MF · NCF GMF+MLP\nAdam 优化 · 统一 fit/recommend")
add_card(s_tool, 0.75, 4.28, 3.8, 2.28,
    "服务与部署", "http.server 标准库 REST\nVBS 看护自愈重启\n工件热加载（output/artifacts）")
add_card(s_tool, 4.78, 4.28, 3.8, 2.28,
    "前端", "HTML / CSS / JS · 无框架\ndesign-taste-frontend\nlocalStorage 持久化自定义")
add_card(s_tool, 8.81, 4.28, 3.8, 2.28,
    "质量与验证", "py_compile / node --check\n单元测试（逻辑断言）\n/api/health · /api/stats 冒烟")
add_text(s_tool, 0.75, 6.72, 11.8, 0.3,
    "工具链要点：全部依赖均为 Python 标准库 + NumPy，前端无框架，保证可复现与可审计；服务带自愈看护，断电/崩溃后自动恢复。",
    11, False, MUTED)

s_ai = new_content_slide(prs, "AI 协同开发说明", "AI 辅助开发 · 分工协作与质量保障", 5)
add_card(s_ai, 0.75, 1.78, 5.8, 1.5,
    "语料生产", "AI 按分类树模板批量生成 / 汉化 6300 条提示词，覆盖 56 个领域。")
add_card(s_ai, 6.85, 1.78, 5.8, 1.5,
    "代码实现", "AI 辅助实现特征工程、7 模型、评测、REST 服务与前端（纯 NumPy）。")
add_card(s_ai, 0.75, 3.46, 5.8, 1.5,
    "缺陷定位", "AI 定位根因并修复：静态副本过期、样式裁切、内存峰值等（见问题与改进）。")
add_card(s_ai, 6.85, 3.46, 5.8, 1.5,
    "迭代改进", "AI 提出并实现领域优先重排、冷启动回退、56 领域演示用户重建。")
add_card(s_ai, 0.75, 5.14, 5.8, 1.5,
    "质量护栏", "每次改动跑语法检查 + 单元测试 + 服务健康检查，人工复核后合入；机器质检 ≠ 艺术验收。")
add_card(s_ai, 6.85, 5.14, 5.8, 1.5,
    "边界与原则", "AI 输出为参考数据，用户需求优先；缺失能力如实报告，不虚构。")
add_text(s_ai, 0.75, 6.72, 11.8, 0.3,
    "说明：AI 协同是开发效率放大器而非黑箱——每条 AI 输出都经人工复核与真实运行验证后合入。",
    11, False, MUTED)

# ---------- 3) 排序: 18 页 -------------
# 当前顺序(0基): 0..14 = 原15页, 15=分工, 16=工具链, 17=AI协同
# 目标: 0,1, [15,16], 2,3,4,5,6,7,8,9,10, [17], 11,12,13,14
perm = [0, 1, 15, 16, 2, 3, 4, 5, 6, 7, 8, 9, 10, 17, 11, 12, 13, 14]
sldIdLst = prs.slides._sldIdLst
ids = list(sldIdLst)
for el in ids:
    sldIdLst.remove(el)
for idx in perm:
    sldIdLst.append(ids[idx])

# ---------- 4) 重新编号页码 ----------
def slide_is_cover(slide):
    for sh in slide.shapes:
        if sh.has_text_frame:
            t = sh.text_frame.text
            if "团队成员" in t or "请多指教" in t or "谢谢" in t:
                return True
    return False

for i, slide in enumerate(prs.slides, 1):
    has_num = False
    for sh in slide.shapes:
        if sh.name == "TextBox 6" and sh.has_text_frame and sh.text_frame.text.strip().isdigit():
            has_num = True
            for p in sh.text_frame.paragraphs:
                for r in p.runs:
                    r.text = str(i)
    # 缺失页码且非封面/致谢页: 补一个
    if not has_num and not slide_is_cover(slide):
        add_text(slide, 12.2, 0.4, 0.7, 0.5, str(i), 16, True, MUTED, align=PP_ALIGN.RIGHT, name="TextBox 6")

# ---------- 5) 数据校正 (同步最新真实数据 results.json / prompts.csv) ----------
# 权威值: 6300 提示词 / 1200 用户 / 59382 交互 / 13546 正向 / 56 领域 / 密度 0.18%
# train/test 正向 10741/2805 ; NDCG@10: UserCF 0.0611 MF 0.0587 NCF 0.0568 Hybrid 0.0419
# ItemCF 0.0360 ContentBased 0.0282 Popularity 0.0075
from pptx.oxml.ns import qn as _qn

def _set_text(shape, text):
    """替换文本框文本, 保留首个 run 的字体样式."""
    tf = shape.text_frame
    lines = text.split("\n")
    ref = None
    p0 = tf.paragraphs[0]
    for r in p0.runs:
        ref = r; break
    # 清掉除第一段外的段落
    for p in list(tf.paragraphs[1:]):
        p._p.getparent().remove(p._p)
    # 清掉第一段的 run
    for r in list(p0.runs):
        r._r.getparent().remove(r._r)
    for i, line in enumerate(lines):
        p = p0 if i == 0 else tf.add_paragraph()
        r = p.add_run(); r.text = line
        if ref is not None:
            if ref.font.size: r.font.size = ref.font.size
            if ref.font.bold is not None: r.font.bold = ref.font.bold
            if ref.font.name: r.font.name = ref.font.name
            try:
                if ref.font.color and ref.font.color.type: r.font.color.rgb = ref.font.color.rgb
            except Exception:
                pass
        set_cjk(r)

def _tb(slide, name):
    for sh in slide.shapes:
        if sh.name == name and sh.has_text_frame:
            return sh
    return None

def _set_cell(cell, text):
    tf = cell.text_frame
    p = tf.paragraphs[0]
    if p.runs:
        p.runs[0].text = text
        for r in p.runs[1:]:
            r.text = ""
    else:
        r = p.add_run(); r.text = text

# --- slide 2 选题背景: 物品/交互数 ---
_tb(prs.slides[1], "TextBox 11") and _set_text(_tb(prs.slides[1], "TextBox 11"),
    "物品 = 提示词（6300 条）\n用户 = 创作者（1200 位）\n反馈 = 评分（59382 条）\n正向 = 评分 ≥ 4\n目标 = Top-K 提示词排序")

# --- slide 5 数据集: 统计块 + 领域分布 ---
s5 = prs.slides[4]
_set_text(_tb(s5, "TextBox 9"), "6300")
_set_text(_tb(s5, "TextBox 15"), "59382")
_set_text(_tb(s5, "TextBox 18"), "13546")
_set_text(_tb(s5, "TextBox 21"), "0.18%")
_set_text(_tb(s5, "TextBox 24"), "56 领域")
_set_text(_tb(s5, "TextBox 25"), "写作/编程/游戏/金融/设计/电商等 56 个领域")
_set_text(_tb(s5, "TextBox 26"), "领域分布（56 个，覆盖创作、开发、设计、金融、法律等方向；展示前 16）")
domain_tiles = [
    "编程开发 444", "游戏开发 282", "数据分析 272", "写作创作 272",
    "市场营销 268", "办公效率 258", "艺术设计 258", "电商运营 252",
    "金融投资 241", "学术研究 240", "教育培训 231", "音乐创作 217",
    "翻译润色 215", "影视娱乐 204", "生活助手 164", "编程 151",
]
for j, txt in enumerate(domain_tiles):
    nm = "TextBox %d" % (28 + 2*j)
    _set_text(_tb(s5, nm), txt)

# --- slide 6 特征工程: 相似度矩阵规模 ---
_set_text(_tb(prs.slides[5], "TextBox 16"),
    "物品向量两两余弦相似度 → content_item_cos（6300×6300），供内容模型使用")

# --- slide 8 评测方案: 切分 ---
_set_text(_tb(prs.slides[7], "TextBox 8"),
    "隐式反馈：rating ≥ 4 记为正向，其余为候选负向；逐用户 80/20 切分（训练正向 10741 / 测试正向 2805）")

# --- slide 9 实验结果: 表格行序 + 数值 + 摘要 ---
s9 = prs.slides[8]
tbl9 = None
for sh in s9.shapes:
    if getattr(sh, "has_table", False):
        tbl9 = sh.table; break
if tbl9 is not None:
    # 行序(0基含表头): 0表头 1UserCF 2MF 3NCF 4ItemCF 5Hybrid 6ContentBased 7Popularity
    # 新序: Hybrid 提到 ItemCF 前
    trs = tbl9._tbl.findall(_qn('a:tr'))
    parent = tbl9._tbl
    parent.remove(trs[5])
    parent.insert(list(parent).index(trs[4]), trs[5])
    new9 = [
        ["UserCF ★", "0.0247", "0.1089", "0.0611", "0.2232", "0.0322"],
        ["MatrixFactorization", "0.0236", "0.1021", "0.0587", "0.2072", "0.0329"],
        ["NCF", "0.0211", "0.0948", "0.0568", "0.1846", "0.0336"],
        ["Hybrid", "0.0190", "0.0764", "0.0419", "0.1678", "0.0204"],
        ["ItemCF", "0.0154", "0.0612", "0.0360", "0.1418", "0.0184"],
        ["ContentBased", "0.0128", "0.0491", "0.0282", "0.1149", "0.0141"],
        ["Popularity", "0.0026", "0.0126", "0.0075", "0.0243", "0.0046"],
    ]
    for ri, row in enumerate(new9, 1):
        for ci, val in enumerate(row):
            _set_cell(tbl9.cell(ri, ci), val)
_set_text(_tb(s9, "TextBox 10"),
    "★ 最优：UserCF，NDCG@10 = 0.0611。深度模型（MF 0.0587、NCF 0.0568）约为流行度基线（0.0075）的 8 倍，并与 UserCF 竞争——重训练后效果显著优于基线，满足工程指引（二）。")

# --- slide 10 结果分析 ---
_set_text(_tb(prs.slides[9], "TextBox 4"),
    "① 协同过滤与深度模型显著优于基线：UserCF / MF / NCF 的 NDCG@10 均在 0.05 以上，流行度基线仅 0.0075。\n\n"
    "② 深度学习与协同过滤竞争：MF（0.0587）与 NCF（0.0568）紧追 UserCF（0.0611），隐因子表征能捕捉用户-提示词交互的潜在结构。\n\n"
    "③ 纯内容模型偏弱（0.0282）：提示词推荐更依赖「谁喜欢什么」的协同信号，而非单纯文本相似。\n\n"
    "④ 工程意义：重训练后最佳模型（UserCF）约为基线的 8 倍，达到「重新训练且效果更好」要求。")

# --- slide 11 架构与实现: 数据规模 + 切分 ---
s11 = prs.slides[10]
_set_text(_tb(s11, "TextBox 11"), "data_gen.py\n6300/1200/59382")
_set_text(_tb(s11, "TextBox 43"),
    "评分 ≥ 4 记为正向，逐用户 80/20 切分，训练/测试正向 10741/2805")

# --- slide 13 实机演示: 说明 ---
_set_text(_tb(prs.slides[12], "TextBox 14"),
    "演示即真实推荐引擎：切换模型即切换在线部署算法，结果来自服务端训练好的参数；演示区搜索框支持全文检索，命中即展开复制。\n"
    "数据与指标来自同一份 6300 提示词 / 1200 用户 / 59382 交互的真实工件，非静态占位。")

# --- slide 15 问题与改进·功能改进: 表格 ---
s15 = prs.slides[14]
tbl15 = None
for sh in s15.shapes:
    if getattr(sh, "has_table", False):
        tbl15 = sh.table; break
if tbl15 is not None:
    _set_cell(tbl15.cell(1, 2), "6300 / 1200 / 59382（+152% / +71% / +59%）")
    _set_cell(tbl15.cell(2, 2), "全中文：56 领域，编程开发细分到 Python/C/C++/Java/Go")
    _set_cell(tbl15.cell(5, 1), "流行度基线 NDCG@10 = 0.0075")
    _set_cell(tbl15.cell(5, 2), "UserCF 0.0611、MF 0.0587（≈8× 基线）")
_set_text(_tb(s15, "TextBox 9"),
    "改进主线：从「能跑通」到「可交付」。\n"
    "• 数据扩容与汉化让推荐真正贴合中文提示词场景；特征改进让内容表征从「用词相近」升级为「场景相近」。\n"
    "• 重训练使最佳模型（UserCF）达到流行度基线的约 8 倍；在线服务与前端二次开发让研究结果变成可操作的产品。")

# --- slide 17 总结与展望 ---
s17 = prs.slides[16]
_set_text(_tb(s17, "TextBox 8"),
    "完成内容：\n"
    "• 数据扩容与汉化：6300 提示词 / 1200 用户 / 59382 交互，56 领域全中文，编程开发细分到 Python/C/C++/Java/Go\n"
    "• 模型性能比较研究：7 模型 × 5 指标 × K=5/10/20，纯 NumPy 实现，NDCG@10 择优\n"
    "• 重训练效果更好：最佳模型（UserCF）NDCG@10 ≈ 流行度基线 8 倍\n"
    "• 二次开发在线服务：REST + 模型在线切换 + 展示网站（design-taste-frontend）")
tbl17 = None
for sh in s17.shapes:
    if getattr(sh, "has_table", False):
        tbl17 = sh.table; break
if tbl17 is not None:
    _set_cell(tbl17.cell(2, 1), "最佳模型 UserCF NDCG@10 ≈ 8× 基线，MF/NCF 与 UserCF 竞争")
    _set_cell(tbl17.cell(4, 1), "6300/1200/59382，56 领域全中文")

def _repl(shape, old, new):
    for p in shape.text_frame.paragraphs:
        for r in p.runs:
            if old in r.text:
                r.text = r.text.replace(old, new)

# --- TF-IDF 维度 1840 -> 4214 (实际 tfidf.npy 形状) ---
for si, nm in [(2, "TextBox 12"), (3, "TextBox 16"), (5, "TextBox 12"), (10, "TextBox 16")]:
    _sh = _tb(prs.slides[si], nm)
    if _sh is not None:
        _repl(_sh, "1840", "4214")
if tbl15 is not None:
    _set_cell(tbl15.cell(3, 2), "TF-IDF 4214 维 + 类别/标签/目标模型高权重融合")

# --- slide 16 问题总结: 静态副本过期 修复列 ---
s16 = prs.slides[15]
tbl16 = None
for sh in s16.shapes:
    if getattr(sh, "has_table", False):
        tbl16 = sh.table; break
if tbl16 is not None:
    _set_cell(tbl16.cell(1, 3), "全站同步为 6300/1200/59382（与训练产物同源）")

prs.save(DST)
print("saved:", DST)
print("slides:", len(prs.slides.__iter__.__self__._sldIdLst) if False else len(prs.slides._sldIdLst))
