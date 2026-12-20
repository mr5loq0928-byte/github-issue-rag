"""评估 faithfulness（回答有没有依据）—— 让 LLM 当裁判。

对每道题：
  answer_live(..., return_context=True) → answer + context
  把 question / context / answer 交给裁判模型 → {"faithful": true/false}
faithfulness 率 = faithful 的题数 / 成功判定的题数
"""

import json
import time
from pathlib import Path

from langchain_community.chat_models import ChatTongyi  # 裁判用 qwen-plus（另一个 LLM）

from src.issue_rag.generation.answer_live import REPO, answer_live

BASE = Path(__file__).resolve().parents[1]  # 项目根
EVAL = BASE / "data" / "eval_live.json"  # 题集（30 道）
N = 10  # 先只评前 10 题（30 题要久 3 倍）
TOP_K = 5

# 裁判的“评分标准”（rubric）—— 要写得具体，裁判才会稳定地判
JUDGE_PROMPT = """你是一个严格的评审。请判断【系统回答】是否忠实于【检索到的资料】。

标准：
- 回答的每个结论都能在资料里找到依据 → faithful = true
- 回答说了资料里没有的内容（编造），或曲解了资料 → faithful = false
- 不要用你自己的知识判断对错，只看“有没有依据”
- 如果回答是「没有找到相关讨论」→ faithful = true

【用户问题】
{question}

【检索到的资料】
{context}

【系统回答】
{answer}

只输出一行 JSON（不要别的话）：
{{"faithful": true, "reason": "一句话原因"}}"""


def judge(question: str, context: str, answer: str) -> dict:
    model = ChatTongyi(model="qwen-plus")
    reply = model.invoke(JUDGE_PROMPT.format(question=question, context=context, answer=answer))
    text = reply.content.strip()
    try:
        start = text.find("{")
        end = text.rfind("}")
        data = json.loads(text[start:end+1])
        return {"faithful": bool(data.get("faithful")),
                "reason": str(data.get("reason", ""))}
    except Exception:
        return {"faithful": None, "reason": "裁判输出无法解析"}


def main()->None:
    cases = json.loads(EVAL.read_text(encoding="utf-8"))[:N]   # 只取前 N 题
    judged = 0        # 成功判定（裁判给了 true/false）的题数
    faithful = 0      # 判为忠实的题数

    for c in cases:
        res = answer_live(c["question"], top_k=TOP_K, repo=REPO, return_context=True)
        context = res.get("context", "")
        if not context:
            print("SKIP  ", c["id"], "no context")
            continue

        v = judge(c["question"], context, res["answer"])
        if v["faithful"] is None:
            print("ERROR ", c["id"], v["reason"])
            continue

        judged += 1
        faithful +=v["faithful"]
        print("FAITHFUL " if v["faithful"] else "UNFAITHFUL", c["id"], "|", v["reason"][:80])
        time.sleep(2)

    print(f"\n判定了 {judged} 题（共 {N} 题）")
    if judged:  # 防除零
        print(f"faithfulness 率 {faithful / judged:.0%}（{faithful}/{judged}）")


if __name__ == "__main__":
    main()

