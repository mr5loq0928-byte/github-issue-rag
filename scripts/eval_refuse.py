import json
import time
from pathlib import Path

from src.issue_rag.generation.answer_live import answer_live, REPO


BASE = Path(__file__).resolve().parents[1]              # 项目根（本文件在 scripts/ 下）
REFUSE = BASE / "data" / "eval_refuse.json"              # 应拒答题集
TOP_K = 5


def is_refused(res: dict) -> bool:
    """这题算「拒答成功」吗？两种都算："""
    # ① 一条 issue 都没搜到 → answer 自动是「没有找到相关讨论」，sources 为空
    # ② 搜到了 issue，但 qwen-max 说资料不足 → answer 里出现「没有找到相关讨论」
    return (not res["sources"]) or ("没有找到相关讨论" in res["answer"])


def main() -> None:
    cases = json.loads(REFUSE.read_text(encoding="utf-8"))   # 读 10 道拒答题
    refused = 0

    for c in  cases:
        res = answer_live(c["question"], top_k=TOP_K, repo=c.get("repo") or REPO)
        ok = is_refused(res)
        refused += ok


        print("REFUSED " if ok else "ANSWERED", c["id"],      # 看看哪题通过了
              "| sources:", [s["issue"] for s in res["sources"]],
              "|", c["question"][:50])
        time.sleep(1)

    n = len(cases)
    print(f"\n题数 {n}")
    print(f"拒答率 {refused / n:.0%}（{refused}/{n}）")


if __name__ == '__main__':
    main()
