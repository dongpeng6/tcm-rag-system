"""构建中医知识向量数据库"""
import os
import shutil
import chromadb
from sentence_transformers import SentenceTransformer

# 配置
DATA_PATH = "./tcm_books_clean"
DB_PATH = "./tcm_chroma_db"
EMBED_MODEL = "moka-ai/m3e-base"  # 中文嵌入模型


def load_texts(folder: str) -> list[dict]:
    """加载所有txt文件"""
    docs = []
    for filename in os.listdir(folder):
        if not filename.endswith(".txt"):
            continue
        filepath = os.path.join(folder, filename)
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
        docs.append({
            "content": content,
            "source": filename
        })
    return docs


def split_text(text: str, source: str, chunk_size=400, overlap=80) -> list[dict]:
    """简单按段落和长度切分"""
    chunks = []
    # 先按双换行分段
    paragraphs = text.split("\n\n")
    
    current_chunk = ""
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        
        # 如果当前块加上新段落不超限，就合并
        if len(current_chunk) + len(para) < chunk_size:
            current_chunk += para + "\n"
        else:
            # 保存当前块
            if current_chunk:
                chunks.append({"text": current_chunk.strip(), "source": source})
            # 新段落可能本身就很长，需要再切
            if len(para) > chunk_size:
                for i in range(0, len(para), chunk_size - overlap):
                    chunks.append({"text": para[i:i+chunk_size], "source": source})
                current_chunk = ""
            else:
                current_chunk = para + "\n"
    
    if current_chunk.strip():
        chunks.append({"text": current_chunk.strip(), "source": source})
    
    return chunks


def build_database():
    """主函数：构建向量库"""
    print("📚 加载文档...")
    docs = load_texts(DATA_PATH)
    print(f"   共 {len(docs)} 本书籍")
    
    # 切分
    all_chunks = []
    for doc in docs:
        chunks = split_text(doc["content"], doc["source"])
        all_chunks.extend(chunks)
    print(f"✂️  切分为 {len(all_chunks)} 个片段")
    
    # 加载嵌入模型
    print("🧠 加载嵌入模型（首次需下载）...")
    model = SentenceTransformer(EMBED_MODEL)
    
    # 生成向量
    print("🔢 生成向量...")
    texts = [c["text"] for c in all_chunks]
    embeddings = model.encode(texts, show_progress_bar=True)
    
    # 存入 ChromaDB
    print("💾 写入数据库...")
    if os.path.exists(DB_PATH):
        shutil.rmtree(DB_PATH)
    
    client = chromadb.PersistentClient(path=DB_PATH)
    collection = client.create_collection(
        name="tcm_knowledge",
        metadata={"hnsw:space": "cosine"}
    )
    
    collection.add(
        ids=[f"chunk_{i}" for i in range(len(all_chunks))],
        embeddings=embeddings.tolist(),
        documents=texts,
        metadatas=[{"source": c["source"]} for c in all_chunks]
    )
    
    print(f"✅ 完成！共存入 {len(all_chunks)} 条记录")


if __name__ == "__main__":
    build_database()