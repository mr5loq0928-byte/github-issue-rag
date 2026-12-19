import os
import httpx
from dotenv import load_dotenv

load_dotenv()
token = os.environ["GITHUB_TOKEN"]
repo = os.environ.get("RAG_REPO", "fastapi/fastapi")

resp = httpx.get(
    f"https://api.github.com/repos/{repo}/issues",
    params={"state": "closed", "per_page": 5, "page": 1},
    headers={"Authorization": f"Bearer {token}",
             "Accept": "application/vnd.github+json"},
    timeout=30.0,
)

print("状态码:", resp.status_code)
data = resp.json()
print("拿到条数:", len(data))
for item in data:
    is_pr = "pull_request" in item
    print(item["number"], "| PR" if is_pr else "| issue", "|", item["title"][:40])