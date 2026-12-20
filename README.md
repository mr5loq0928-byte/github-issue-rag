# GitHub Issue 助手

问一个技术问题 → **实时搜 GitHub 上某个仓库的 issue** → 大模型基于搜到的 issue 给出带引用来源的回答。

> v0.2：已移除早期「本地 300 条索引（向量 + BM25）」版本，只保留实时检索版。
> 旧版完整代码保留在 git 分支 `backup/local-rag`（tag `backup-local-rag-v0.1`）。

## 能做什么

- **实时检索**：用户提问时才去 GitHub 搜（`/search/issues`）——不建索引、不预存数据
- **带引用的回答**：每个结论标 `[#编号]`，返回 `sources`（issue 编号 + GitHub 链接，可点开核对）
- **可按次指定仓库**：请求里传 `repo`；不传就用 `.env` 的 `RAG_REPO`
- **HTTP 服务**：`POST /ask`、`GET /health`，自带 `/docs` 页面可以直接点按钮测

## 流程

```
POST /ask  {"question": "...", "top_k": 5, "repo": "pallets/flask"}
   │
   ▼  api.py → answer_live(question, top_k, repo)
① to_keywords(question)        ChatTongyi(qwen-plus) → 3~8 个英文搜索词
② search_issues(keywords, k, repo)
     GitHub GET /search/issues
     q = repo:{repo} is:issue -label:"rejected AI" {keywords}
     → 最相关的 top_k 条 issue
③ 一条都没有 → {"answer": "没有找到相关讨论", "sources": []}
④ build_context
     每条 issue → "[#编号] 标题\n正文[:1500]"
     再拉它的评论 → _looks_useful 挑 1 条（含 /pull/、fixed in、代码块…）
⑤ ChatTongyi(qwen-max).invoke(PROMPT.format(question, context))
⑥ return {"answer": ..., "sources": [{"issue": n, "url": "https://github.com/{repo}/issues/{n}"}]}
```

## 快速开始

```powershell
# 1. 依赖（Python 3.14 的 venv 里已装好）
pip install -r requirements.txt

# 2. 建 .env（参考 .env.example），填：
#    GITHUB_TOKEN=你的 GitHub token（只需读公开仓库）
#    DASHSCOPE_API_KEY=阿里云百炼 key
#    RAG_REPO=fastapi/fastapi     （不传 repo 时的默认仓库）

# 3. 起服务（在项目根）
python -m uvicorn src.issue_rag.api:app --reload
# 浏览器打开 http://127.0.0.1:8000/docs
```

**不需要**：向量库、embedding、build_index —— 这一版没有任何离线构建步骤。

## 请求示例

`POST /ask`

```json
{"question": "Flask 里 request.get_json 返回 None 怎么办", "top_k": 3, "repo": "pallets/flask"}
```

返回：

```json
{
  "answer": "……",
  "sources": [{"issue": 1445, "url": "https://github.com/pallets/flask/issues/1445"}]
}
```

- `top_k`：搜几条 issue（也是最终 sources 的条数）
- `repo`：`owner/repo`；不传用 `RAG_REPO`。目标仓库要开启 Issues（如 `django/django` 用 Trac，GitHub 搜不到）
- `question` 为空 → 400；`repo` 格式不对 → 400

## 目录结构

```
github-issue-rag/
├── src/issue_rag/
│   ├── api.py                     # FastAPI：POST /ask、GET /health
│   ├── generation/answer_live.py  # to_keywords / search_issues / build_context / answer_live + PROMPT
│   └── github/client.py           # GitHubClient：_get / list_comments / search_issues
├── docs/                          # 旧版（本地索引版）的操作手册，历史资料
├── README.md   requirements.txt   .env.example
```

## 用的东西

- 库：`fastapi` `uvicorn` `pydantic` `python-dotenv` `langchain-community`（`ChatTongyi`）`dashscope` `httpx`
- 外部服务：GitHub REST API（`/search/issues`、`/repos/{repo}/issues/{n}/comments`）、阿里云百炼（`qwen-plus` 抽关键词、`qwen-max` 回答）
- 网络：这台机器直连 GitHub 不通，需要开代理

## 评估（实时检索 · 命中率）

