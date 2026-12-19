import os
import json
import time
from pathlib import Path
from dotenv import load_dotenv
from src.issue_rag.github.client import GitHubClient
BASE_DIR = Path(__file__).parent.parent

load_dotenv()

OUT = BASE_DIR / "data/raw"
OUT.mkdir(parents=True, exist_ok=True)              #目录不存在就创建

token = os.environ["GITHUB_TOKEN"]
repo = os.environ.get("RAG_REPO", "fastapi/fastapi")
client = GitHubClient(token=token, repo=repo)

MAX_PAGES = 3
all_items: list[dict] = []
dedup_table: dict[int, dict] = {}


for page in range(1, MAX_PAGES + 1):
    res = client.search_issues(page=page, state="closed")
    items = res["items"]
    print(f"第{page}页: {len(items)}条(累计总数 {res['total_count']}）")
    for it in items:
        dedup_table[it["number"]] = it
    time.sleep(2)
all_items = list(dedup_table.values())

(OUT / "issues.json").write_text(json.dumps(all_items, ensure_ascii=False, indent=2), encoding="utf-8")
print("总计:", len(all_items), "条,已保存")


# 获取评论列表
issues_only = [i for i in all_items if "pull_request" not in i]
comments: dict[str,list] = {}
for item in issues_only[:30]:
    number = str(item["number"])
    comments[number] = client.list_comments(item["number"])
    print("评论:", number, len(comments[number]), "条")
    time.sleep(0.3)


(OUT / "comments.json").write_text(json.dumps(comments, ensure_ascii=False, indent=2), encoding="utf-8")
print("评论已保存, 共", len(comments), "条")


