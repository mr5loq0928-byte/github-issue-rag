from fastapi import FastAPI,HTTPException
from pydantic import BaseModel

from src.issue_rag.generation.answer import answer
from src.issue_rag.generation.answer_live import answer_live

app = FastAPI(title="GitHub Issue RAG")


class AskRequest(BaseModel):
    question: str
    top_k: int=5
    repo: str | None = None      # 可选：owner/repo；不传就用 .env 的 RAG_REPO


class Sources(BaseModel):
    issue: int
    url: str


class AskResponse(BaseModel):
    answer: str
    sources: list[Sources]


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest)->AskResponse:
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="question不能为空")
    if req.repo and "/" not in req.repo:
        raise HTTPException(status_code=400, detail="repo 格式应为 owner/repo")
    return AskResponse(**answer_live(req.question, top_k=req.top_k, repo=req.repo))


@app.post("/ask-local", response_model=AskResponse)
def ask_local(req: AskRequest)->AskResponse:
    """本地 300 条索引版（向量+BM25）。（旧版 /ask）"""
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="question不能为空")
    return AskResponse(**answer(req.question, top_k=req.top_k))


@app.get("/health")
def health()->dict:
    return {"status": "healthy"}


