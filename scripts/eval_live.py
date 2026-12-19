"""用 data/eval_live.json 评「实时检索」的命中率。

只测检索（to_keywords → search_issues），不调 qwen-max 答题 —— 省钱、也只看检索本身。
  命中     = expected_issue 出现在 search_issues 返回的前 5 条里
  首位命中 = expected_issue 排在第 1 条

注意：GitHub search 限速 30 次/分钟 —— 每题之后 sleep 2 秒。
"""

import json
import time
from pathlib import Path

from src.issue_rag.generation.answer_live import REPO, search_issues, to_keywords

BASE = Path(__file__).resolve().parents[1]
EVAL = BASE / "data" / "eval_live.json"
TOP_K = 5


def main() -> None:
    cases = json.loads(EVAL.read_text(encoding="utf-8"))
    hit = top1 = 0

    for c in cases:
        kw = to_keywords(c["question"])
        items = search_issues(kw, k=TOP_K, repo=REPO)
        got = [it["number"] for it in items]

        ok = c["expected_issue"] in got
        is_top1 = bool(got) and got[0] == c["expected_issue"]
        hit += ok
        top1 += is_top1

        mark = "HIT " if ok else "MISS"
        print(mark, c["id"], "expected", c["expected_issue"], "got", got,
              "|", c["question"][:60])
        time.sleep(2)

    n = len(cases)
    print(f"\n题数 {n}")
    print(f"命中率 {hit / n:.0%}（{hit}/{n}）")
    print(f"首位命中 {top1 / n:.0%}（{top1}/{n}）")


if __name__ == "__main__":
    main()
