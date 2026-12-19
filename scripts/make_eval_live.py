"""从 GitHub 随机抽真实 issue，造实时检索评估集 data/eval_live.json。

抽样规则（事先定死，不许看到结果再改）：
  repo    = fastapi/fastapi
  state   = closed，is:issue，排除 label "rejected AI"
  取 最近 300 条（按 created 倒序，3 页 × 100）
  随机种子 42 → 随机抽 30 条
  问题 = issue 标题原文（真实用户写的）；expected_issue = 该 issue 的编号
"""

import json
import os
import random
from pathlib import Path

from dotenv import load_dotenv

from src.issue_rag.github.client import GitHubClient

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "data" / "eval_live.json"
REPO = "fastapi/fastapi"
SEED = 42
N = 30
POOL_PAGES = 3

load_dotenv()


def main() -> None:
    client = GitHubClient(token=os.environ["GITHUB_TOKEN"], repo=REPO)
    pool: dict[int, dict] = {}

    for page in range(1, POOL_PAGES + 1):
        res = client._get(
            "/search/issues",
            q=f'repo:{REPO} is:issue state:closed -label:"rejected AI"',
            per_page=100, page=page, sort="created", order="desc",
        )
        items = res.get("items", [])
        print("page", page, "拿到", len(items), "条 | total_count:", res.get("total_count"))
        for it in items:
            pool[it["number"]] = it

    numbers = list(pool)
    random.seed(SEED)
    picked = random.sample(numbers, N)

    samples = []
    for i, number in enumerate(picked, start=1):
        samples.append({
            "id": f"g{i:03d}",
            "question": pool[number]["title"],
            "expected_issue": number,
        })

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(samples, ensure_ascii=False, indent=2), encoding="utf-8")
    print("抽样池", len(pool), "条 → 随机抽", len(samples), "条 →", OUT)


if __name__ == "__main__":
    main()
