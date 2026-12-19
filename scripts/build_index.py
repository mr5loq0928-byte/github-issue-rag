import json
from pathlib import Path

from langchain_chroma import Chroma
from langchain_community.embeddings import DashScopeEmbeddings

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parents[1]

CHUNKS = BASE_DIR / "data/processed/chunks.jsonl"

# Chroma 1.5.9 在 Windows 上遇到中文路径会写不出 HNSW 索引文件（实测会报
# "Error loading hnsw index"），所以向量库放在纯英文路径下。
CHROMA_DIR = Path(r"D:\chroma_data\github_issue_rag")

库 = Chroma(
    collection_name="issues",
    embedding_function=DashScopeEmbeddings(model="text-embedding-v4"),
    persist_directory=str(CHROMA_DIR),
)

texts,metadatas,ids = [],[],[]
with CHUNKS.open(encoding="utf-8") as f:
    for i,line in enumerate(f):
        item = json.loads(line)
        texts.append(item["text"])
        metadatas.append({
            "issue_number": item["issue_number"],
            "kind": item["kind"],
            "created_at": item["created_at"],
        })
        ids.append(f"c{i}")

for start in range(0, len(texts), 100):
    end = start + 100
    库.add_texts(texts[start:end], metadatas[start:end], ids=ids[start:end])
    print("已写入",min(end, len(texts)),"/",len(texts))

print("向量索引完成，库中条数:",len(库.get()["documents"]))
