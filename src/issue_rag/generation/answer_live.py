"""实时检索版回答：用户提问时才去 GitHub 上搜 issue。

流程：
  中文问题 → 小模型转英文关键词 → GitHub /search/issues → 拉这几条的评论
  → 拼上下文 → qwen-max → 带引用的回答

与 answer.py（本地 300 条离线索引 + 向量/BM25）不同：
  - 不查本地向量库，覆盖 GitHub 上全量 issue，永远最新
  - 每次问答多花 1 次 search + top_k 次评论请求
"""

import os

from dotenv import load_dotenv
from langchain_community.chat_models import ChatTongyi

from src.issue_rag.generation.answer import PROMPT, REPO
from src.issue_rag.github.client import GitHubClient

load_dotenv()

client = GitHubClient(token=os.environ["GITHUB_TOKEN"], repo=REPO)

KEYWORD_PROMPT = """把下面这个技术问题改写成 3~8 个适合在 GitHub issue 里搜索的英文关键词。
只输出关键词本身（空格分隔），不要引号，不要解释。

问题：{question}"""

_TEMPLATE = ("issue template", "follow the rules", "issue draft", "follow repository rules")
_SOLUTION_HINTS = ("/pull/", "fixed in", "fixed by", "should be fixed",
                   "released in", "should be solved")


def to_keywords(question: str) -> str:
    """用一个小模型把中文问题翻成 GitHub 搜索关键词。"""
    model = ChatTongyi(model="qwen-plus")
    reply = model.invoke(KEYWORD_PROMPT.format(question=question))
    return " ".join(reply.content.split())[:200]


def search_issues(keywords: str, k: int = 3) -> list[dict]:
    """GitHub 搜索（默认按相关度）。只搜 is:issue，天然不含 PR。"""
    res = client._get(
        "/search/issues",
        q=f"repo:{REPO} is:issue {keywords}",
        per_page=k,
    )
    return res.get("items", [])


def _looks_useful(body: str) -> bool:
    """评论里有没有'解法'的迹象：PR 链接 / 修复措辞 / 代码块。"""
    low = (body or "").lower()
    if any(t in low for t in _TEMPLATE):        # 模板/规则提醒不算
        return False
    return any(h in low for h in _SOLUTION_HINTS) or "```" in low


def build_context(issues: list[dict]) -> str:
    """把 issue 标题+正文 和 有用评论 拼成给模型的上下文。"""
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


def answer_live(question: str, top_k: int = 3) -> dict:
    """实时检索版 answer()，返回结构与原 answer() 相同：{answer, sources}。"""
    keywords = to_keywords(question)
    items = search_issues(keywords, k=top_k)
    if not items:
        return {"answer": "没有找到相关讨论", "sources": []}

    context = build_context(items)
    model = ChatTongyi(model="qwen-max")
    reply = model.invoke(PROMPT.format(question=question, context=context))

    return {
        "answer": reply.content,
        "sources": [
            {"issue": it["number"],
             "url": f"https://github.com/{REPO}/issues/{it['number']}"}
            for it in items
        ],
    }


if __name__ == "__main__":
    import sys

    q = sys.argv[1] if len(sys.argv) > 1 else "上传文件 422 怎么解决"
    print("关键词:", to_keywords(q))
    res = answer_live(q)
    print(res["answer"])
    print("来源:", [s["issue"] for s in res["sources"]])
