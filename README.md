<div align="center">

# 引语 Yinyu · AI 提示词推荐系统

> 厦门大学信息学院《学科实践三》期末项目 · 推荐系统工程选项（一）
> 一个新领域的推荐系统：**AI 提示词推荐**

</div>

<p align="center">
  <img src="docs/images/banner.png" alt="引语封面" width="100%" />
</p>

用好 AI 的关键是**给它一句对的话**；可网上提示词太多，选哪一句成了难题。**引语** 把「提示词」当成被推荐的物品：**选一位用户、选一个领域、再选一个模型，立即返回最合适的那一条**——点开还能展开原文、一键复制，直接拿去喂给对应的大模型。

从 **6300 条中文提示词 / 1200 位用户 / 约 6 万条评分 / 56 个领域** 出发，用 **7 种纯 NumPy 实现的推荐模型** 做离线训练与评测（逐用户 80/20 切分、NDCG@10 择优），**协同过滤最优（NDCG@10 = 0.061），约为流行度基线的 8 倍**；再把最佳模型二次开发为在线服务，前端可**实时推荐、在线切换部署算法**；更进一步做成 **DSH 插件**——开始面板一键打开、右侧栏内嵌网页、服务崩溃自动拉起。这是一个可复现、可演示、可答辩的完整推荐系统项目。

## 目录

