import os

from dotenv import load_dotenv
from langchain_community.chat_models import ChatTongyi

from src.issue_rag.retrieval.hybrid import Searcher,rrf_fusion

load_dotenv()

REPO = os.environ.get("RAG_REPO","fastapi/fastapi")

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


def answer(question: str,top_k: int=5) -> dict:
    searcher = Searcher()
    merged = rrf_fusion(searcher.vector_search(question,k=20),searcher.bm25_search(question,k=20),top=top_k)
    if not merged:
        return {"answer": "没有找到相关讨论", "sources": []}

    context = "\n\n".join(f"[#{h.issue_number}] {h.text}"for h in merged)
    model = ChatTongyi(model="qwen-max")
    reply = model.invoke(PROMPT.format(question=question, context=context))

    return {
        "answer":reply.content,
        "sources":[
            {"issue": h.issue_number,
             "url": f"https://github.com/{REPO}/issues/{h.issue_number}"} for h in merged
        ]
    }


if __name__ == "__main__":
    import sys


    q = sys.argv[1] if len(sys.argv) > 1 else "上传文件时提示 422 怎么解决"
    res = answer(q)
    print(res["answer"])
    print("来源:", [s["issue"] for s in res["sources"]])

