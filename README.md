# GitHub Issue 助手（GitHub Issue RAG）

把 `fastapi/fastapi` 的历史 issue 做成一个可问答的助手：用大白话描述你遇到的报错，系统找出最相关的 issue 讨论，返回带来源链接的回答。有两种模式：**实时搜 GitHub（默认 `/ask`）** 或**本地 300 条索引（`/ask-local`）**。

## 能做什么

- **混合检索**：Chroma 向量检索（语义）+ BM25 关键词检索，用 RRF 融合后取 top 5
- **带引用的回答**：qwen-max 只依据检索到的片段回答，返回 `sources`（issue 编号 + GitHub 链接，可点开核对原文）
- **HTTP 服务**：`POST /ask`、`GET /health`，自带 `/docs` 页面可以直接点按钮测
- **自动评估**：18 道题，已有「命中率」「首位命中」两个指标

## 两种检索模式

| 接口 | 模式 | 怎么检索 | 覆盖 |
|---|---|---|---|
| `POST /ask` | **实时（默认）** | 问题 → qwen-plus 抽英文关键词 → GitHub `/search/issues` → 拉这几条 issue 的评论 → 拼上下文 → qwen-max 回答 | GitHub 上 **全量** fastapi issue（3566 条，最新） |
| `POST /ask-local` | 本地索引 | 300 条 issue → 4118 chunks → 向量 + BM25 → RRF → top 5 → qwen-max | 本地 300 条（停在拉取那天） |

- 实时模式代码：`src/issue_rag/generation/answer_live.py`（每次问答 1 次 search + top_k 次评论请求，**不需要建索引**）
- 本地模式代码：`answer.py` + `retrieval/hybrid.py`；**18 题评估评的是这一路**

**实时模式支持按次指定仓库**（不传就用 `.env` 的 `RAG_REPO`）：

```json
{"question": "upload file 422", "top_k": 3, "repo": "pallets/flask"}
```

`repo` 必须是 `owner/repo` 格式；目标仓库要开启 Issues（如 `django/django` 的 issue 在 Trac 上，GitHub 搜不到 → 0 条）。

## 架构

```
GitHub API  ──search/issues?is:issue──▶  data/raw/issues.json + comments.json
                                                │
                             clean.py（剔除 PR、截断正文、标记答案评论）
                                                ▼
                       data/processed/issues.jsonl（300 条）
                                                │
                             chunks.py（按空行切分，每段前面拼上 issue 标题）
                                                ▼
                       data/processed/chunks.jsonl（4118 个片段）
                                         │                       │
                                  build_index.py            BM25（内存）
                                         ▼                       │
                         Chroma 向量库（text-embedding-v4）        │
                                         │                       │
用户问题 ──▶ vector_search(20) ───────────┴───▶ bm25_search(20) ──┘
                            │
                            ▼
                   rrf_fusion → top 5 片段 → 拼进提示词 → qwen-max → answer + sources
```

## 数据

| 项 | 值 |
|---|---|
| 仓库 | `fastapi/fastapi`（`RAG_REPO` 可改） |
| issue | 300 条（`/search/issues`，`is:issue state:closed`，0 条 PR） |
| 评论 | 44 条，分属 19 条 issue |
| 判定为「答案」的评论 | 14 条（`is_answer_comment`：维护者 + 正文 ≥ 50 字） |
| chunks | 4118 条（body 4104 + answer 14），平均 186 字 |
| 向量 | `text-embedding-v4`，Chroma 1.5.9，collection `issues`，库在 `D:\chroma_data\github_issue_rag` |
| 生成模型 | `qwen-max` |

## 指标（v0.1）

| 指标 | 值 | 定义 |
|---|---|---|
| 题数 | 18 | 13 道（issue 标题改写的中文问法）+ 5 道（更口语的难例） |
| 命中率 | **100%（18/18）** | 标准答案 issue 出现在 `sources` 前 5 条内 |
| 首位命中 | **100%（18/18）** | 标准答案 issue 排在 `sources` 第 1 条 |
| 正确率 | — | 无 `expected_keywords`，算不了 |
| 拒答率 | — | 无 `should_refuse` 的题，算不了 |

### 这些数字的局限（必读）