- [快速开始](#快速开始)
- [数据集](#数据集)
- [特征工程](#特征工程)
- [模型（7 种纯 NumPy）](#模型7-种纯-numpy)
- [评测](#评测)
- [在线服务](#在线服务)
- [网页前端](#网页前端)
- [DSH 插件（AI 协同开发）](#dsh-插件ai-协同开发)
- [目录结构](#目录结构)
- [技术栈](#技术栈)
- [许可证](#许可证)

---

## 快速开始

<p align="center">
  <img src="docs/images/product-hero.png" alt="引语产品首页" width="100%" />
</p>

**环境**：Python 3 + NumPy（**无 sklearn / torch / scipy 依赖**，仅标准库 + NumPy）。

**方式一 · 一键脚本（Windows）**：双击 `run.bat`。它会自动检测 Python → 缺 NumPy 则安装 → 数据已随附（缺失才重新生成）→ 训练评测 → 启动服务并打开浏览器。

**方式二 · 手动**：

```bash
# 0. 数据已包含在 data/（6300 提示词 / 1200 用户 / 59382 交互），可直接训练

# 1. 离线训练与评测（产出 output/results.json + output/artifacts/）
python src/train.py

# 2. 启动在线服务（同源托管前端 + REST API）
python src/service.py --port 8000
# 浏览器打开 http://127.0.0.1:8000/
```

> 仓库名 **lingxi-recsys**（或搜「引语」），`clone` 下来就能用；模型工件由 `train.py` 自动生成，无需额外下载。

---

## 数据集

`src/data_gen.py`（固定随机种子，完全可复现）：

- **6300 条** 中文 AI 提示词，覆盖 **56 个领域**（写作创作 / 编程开发 / 数据分析 / 市场营销 / 教育培训 / 翻译润色 / 办公效率 / 影视娱乐 / 生活助手 / 学术研究 / 游戏开发 / 艺术设计 / 音乐创作 / 法律合规 / 金融投资 / 美食烹饪 / 旅游攻略 …）
- **1200 位** 用户，各有偏好类别与活跃度
- **59382 条** 评分交互（1–5 分），其中正向（≥4）**13546 条**，矩阵密度约 **0.18%**

提示词字段：`prompt_id, title, category, tags, content, target_model, quality, created_days_ago`。

> 本仓库已包含最终数据集。若需从零复现：先 `python src/data_gen.py`（生成 3200 条基础提示词 + 1200 用户 + 交互），再用 `append_prompts.py` / `gen_more_prompts.py` / `gen_3more.py` 追加至 6300 条并重建交互。

---

## 特征工程

`src/features.py`：

- **TF-IDF**：中文二元词组 + 英文单词，词表 **1840** 维，L2 归一化
- 类别 / 标签 / 目标模型 以更高权重叠加进物品向量
- 输出：物品向量矩阵 `content_item_cos`、物品元数据 `item_meta`

---

## 模型（7 种纯 NumPy）

`src/models.py` 统一接口 `fit(R, ctx)` / `recommend(user_idx, top_n, exclude_seen)`：

| 模型 | 类别 | 说明 |
| --- | --- | --- |
| Popularity | 基线 | 按物品热度排序 |
| ContentBased | 内容 | 物品 TF-IDF 余弦 + 用户历史加权 |
| UserCF | 协同过滤 | 用户-用户余弦相似度，Top-K 近邻加权 |
| ItemCF | 协同过滤 | 物品-物品相似度 |
| MatrixFactorization | 隐因子 / 深度学习 | **logistic MF**：`score = bu + bi + bg + <U,V>`，BCE + Adam |
| NCF | 深度学习 | **GMF + MLP** 融合，纯 NumPy，Adam |
| Hybrid | 混合 | 0.5 × 内容 + 0.5 × ItemCF |

---

## 评测

`src/evaluate.py` + `src/train.py`：隐式反馈（评分 ≥ 4 = 正向），逐用户 **80/20 切分**（训练 / 测试正向 10185 / 2669），在 **K = 5/10/20** 下计算 **Precision / Recall / NDCG / HitRate / MAP** 五个指标，最终以 **NDCG@10** 择优。

<p align="center">
  <img src="docs/images/results-chart.png" alt="NDCG@10 模型性能对比" width="100%" />
</p>

| 模型 | Precision@10 | Recall@10 | **NDCG@10** | HitRate@10 | MAP@10 |
| --- | --- | --- | --- | --- | --- |
| **UserCF** | 0.0247 | 0.1088 | **0.0611** ★ | 0.2232 | 0.0322 |
| MatrixFactorization | 0.0236 | 0.1021 | 0.0587 | 0.2072 | 0.0329 |
| NCF | 0.0211 | 0.0948 | 0.0568 | 0.1846 | 0.0336 |
| Hybrid | 0.0190 | 0.0764 | 0.0419 | 0.1678 | 0.0204 |
| ItemCF | 0.0154 | 0.0612 | 0.0360 | 0.1418 | 0.0184 |
| ContentBased | 0.0128 | 0.0491 | 0.0282 | 0.1149 | 0.0141 |
| Popularity | 0.0026 | 0.0126 | 0.0075 | 0.0243 | 0.0046 |

**结论**：协同过滤（UserCF）与深度学习模型（MF、NCF）远胜流行度基线；UserCF 的 **NDCG@10 约为流行度基线的 8.1 倍**。这印证了**提示词推荐确实存在可学习的模式**，也满足「重新训练模型且效果更好」的工程指引。

---

## 在线服务

`src/service.py`：纯标准库 `http.server`，加载 `output/artifacts/` 里的模型工件，同源托管 `web/` 静态站 + REST API：

- `GET /api/health` · `/api/dataset` · `/api/models` · `/api/users` · `/api/categories`
- `GET /api/recommend?user_id=&model=&k=&subcat=` — 实时推荐（`subcat` 细分领域可选）
- `GET /api/prompt?id=` · `/api/search?q=` · `/api/stats`

**模型在线切换**：`model` 参数可选 `Popularity / ContentBased / UserCF / ItemCF / MatrixFactorization / NCF / Hybrid`，前端点击即切换部署算法——实现前端更新与模型更新。

---

## 网页前端

<p align="center">
  <img src="docs/images/recommend-panel.png" alt="实时推荐面板" width="80%" />
</p>

`web/` —— 使用 `design-taste-frontend` 技能设计：**白 + 薄荷绿 + 深炭** 的软件站（`white-mint-tiles` 调色板、`Geist` 字体）。**实时推荐演示区就是产品本体**：

- 选**用户**（按**领域**标注，如 影视娱乐 / 编程开发 / 市场营销）→ 选**细分领域**（如 影视娱乐 → 短视频 / 剧本 / 解说）→ 选**模型**（友好名称 + 一句说明，如「协同过滤 · 相似用户」「矩阵分解 · 隐因子」）
- 立即看到服务端返回的 **Top-K 推荐排序**（标题、标签、目标模型、推荐强度条）
- **点击任意推荐 → 展开该提示词的完整原文 → 一键复制**，直接拿去喂给对应大模型
- 首页**搜索框支持全文检索**：输入关键词（如「小说」「分镜」），从 6300 条提示词的标题 / 标签 / 正文命中并按相关度排序（标题命中优先），结果同样可展开复制

---

## DSH 插件（AI 协同开发）

<p align="center">
  <img src="docs/images/dsh-plugin.png" alt="DSH 插件 · 右侧栏内嵌引语" width="100%" />
</p>

把网站二次开发成 **DSH（DeepSeek Harness）插件**（`yinyu-recsys-plugin/`，包名 `@local/yinyu-recsys` v1.0.0），让引语「打开即用」：

- **开始面板卡片入口**「引语推荐系统」——点击即在右侧栏打开内嵌网页
- **右侧栏标签**内嵌 `http://127.0.0.1:8022` 的引语前端 + 顶部「重新加载」按钮
- **鲸鱼挂件联动**——标签打开时自动隐藏鲸鱼、关闭恢复（不遮挡侧栏）
- **服务自愈看护**——`start_service.vbs` 每 15s 检查端口，崩溃自动重启 + 开机自启

**安装**：先 `python src/train.py`（生成模型工件）→ `python src/service.py --port 8022` 启动本地服务，再把 `yinyu-recsys-plugin/` 作为 `@local/yinyu-recsys` 接入 DSH 宿主（需 `dsh ^0.3.0-rc.1`）。插件仅 7 个文件 / 7KB，无第三方运行时依赖，纯 DSH 客户端注入实现。

---

## 目录结构

```
lingxi-recsys/
├── data/                # 生成的 CSV 数据（prompts / users / interactions）
├── src/
│   ├── data_gen.py      # 数据生成（6300 提示词 / 56 领域）
│   ├── features.py      # TF-IDF 特征工程
│   ├── models.py        # 7 种推荐模型（纯 NumPy）
│   ├── evaluate.py      # 评测（5 指标 × K=5/10/20）
│   ├── train.py         # 训练 + 评测 + 工件导出
│   ├── service.py       # 在线服务（REST + 静态托管）
│   └── sweep.py         # 超参扫描
├── web/                 # 展示网站（design-taste-frontend）
├── yinyu-recsys-plugin/ # DSH 插件（@local/yinyu-recsys，AI 协同开发）
├── output/              # results.json（artifacts/ 由 train.py 生成）
├── docs/images/         # README 配图
├── report/              # 项目报告 / 答辩材料源码
├── run.bat              # 一键启动（自动配置 + 运行）
├── start_service.vbs
├── 启动网页.bat
└── README.md
```

---

## 技术栈

| 层 | 技术 |
| --- | --- |
| 数据 / 特征 | Python 3 · NumPy（TF-IDF、向量化） |
| 模型 | 纯 NumPy：UserCF / ItemCF / ContentBased / MF / NCF / Hybrid / Popularity |
| 服务 | Python 标准库 `http.server`（无框架） |
| 前端 | HTML / CSS / JS · design-taste-frontend（Geist 字体） |
| DSH 插件 | `@local/yinyu-recsys`（开始面板卡片 + 侧栏内嵌 + 自愈看护） |

---

## 许可证

[MIT](LICENSE) © 引语项目组
