"""从 issues.jsonl 造 answer 型评估题 → data/eval.json（最小版）"""

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
ISSUES = BASE_DIR / "data" / "processed" / "issues.jsonl"
OUT = BASE_DIR / "data" / "eval.json"

rows = [json.loads(line) for line in ISSUES.read_text(encoding="utf-8").splitlines()]

# 挑：有 is_answer=True 的评论、且正文不空的 issue
候选 = [r for r in rows if any(c["is_answer"] for c in r["comments"]) and r["body"]]

sample = []
for i,r in enumerate(候选[:30],start=1):
    sample.append({
        "id": f"e{i:03d}",
        "type": "answer",
        "question": r["title"],
        "expected_issue": r["number"],
        "expected_keywords": [],
        "should_refuse": False,
    })
OUT.write_text(json.dumps(sample, ensure_ascii=False, indent=2), encoding="utf-8")
print("生成",len(sample),"条题->", OUT)