- **样本只有 18 题**：错 1 题命中率就掉 6 个点，统计上不稳定
- **未做时间切分（开卷）**：评估用的 issue 本身也在索引里，分数偏乐观
- **题目由 issue 标题改写**：虽然换成了中文口语，仍保留了不少技术词（`get_logger`、`SSE`…）
- **`is_answer` 规则过宽**：14 条「答案」评论里有 **8 条是「请按模板提问 / 违反规则」的维护者回复**，不是真正解法 → answer 片段有噪声，也导致「正确率」没有可靠的对照答案
- 指标只说明「**找没找到相关 issue**」，**不说明「答得对不对」**

## 快速复现

```powershell
# 1. 依赖（Python 3.14 的 venv 里已装好）
pip install -r requirements.txt

# 2. 配 .env（参考 .env.example）
#    GITHUB_TOKEN / RAG_REPO / RAG_TOP_K / DASHSCOPE_API_KEY

# 3. 在项目根执行：拉数据 → 清洗 → 切分 → 建索引
python -m scripts.fetch_data
python -m src.issue_rag.build.clean
python -m src.issue_rag.build.chunks
python -m scripts.build_index

# 4. 起服务
python -m uvicorn src.issue_rag.api:app --reload
#    浏览器打开 http://127.0.0.1:8000/docs

# 5. 评估
python -m scripts.eval
```

**只用实时模式（`/ask`）的话，第 3 步可以跳过**（不用拉数据、不用建索引）——配好 `.env` 直接起服务就行。

**注意**：向量库目录在 `src/issue_rag/retrieval/hybrid.py` 的 `CHROMA_DIR` 常量里写死为 `D:\chroma_data\github_issue_rag`，换机器要改。
（Chroma 1.5.9 在 Windows 上遇到中文路径会写不出 HNSW 索引文件 → `Error loading hnsw index`，详见 `docs/` 手册附录 C。）

## 目录结构

```
github-issue-rag/
├── src/issue_rag/
│   ├── github/client.py             # GitHub API 客户端（search_issues / list_comments）
│   ├── build/clean.py               # 清洗
│   ├── build/chunks.py              # 切分 + 拼标题
│   ├── retrieval/hybrid.py          # 向量检索 + BM25 + RRF
│   ├── generation/answer.py         # 提示词 + answer()
│   └── api.py                       # FastAPI 接口
├── scripts/
│   ├── fetch_data.py                # 拉 issue + 评论
│   ├── build_index.py               # 批量写 Chroma
│   ├── make_eval.py                 # 从 issues.jsonl 造评估题
│   └── eval.py                      # 评分（命中率 / 首位命中）
├── data/
│   ├── raw/          (gitignore)    # API 原始 JSON
│   ├── processed/                   # issues.jsonl + chunks.jsonl
│   └── eval.json                    # 18 道评估题
├── docs/                            # 详细操作手册（讲解版 v3）
└── check_retrieval.py / test_github.py  # 一次性验证脚本
```

## 已知问题 / TODO

- [ ] `is_answer` 规则过宽（8/14 是模板回复）→ 缺少真正的「答案」片段
- [ ] 正确率、拒答率未实现（需补 `expected_keywords` 和 refuse 题）
- [ ] 未按 `created_at` 做时间切分（防评估集泄漏）
- [ ] 数据量小：300 issue / 44 评论 / 14 条 is_answer
- [ ] `answer()` 每次新建 `Searcher`（重读 4118 条 + 重建 BM25），可改全局只建一次
- [ ] chunks 偏碎（4118 条，平均 186 字）
- [ ] 没有 `tests/`、没有 `pyproject.toml` → `.github/workflows/ci.yml` 暂未启用

## 踩坑记录（详见 docs/ 手册附录 C）

- Chroma 1.5.9 在 Windows 的**中文路径**下写不出 hnsw 索引 → 向量库放 `D:\chroma_data\github_issue_rag`
- 相对路径跟着**工作目录**走（不是脚本位置）→ 一律用 `Path(__file__).resolve().parents[n]` 拼绝对路径
- GitHub 列表接口会把 **PR 也当 issue** 返回（300 条里 289 条 PR）→ 改用 `/search/issues` + `is:issue`
- 每个入口脚本都要 `load_dotenv()`（`DASHSCOPE_API_KEY` 在 `.env` 里）
- `json.dump` 要传文件对象，拼字符串用 `json.dumps`；`jsonl` 每行末尾要 `+ "\n"`
