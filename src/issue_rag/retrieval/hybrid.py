"""混合检索：向量检索 + BM25 关键词检索 → RRF 融合。"""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_community.embeddings import DashScopeEmbeddings
from rank_bm25 import BM25Okapi

load_dotenv()

BASE_DIR = Path(__file__).resolve().parents[3]
CHUNKS = BASE_DIR / "data" / "processed" / "chunks.jsonl"
CHROMA_DIR = Path(r"D:\chroma_data\github_issue_rag")


@dataclass
class Hit:
    text: str
    issue_number: int
    kind: str
    score: float = 0.0


def tokenize(text: str) -> list[str]:
    """英文按单词切，中文按单字切。"""
    return re.findall(r"[a-z0-9_]+|[\u4e00-\u9fff]", text.lower())


class Searcher:
    def __init__(self) -> None:
        self.rows = [json.loads(line) for line in CHUNKS.read_text(encoding="utf-8").splitlines()]
        self.bm25 = BM25Okapi([tokenize(r["text"]) for r in self.rows])
        self.chroma = Chroma(
            collection_name="issues",
            embedding_function=DashScopeEmbeddings(model="text-embedding-v4"),
            persist_directory=str(CHROMA_DIR),
        )


    def vector_search(self, question: str, k: int = 20)->list[Hit]:
        docs = self.chroma.similarity_search(question,k=k)
        return [Hit(d.page_content, d.metadata["issue_number"], d.metadata["kind"]) for d in docs]


    def bm25_search(self, question: str, k: int = 20)->list[Hit]:
        scores = self.bm25.get_scores(tokenize(question))
        top = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:k]     #按照key的值比较，不按照编号
        return [Hit(self.rows[i]["text"], self.rows[i]["issue_number"], self.rows[i]["kind"])for i in top]


def rrf_fusion(vec_hits:list[Hit],bm25_hits:list[Hit],k:int=60,top:int=5)->list[Hit]:

    得分: dict[str, float] = {}
    原始: dict[str, Hit] = {}
    for hits in (vec_hits, bm25_hits):
        for rank, h in enumerate(hits,start=1):
            得分[h.text] = 得分.get(h.text,0.0) + 1.0 / (k+rank)        #原有分数+新分数，原有分数没有默认为0
            原始.setdefault(h.text, h)
    排序后 = sorted(得分, key=lambda t: 得分[t], reverse=True)[:top]
    return [Hit(原始[t].text, 原始[t].issue_number, 原始[t].kind, 得分[t]) for t in 排序后]