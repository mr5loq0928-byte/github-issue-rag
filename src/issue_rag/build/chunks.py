"""把清洗后的issue切割成检索用的片段，每个片段都带上标题"""


import json
from pathlib import Path
from typing import Iterator


BASE_DIR = Path(__file__).resolve().parents[3]
IN = BASE_DIR / "data/processed/issues.jsonl"
OUT = BASE_DIR / "data/processed/chunks.jsonl"
CHUNK_MAX = 1200


def split_body(title: str, body: str) -> Iterator[str]:
    if not body:
        return
    for part in [p.strip() for p in body.split("\n\n") if p.strip()]:
        if len(part) <50:
            continue
        yield f"【{title}】\n{part[:CHUNK_MAX]}"


def main()->None:
    total = 0
    with IN.open(encoding="utf-8") as fin,OUT.open("w",encoding="utf-8") as fout:
        for line in fin:
            item = json.loads(line)
            title,number = item["title"],item["number"]

            # ① 正文片段
            for idx,text in enumerate(split_body(title,item["body"])):
                fout.write(json.dumps({
                    "text":text,"issue_number":number,"kind":"body",
                    "chunk_index":idx,"created_at":item["created_at"]
                },ensure_ascii=False)+"\n")
                total += 1

            # ② 答案评论片段
            for idx,comment in enumerate(item["comments"]):
                if not comment["is_answer"]:
                    continue
                text = f"【{title}】\n(维护者回复){comment['body'][:CHUNK_MAX]}"
                fout.write(json.dumps({
                    "text":text,"issue_number":number,"kind":"answer",
                    "chunk_index":idx,"created_at":item["created_at"]
                },ensure_ascii=False)+"\n")
                total += 1

    print(f"切分完成,共",total,"个片段->",OUT)

if __name__ == '__main__':
    main()
