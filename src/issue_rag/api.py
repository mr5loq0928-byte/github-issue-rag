import logging

from fastapi import FastAPI,HTTPException
from pydantic import BaseModel, Field

from src.issue_rag.generation.answer_live import answer_live

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s | %(name)s",
)
logger = logging.getLogger("issue_rag")

app = FastAPI(title="GitHub Issue RAG")


class AskRequest(BaseModel):
    question: str
    top_k: int = Field(default=5, ge=1, le=10)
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
    try:
        result = answer_live(req.question, top_k=req.top_k, repo=req.repo)
    except Exception as e:
        logger.exception("answer_live failed")
        raise HTTPException(status_code=502, detail=f"检索或模型调用失败：{e}")
    return AskResponse(**result)


@app.get("/health")
def health()->dict:
    return {"status": "healthy"}