**数据**：`data/eval_live.json` —— 30 道题，**从 GitHub 真实 issue 随机抽样**：
`fastapi/fastapi`，`state=closed`，排除 `rejected AI`；按 `created` 倒序取最近 300 条，随机种子 42，抽 30 条。
**问题 = issue 标题原文**（真实用户写的）；**标准答案 = 该 issue 自己的编号**。
生成脚本：`scripts/make_eval_live.py`。

**评分**：`scripts/eval_live.py` —— 对每题只跑 `to_keywords → search_issues`（不调 qwen-max），
看 expected_issue 在不在前 5 条里。

| 指标 | 值 | 定义 |
|---|---|---|
| 题数 | 30 | |
| 命中率 | **70%~73%（21~22/30）** | expected_issue 在前 5 条 sources 里 |
| 首位命中 | **60%~63%（18~19/30）** | expected_issue 是第 1 条 |
| MRR | **0.644~0.678** | 每题 RR = 1/排名（没进前 5 = 0），所有题 RR 的平均 |

（两次运行略有不同：qwen-plus 抽关键词有随机性 → 命中率 70% ↔ 73%、MRR 0.644 ↔ 0.678）

**局限**：题面是 issue 标题原文（关键词齐全 → 偏容易）；**只测检索、不测回答对不对**；30 题样本较小。

### 拒答题（拒答率）

`data/eval_refuse.json` —— 10 道「应拒答」题（完全无关 / 别家的事 / 仓库里没有的）。
`scripts/eval_refuse.py` —— 走完整 `answer_live` 链路，判据：`sources` 为空 **或** `answer` 含「没有找到相关讨论」。

| 指标 | 值 |
|---|---|
| 拒答题数 | 10 |
| 拒答率 | **100%（10/10）** |

注意：这 10 题都是「answer 里说了没有找到相关讨论」——虽然 `sources` 非空（搜到了不相关 issue，但模型没照着编）。
这组题都明显无关（偏容易）。**该拒答时拒答了；该找到时命中率 73%。两个方向都有数了。**

### faithfulness（回答有没有依据）

`scripts/eval_faithfulness.py` —— 让 qwen-plus 当**裁判**：把 `question + context + answer` 给它，
判「answer 是否忠实于 context（有没有编）」。`answer_live(..., return_context=True)` 会把 context 一并返回。
先评前 10 题：

| 指标 | 值 |
|---|---|
| 判定题数 | 10 |
| faithfulness 率 | **70% ~ 90%（两次运行：7/10 与 9/10）** |

**两次结果不同** —— 裁判（qwen-plus）和回答（qwen-max）都有随机性，同一批题跑两次结果会变。
局限：裁判也会看走眼（未人工核对）；faithfulness ≠ 正确率（有依据 ≠ 是对的）。

## 已知局限 / TODO

- **GitHub 搜索是关键词匹配**：`to_keywords` 抽得好不好，直接决定能不能搜到。
  搜到 0 条时有**两级兜底**：① 用 `OR` 连关键词再搜（放宽 AND 过严）② 再用原问题搜（中文 issue）
- 只覆盖“该仓库的 Issues 区”；issue 不在 GitHub 上的仓库搜不到
- GitHub search 限速 30 次/分钟；遇 403 直接抛 `RuntimeError` → API 返回 502
- 评估测了：检索命中 / 拒答 / faithfulness（有依据吗）；**没测「回答是否正确」**

## 已经做过的优化（O1–O7）

| # | 内容 | commit |
|---|---|---|
| O1 | logging：basicConfig + answer_live 打点 | 76daa00 |
| O2 | answer_live 异常 → HTTP 502 + detail | 51f9585 |
| O3 | top_k 约束 `Field(ge=1, le=10)` | 82b20ee |
| O4 | `to_keywords` 加 `@lru_cache(128)` | ad503b7 |
| O5 | KEYWORD_PROMPT 去重、3~5 个词 | ecf128d |
| O6 | GitHub 403 不再 sleep(60) | 8c42eee |
| O7 | pytest 6 个测试 + CI（绿） | bd2f372 / 9ee6371 |

## 备份

```text
git branch backup/local-rag      ← 本地索引版全部代码（hybrid.py、answer.py、eval.py、chunks 数据）
git tag    backup-local-rag-v0.1
```
