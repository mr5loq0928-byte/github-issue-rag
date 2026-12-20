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
    rr_sum = 0.0

    for c in cases:
        kw = to_keywords(c["question"])
        items = search_issues(kw, k=TOP_K, repo=REPO)
        got = [it["number"] for it in items]

        ok = c["expected_issue"] in got
        is_top1 = bool(got) and got[0] == c["expected_issue"]
        hit += ok
        top1 += is_top1

        if c["expected_issue"] in got:  # 在列表里 → 找它排第几名
            rank = got.index(c["expected_issue"]) + 1  # list.index() 返回下标(0起) → +1 才是名次
            rr = 1 / rank  # 第1名→1.0，第2名→0.5，第3名→0.333…
        else:  # 没在前 5 条里 → 这题算 0 分
            rank = None
            rr = 0.0
        rr_sum += rr

        mark = "HIT " if ok else "MISS"
        # 打印每题（把 rank / rr 也打出来：一眼看出谁排第几）
        print(mark, c["id"], "expected", c["expected_issue"], "got", got,
              f"| rank {rank} | rr {rr:.2f} |", c["question"][:60])
        time.sleep(2)  # 每搜一次停 2 秒（search 限速 30 次/分钟）

    n = len(cases)


    print(f"\n题数 {n}")
    print(f"命中率 {hit / n:.0%}（{hit}/{n}）")
    print(f"首位命中 {top1 / n:.0%}（{top1}/{n}）")
    print(f"MRR {rr_sum / n:.3f}")  # ★新加：MRR = RR 的平均，保留 3 位小数

if __name__ == "__main__":
    main()
