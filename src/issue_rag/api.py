from fastapi import FastAPI,HTTPException
from pydantic import BaseModel

from src.issue_rag.generation.answer import answer

app = FastAPI(title="GitHub Issue RAG")


class AskRequest(BaseModel):
    question: str
    top_k: int=5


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
    return AskResponse(**answer(req.question, top_k=req.top_k))


@app.get("/health")
def health()->dict:
    return {"status": "healthy"}




