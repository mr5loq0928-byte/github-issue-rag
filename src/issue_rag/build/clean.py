"""把raw的JSON清洗成一行一条的jsonl"""

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[3]
RAW = BASE_DIR / "data/raw"
OUT = BASE_DIR / "data/processed"
OUT.mkdir(parents=True, exist_ok=True)


BODY_MAX = 4000
ANSWER_MIN_LEN = 50
MAINTAINER_ROLES = {"OWNER","MEMBER","COLLABORATOR"}


def clean_body(text: str | None) -> str:
    if not text:
        return ""
    text = "\n".join(line.rstrip() for line in text.splitlines()).strip()
    return text[:BODY_MAX]


def is_answer_comment(comment: dict) -> bool:
    """判断是否是答案评论"""
    if comment.get("author_association") not in MAINTAINER_ROLES:   #获取JSON字段中的author_association，判断是否在MAINTAINER_ROLES中
        return False
    return len(comment.get("body") or "") >= ANSWER_MIN_LEN         #获取JSON字段中的body，判断长度是否大于ANSWAR_MIN_LEN


def main()-> None:
    items = json.loads((RAW / "issues.json").read_text(encoding="utf-8"))
    comments = json.loads((RAW / "comments.json").read_text(encoding="utf-8"))

    kept = 0
    with(OUT / "issues.jsonl").open("w", encoding="utf-8") as f:
        for item in items:
            if "pull_request" in item:
                continue                    #判断是否含有pr，如果又就跳过


            raw_comments = comments.get(str(item["number"]), [])
            cleaned = []
            for c in raw_comments:
                body = clean_body(c.get("body"))
                if not body:
                    continue
                cleaned.append({
                    "user":(c.get("user") or {}).get("login","unknown"),
                    "body":body,
                    "is_answer":is_answer_comment(c)
                })


            f.write(json.dumps({
            "number":item["number"],
            "title":item.get("title",""),
            "body":clean_body(item.get("body")),
            "state":item.get("state"),
            "labels":[l["name"] for l in item.get("labels",[])],
            "created_at":item.get("created_at"),
            "comments":cleaned,
        }, ensure_ascii=False) + "\n")
            kept+=1

    print("清洗完成,保留", kept, "条数据", "已保存到", OUT / "issues.jsonl")

if __name__ == "__main__":
    main()




