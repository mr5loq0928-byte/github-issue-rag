"""读 data/eval.json → 逐题调用 answer() → 算三个指标。"""

import json
from pathlib import Path

from src.issue_rag.generation.answer import answer

BASE_DIR = Path(__file__).resolve().parents[1]
EVAL = BASE_DIR / "data"/"eval.json"


def main()->None:
    cases = json.loads(EVAL.read_text(encoding="utf-8"))
    命中 = 首位命中 = 正确 = 拒答 = 应拒答 = 有答案题 = 有关键词题 = 0

    for case in cases:
        res = answer(case["question"])
        来源 = {s["issue"] for s in res["sources"]}

        if case["expected_issue"] is not None:
            有答案题+=1
            if case["expected_issue"] in 来源:
                命中+=1
            if res["sources"] and res["sources"][0]["issue"] == case["expected_issue"]:
                首位命中+=1

        kws = case.get("expected_keywords") or []
        if kws:
            有关键词题 +=1
            if any(k in res["answer"] for k in kws):
                正确+=1

        if case.get("should_refuse"):
            应拒答+=1
            if "没有找到" in res["answer"]:
                拒答+=1

    print(f"题数 {len(cases)}")
    print(f"命中率 {命中 / 有答案题:.0%}（{命中}/{有答案题}）")
    print(f"首位命中 {首位命中 / 有答案题:.0%}（{首位命中}/{有答案题}）")
    print(f"正确率 {正确 / 有关键词题:.0%}（{正确}/{有关键词题}）" if 有关键词题 else "正确率 —（没有带关键词的题）")
    print(f"拒答率 {拒答 / 应拒答:.0%}（{拒答}/{应拒答}）" if 应拒答 else "拒答率 —（没有应拒答题）")



if __name__ == '__main__':
    main()




