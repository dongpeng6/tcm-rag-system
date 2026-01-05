"""增强知识库构建脚本 - 支持混合检索索引"""
import os
import shutil
import json
import logging
import pickle
from pathlib import Path
from typing import List, Dict, Tuple
from datetime import datetime

import chromadb
from sentence_transformers import SentenceTransformer
from hybrid_search import BM25Retriever, VectorRetriever, HybridRetriever

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class EnhancedKnowledgeBuilder:
    """增强知识库构建器"""
    
    def __init__(self, config_path: str = "config_enhanced.json"):
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = json.load(f)
        
        self.DATA_PATH = "./tcm_books_clean"
        self.DB_PATH = "./tcm_chroma_db"
        self.BM25_PATH = "./bm25_index"
        self.EMBED_MODEL = "moka-ai/m3e-base"
        
        # 确保输出目录存在
        Path(self.BM25_PATH).mkdir(exist_ok=True)
        
        # 性能统计
        self.stats = {
            "start_time": None,
            "end_time": None,
            "total_docs": 0,
            "total_chunks": 0,
            "bm25_build_time": 0,
            "vector_build_time": 0,
            "embedding_time": 0
        }
    
    def load_texts(self, folder: str) -> List[Dict]:
        """加载所有txt文件"""
        docs = []
        folder_path = Path(folder)
        
        if not folder_path.exists():
            logger.error(f"数据目录不存在: {folder}")
            return docs
        
        for filename in os.listdir(folder):
            if not filename.endswith(".txt"):
                continue
            filepath = folder_path / filename
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    content = f.read()
                docs.append({
                    "content": content,
                    "source": filename,
                    "filepath": str(filepath)
                })
                logger.info(f"加载文件: {filename} ({len(content)} 字符)")
            except Exception as e:
                logger.error(f"加载文件失败 {filename}: {e}")
        
        logger.info(f"总共加载 {len(docs)} 本书籍")
        return docs
    
    def split_text(self, text: str, source: str, chunk_size=400, overlap=80) -> List[Dict]:
        """改进的文本切分"""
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
                    chunks.append({
                        "text": current_chunk.strip(),
                        "source": source,
                        "chunk_type": "paragraph"
                    })
                
                # 新段落可能本身就很长，需要再切
                if len(para) > chunk_size:
                    for i in range(0, len(para), chunk_size - overlap):
                        chunk_text = para[i:i+chunk_size]
                        chunks.append({
                            "text": chunk_text,
                            "source": source,
                            "chunk_type": "split"
                        })
                    current_chunk = ""
                else:
                    current_chunk = para + "\n"
        
        if current_chunk.strip():
            chunks.append({
                "text": current_chunk.strip(),
                "source": source,
                "chunk_type": "final"
            })
        
        return chunks
    
    def build_chromadb_index(self, all_chunks: List[Dict]) -> bool:
        """构建ChromaDB向量索引"""
        start_time = datetime.now()
        logger.info("开始构建ChromaDB索引...")
        
        try:
            # 清理旧索引
            if os.path.exists(self.DB_PATH):
                shutil.rmtree(self.DB_PATH)
            
            # 准备数据
            texts = [c["text"] for c in all_chunks]
            ids = [f"chunk_{i}" for i in range(len(all_chunks))]
            metadatas = [
                {
                    "source": c["source"],
                    "chunk_type": c["chunk_type"],
                    "chunk_id": i
                } 
                for i, c in enumerate(all_chunks)
            ]
            
            # 加载嵌入模型并生成向量
            logger.info(f"加载嵌入模型: {self.EMBED_MODEL}")
            model = SentenceTransformer(self.EMBED_MODEL)
            
            logger.info("生成向量嵌入...")
            embeddings = model.encode(texts, show_progress_bar=True)
            
            # 存储到ChromaDB
            logger.info("存储到ChromaDB...")
            client = chromadb.PersistentClient(path=self.DB_PATH)
            collection = client.create_collection(
                name="tcm_knowledge",
                metadata={"hnsw:space": "cosine"}
            )
            
            collection.add(
                ids=ids,
                embeddings=embeddings.tolist(),
                documents=texts,
                metadatas=metadatas
            )
            
            self.stats["vector_build_time"] = (datetime.now() - start_time).total_seconds()
            logger.info(f"ChromaDB索引构建完成，耗时: {self.stats['vector_build_time']:.2f}秒")
            return True
            
        except Exception as e:
            logger.error(f"ChromaDB索引构建失败: {e}")
            return False
    
    def build_bm25_index(self, all_chunks: List[Dict]) -> bool:
        """构建BM25索引"""
        start_time = datetime.now()
        logger.info("开始构建BM25索引...")
        
        try:
            # 准备数据
            documents = [c["text"] for c in all_chunks]
            doc_ids = [f"chunk_{i}" for i in range(len(all_chunks))]
            sources = [c["source"] for c in all_chunks]
            
            # 创建BM25检索器并构建索引
            bm25_retriever = BM25Retriever()
            bm25_retriever.build_index(documents, doc_ids, sources)
            
            # 保存BM25索引
            bm25_data = {
                "documents": documents,
                "doc_ids": doc_ids,
                "sources": sources,
                "config": bm25_retriever.config
            }
            
            bm25_file = Path(self.BM25_PATH) / "bm25_index.pkl"
            with open(bm25_file, "wb") as f:
                pickle.dump(bm25_data, f)
            
            self.stats["bm25_build_time"] = (datetime.now() - start_time).total_seconds()
            logger.info(f"BM25索引构建完成，耗时: {self.stats['bm25_build_time']:.2f}秒")
            return True
            
        except Exception as e:
            logger.error(f"BM25索引构建失败: {e}")
            return False
    
    def build_hybrid_index(self, all_chunks: List[Dict]) -> bool:
        """构建混合检索索引"""
        start_time = datetime.now()
        logger.info("开始构建混合检索索引...")
        
        try:
            # 先构建各个索引
            chroma_success = self.build_chromadb_index(all_chunks)
            bm25_success = self.build_bm25_index(all_chunks)
            
            if not chroma_success or not bm25_success:
                logger.error("索引构建失败")
                return False
            
            # 保存混合检索配置
            hybrid_config = {
                "chroma_db_path": self.DB_PATH,
                "bm25_index_path": self.BM25_PATH,
                "embed_model": self.EMBED_MODEL,
                "build_time": datetime.now().isoformat(),
                "stats": self.stats
            }
            
            config_file = Path(self.BM25_PATH) / "hybrid_config.json"
            with open(config_file, "w", encoding="utf-8") as f:
                json.dump(hybrid_config, f, ensure_ascii=False, indent=2)
            
            total_time = (datetime.now() - start_time).total_seconds()
            logger.info(f"混合索引构建完成，总耗时: {total_time:.2f}秒")
            return True
            
        except Exception as e:
            logger.error(f"混合索引构建失败: {e}")
            return False
    
    def build_database(self):
        """主函数：构建增强向量库"""
        self.stats["start_time"] = datetime.now()
        logger.info("=" * 60)
        logger.info("开始构建增强知识库")
        logger.info("=" * 60)
        
        # 1. 加载文档
        logger.info("步骤1: 加载文档...")
        docs = self.load_texts(self.DATA_PATH)
        if not docs:
            logger.error("没有找到文档，构建终止")
            return False
        
        self.stats["total_docs"] = len(docs)
        
        # 2. 文本切分
        logger.info("步骤2: 文本切分...")
        all_chunks = []
        for doc in docs:
            chunks = self.split_text(doc["content"], doc["source"])
            all_chunks.extend(chunks)
        
        self.stats["total_chunks"] = len(all_chunks)
        logger.info(f"切分为 {len(all_chunks)} 个文本块")
        
        # 3. 构建混合索引
        logger.info("步骤3: 构建混合索引...")
        success = self.build_hybrid_index(all_chunks)
        
        self.stats["end_time"] = datetime.now()
        
        if success:
            logger.info("=" * 60)
            logger.info("✅ 增强知识库构建完成！")
            logger.info("=" * 60)
            self._print_stats()
        else:
            logger.error("❌ 知识库构建失败")
        
        return success
    
    def _print_stats(self):
        """打印构建统计信息"""
        logger.info("📊 构建统计信息:")
        logger.info(f"   文档数量: {self.stats['total_docs']}")
        logger.info(f"   文本块数量: {self.stats['total_chunks']}")
        logger.info(f"   BM25索引构建时间: {self.stats['bm25_build_time']:.2f}秒")
        logger.info(f"   向量索引构建时间: {self.stats['vector_build_time']:.2f}秒")
        
        if self.stats["start_time"] and self.stats["end_time"]:
            total_time = (self.stats["end_time"] - self.stats["start_time"]).total_seconds()
            logger.info(f"   总构建时间: {total_time:.2f}秒")
            logger.info(f"   平均每块处理时间: {total_time/max(1, self.stats['total_chunks']):.4f}秒")
        
        logger.info("📁 输出文件:")
        logger.info(f"   ChromaDB: {self.DB_PATH}")
        logger.info(f"   BM25索引: {self.BM25_PATH}")
    
    def test_indices(self):
        """测试构建的索引"""
        logger.info("测试构建的索引...")
        
        try:
            # 创建混合检索器
            hybrid_retriever = HybridRetriever()
            
            # 测试查询
            test_queries = ["桂枝汤", "麻黄汤", "太阳病"]
            
            for query in test_queries:
                logger.info(f"\n测试查询: '{query}'")
                
                try:
                    results = hybrid_retriever.search(query, top_k=3)
                    logger.info(f"检索到 {len(results)} 个结果:")
                    
                    for i, result in enumerate(results):
                        logger.info(f"  {i+1}. [{result['retrieval_type']}] 分数: {result['score']:.3f}")
                        logger.info(f"     来源: {result['source']}")
                        logger.info(f"     内容: {result['document'][:100]}...")
                        
                except Exception as e:
                    logger.error(f"查询 '{query}' 失败: {e}")
            
            logger.info("索引测试完成")
            
        except Exception as e:
            logger.error(f"索引测试失败: {e}")


def main():
    """主函数"""
    builder = EnhancedKnowledgeBuilder()
    
    # 构建知识库
    success = builder.build_database()
    
    if success:
        # 测试索引
        builder.test_indices()
    else:
        logger.error("知识库构建失败，请检查错误信息")


if __name__ == "__main__":
    main()
