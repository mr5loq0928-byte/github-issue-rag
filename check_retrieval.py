from langchain_chroma import Chroma
from langchain_community.embeddings import DashScopeEmbeddings
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

# 向量库在纯英文路径下（Chroma 1.5.9 在中文路径会写坏 HNSW 索引）
CHROMA_DIR = Path(r"D:\chroma_data\github_issue_rag")

库 = Chroma(collection_name="issues",
            embedding_function=DashScopeEmbeddings(model="text-embedding-v4"),
            persist_directory=str(CHROMA_DIR))

print("库中条数:", len(库.get()["documents"])) 

for 问题 in ["上传文件报 422", "依赖注入怎么用", "怎么自定义错误响应"]:
    for d in 库.similarity_search(问题, k=3):
        print(问题, "→", d.metadata["issue_number"], d.page_content[:40].replace("\n", " "))
