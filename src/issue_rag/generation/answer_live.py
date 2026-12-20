"""实时检索版回答：用户提问时才去 GitHub 上搜 issue。

流程：
  中文问题 → 小模型转英文关键词 → GitHub /search/issues → 拉这几条的评论
  → 拼上下文 → qwen-max → 带引用的回答

与 answer.py（本地 300 条离线索引 + 向量/BM25）不同：
  - 不查本地向量库，覆盖 GitHub 上该仓库全量 issue，永远最新
  - 每次问答多花 1 次 search + top_k 次评论请求
  - repo 可以按次传（不传就用 .env 里的 RAG_REPO）
"""

import logging
import time
import os
from functools import lru_cache
from dotenv import load_dotenv
from langchain_community.chat_models import ChatTongyi

from src.issue_rag.github.client import GitHubClient

load_dotenv()

logger = logging.getLogger("issue_rag")

TOKEN = os.environ["GITHUB_TOKEN"]
REPO = os.environ.get("RAG_REPO", "fastapi/fastapi")

PROMPT = """你是 GitHub issue 检索助手。只依据下面提供的 issue 片段回答用户问题。
 
规则：
1. 只使用片段内容，不要补充你自己的知识。
2. 每个结论后标注来源编号，格式：[#1234]。
3. 片段信息不足时，直接回答“没有找到相关讨论”，不要猜测。
4. 片段显示问题未解决时，明确说明“该问题目前没有明确解决方案”。
5. 如果片段显示该 issue 被拒绝 / 未计划（not planned）/ 无法复现，要如实告诉用户“该 issue 被标记为……，其内容仅供参考”。
6. 用中文回答，简洁分点
 
用户问题：{question}
检索到的片段：{context}"""

KEYWORD_PROMPT = """把下面这个技术问题改写成 3~5 个适合在 GitHub issue 里搜索的英文关键词。
要求：只输出关键词，空格分隔；不要引号、不要解释；不要重复同一个词。


问题：{question}"""

_TEMPLATE = ("issue template", "follow the rules", "issue draft", "follow repository rules")
_SOLUTION_HINTS = ("/pull/", "fixed in", "fixed by", "should be fixed",
                   "released in", "should be solved")


@lru_cache(maxsize=16)
def _client_for(repo: str) -> GitHubClient:
    """每个 repo 建一个 client（带连接池），最多缓存 16 个。"""
    return GitHubClient(token=TOKEN, repo=repo)

@lru_cache(maxsize=128)
def to_keywords(question: str) -> str:
    """用一个小模型把中文问题翻成 GitHub 搜索关键词。"""
    model = ChatTongyi(model="qwen-plus")
    reply = model.invoke(KEYWORD_PROMPT.format(question=question))
    return " ".join(reply.content.split())[:200]


def search_issues(keywords: str, k: int = 3, repo: str | None = None) -> list[dict]:
    """GitHub 搜索（默认按相关度）。只搜 is:issue，天然不含 PR。"""
    repo = repo or REPO
    res = _client_for(repo)._get(
        "/search/issues",
        q=f'repo:{repo} is:issue -label:"rejected AI" {keywords}',
        per_page=k,
    )
    return res.get("items", [])


def _looks_useful(body: str) -> bool:
    """评论里有没有'解法'的迹象：PR 链接 / 修复措辞 / 代码块。"""
    low = (body or "").lower()
    if any(t in low for t in _TEMPLATE):        # 模板/规则提醒不算
        return False
    return any(h in low for h in _SOLUTION_HINTS) or "```" in low


def build_context(issues: list[dict], repo: str | None = None) -> str:
    """把 issue 标题+正文 和 有用评论 拼成给模型的上下文。"""
    repo = repo or REPO
    client = _client_for(repo)
    blocks: list[str] = []
    for it in issues:
        body = (it.get("body") or "").strip()[:1500]
        blocks.append(f"[#{it['number']}] {it['title']}\n{body}")
        try:
            comments = client.list_comments(it["number"])
        except Exception:
            comments = []
        for c in comments[:20]:
            text = (c.get("body") or "").strip()
            if text and _looks_useful(text):
                blocks.append(f"[#{it['number']}] 评论：{text[:1200]}")
                break
    return "\n\n".join(blocks)


def answer_live(question: str, top_k: int = 3, repo: str | None = None,
                return_context: bool = False) -> dict:

    """实时检索版 answer()，返回结构与原 answer() 相同：{answer, sources}。

    repo 不传就用 .env 里的 RAG_REPO（fastapi/fastapi）。
    """
    t0 = time.perf_counter()
    repo = repo or REPO
    logger.info("ask repo=%s | Q=%s", repo, question[:80])

    keywords = to_keywords(question)
    logger.info("keywords=%s", keywords)

    items = search_issues(keywords, k=top_k, repo=repo)
    logger.info("search hits=%d", len(items))

    if not items:
        # GitHub 搜索默认把多个词当 AND（都要出现）。
        # 关键词里多出的词（issue 里没有的）会把结果过滤成 0。
        # 放宽：用 OR 把关键词连起来再搜一次。
        or_query = " OR ".join(keywords.split())
        if or_query:
            items = search_issues(or_query, k=top_k, repo=repo)
            logger.info("fallback OR query -> hits=%d", len(items))

    if not items:
        # 英文关键词没搜到：有些仓库的 issue 是中文，英文词匹配不上。
        # 退一步：用原问题（保留原词）再搜一次。
        raw_query = " ".join(question.split())   # 压掉换行/多余空格，避免搜索语法出错
        items = search_issues(raw_query, k=top_k, repo=repo)
        logger.info("fallback with raw question -> hits=%d", len(items))

    if not items:
        logger.info("no hit -> 返回「没有找到相关讨论」")
        result = {"answer": "没有找到相关讨论", "sources": []}
        if return_context:  # 评估脚本要 context → 给个空串占位
            result["context"] = ""
        return result

    context = build_context(items, repo=repo)
    model = ChatTongyi(model="qwen-max")
    reply = model.invoke(PROMPT.format(question=question, context=context))
    logger.info("done in %.1fs | sources=%s", time.perf_counter() - t0,
                [it["number"] for it in items])

    result = {
        "answer": reply.content,
        "sources": [
            {"issue": it["number"],
             "url": f"https://github.com/{repo}/issues/{it['number']}"}
            for it in items
        ],
    }
    if return_context:                   # 只有评估脚本会传 True
        result["context"] = context       # context 是上面 build_context(...) 的返回值
    return result



if __name__ == "__main__":
    import sys

    q = sys.argv[1] if len(sys.argv) > 1 else "上传文件 422 怎么解决"
    print("关键词:", to_keywords(q))
    res = answer_live(q)
    print(res["answer"])
    print("来源:", [s["issue"] for s in res["sources"]])
