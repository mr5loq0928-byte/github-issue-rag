import time
from typing import Any          #类型标注：Any表示任意类型
import httpx                    #发送http请求



class GitHubClient:
    def __init__(self,token: str,repo: str) -> None:
        self.repo = repo
        self.client = httpx.Client(
            base_url="https://api.github.com",
            headers={"Authorization": f"Bearer {token}",            #指定授权信息
                     "Accept": "application/vnd.github+json",       #指定接受的数据格式为json
                     "X-GitHub-Api-Version": "2022-11-28"},         #指定github api版本
            timeout=30
        )


    def _get(self,path: str, **params: Any) -> Any:
        res = self.client.get(path, params=params)
        if res.status_code == 403:
            time.sleep(60)
            res = self.client.get(path, params=params)
        res.raise_for_status()
        return res.json()


    def list_issues(self,page: int, per_page: int=100,state: str="all")-> list[dict]:
        return self._get(
            f"/repos/{self.repo}/issues",
            state=state,page=page,per_page=per_page,
            sort="updated",direction="desc"
        )


    def list_comments(self,number: int)-> list[dict]:
        """拉取指定issue的所有评论"""
        return self._get(f"/repos/{self.repo}/issues/{number}/comments", per_page=100)


    def search_issues(self,page: int, per_page: int=100,state: str="closed")->dict:
        """用搜索接口拉 issue（天然不含 PR）。"""
        return self._get(
            "/search/issues",
            q=f"repo:{self.repo} is:issue state:{state}",
            page=page,per_page=per_page,
            sort="updated",order="desc"
        )




