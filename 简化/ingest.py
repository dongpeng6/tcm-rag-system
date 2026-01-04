import os
from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import Chroma

# 设置 API Key (推荐使用 DeepSeek 或 OpenAI，这里假设有 key)
# 如果用 DeepSeek，base_url 需修改，代码大同小异
os.environ["OPENAI_API_KEY"] = "sk-xxxxxxxxxxx" 

DATA_DIR = "./data"
DB_DIR = "./chroma_db"

def create_vector_db():
    # 1. 加载数据
    print("正在加载文档...")
    # glob="**/*.md" 表示加载目录下所有md文件
    loader = DirectoryLoader(DATA_DIR, glob="**/*.md", loader_cls=TextLoader, loader_kwargs={"encoding": "utf-8"})
    documents = loader.load()
    print(f"加载了 {len(documents)} 个文档")

    # 2. 文本切片 (Chunking) - RAG的核心
    # chunk_size: 每个片段的大小
    # chunk_overlap: 重叠部分，防止切分时把句子切断，丢失上下文
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=500, 
        chunk_overlap=50,
        separators=["\n\n", "\n", " ", ""] # 优先按段落切分
    )
    chunks = text_splitter.split_documents(documents)
    print(f"切分成了 {len(chunks)} 个片段")

    # 3. 向量化并存储 (Embedding)
    # 使用 OpenAI 的 embedding 模型将文字转为数字向量
    embeddings = OpenAIEmbeddings(model="text-embedding-3-small")
    
    # 存入 ChromaDB 本地文件夹
    print("正在存入向量数据库...")
    vector_store = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        persist_directory=DB_DIR
    )
    # vector_store.persist() # 新版 Chroma 会自动持久化，无需手动调用
    print(f"知识库构建完成！存储在 {DB_DIR}")

if __name__ == "__main__":
    create_vector_db()