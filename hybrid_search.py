"""混合检索模块 - 结合 BM25 和向量检索"""
import json
import logging
from typing import List, Dict, Tuple, Optional
import numpy as np
from rank_bm25 import BM25Okapi
import jieba
import chromadb
from sentence_transformers import SentenceTransformer

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BM25Retriever:
    """BM25检索器"""
    
    def __init__(self, config_path: str = "config_enhanced.json"):
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = json.load(f)
        
        self.documents = []
        self.doc_ids = []
        self.doc_sources = []
        self.bm25 = None
        self.tokenized_docs = []
        
    def build_index(self, documents: List[str], doc_ids: List[str], sources: List[str]):
        """构建BM25索引"""
        logger.info(f"构建BM25索引，文档数: {len(documents)}")
        
        self.documents = documents
        self.doc_ids = doc_ids
        self.doc_sources = sources
        
        # 使用jieba进行中文分词
        self.tokenized_docs = []
        for doc in documents:
            tokens = list(jieba.cut(doc))
            self.tokenized_docs.append(tokens)
        
        # 构建BM25索引
        self.bm25 = BM25Okapi(self.tokenized_docs)
        logger.info("BM25索引构建完成")
    
    def search(self, query: str, top_k: int = 10) -> List[Dict]:
        """BM25检索"""
        if not self.bm25:
            logger.error("BM25索引未构建")
            return []
        
        # 对查询进行分词
        query_tokens = list(jieba.cut(query))
        logger.info(f"查询 '{query}' 分词结果: {query_tokens}")
        
        # 搜索
        scores = self.bm25.get_scores(query_tokens)
        
        # 获取Top-K结果
        top_indices = np.argsort(scores)[::-1][:top_k]
        
        results = []
        for idx in top_indices:
            if scores[idx] > 0:  # 只返回有分数的结果
                results.append({
                    "doc_id": self.doc_ids[idx],
                    "document": self.documents[idx],
                    "source": self.doc_sources[idx],
                    "score": float(scores[idx]),
                    "retrieval_type": "bm25"
                })
        
        logger.info(f"BM25检索返回 {len(results)} 个结果")
        return results


class VectorRetriever:
    """向量检索器"""
    
    def __init__(self, config_path: str = "config_enhanced.json"):
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = json.load(f)
        
        self.DB_PATH = "./tcm_chroma_db"
        self.EMBED_MODEL = "moka-ai/m3e-base"
        self.embedder = None
        self.collection = None
        
    def load(self):
        """加载向量数据库"""
        try:
            self.embedder = SentenceTransformer(self.EMBED_MODEL)
            client = chromadb.PersistentClient(path=self.DB_PATH)
            self.collection = client.get_collection("tcm_knowledge")
            logger.info("向量检索器加载成功")
        except Exception as e:
            logger.error(f"向量检索器加载失败: {e}")
            raise
    
    def search(self, query: str, top_k: int = 10) -> List[Dict]:
        """向量检索"""
        if not self.embedder or not self.collection:
            logger.error("向量检索器未正确加载")
            return []
        
        try:
            # 生成查询向量
            query_vec = self.embedder.encode([query])[0].tolist()
            
            # 检索
            results = self.collection.query(
                query_embeddings=[query_vec],
                n_results=top_k
            )
            
            # 格式化结果
            search_results = []
            for i, doc in enumerate(results["documents"][0]):
                search_results.append({
                    "doc_id": results["ids"][0][i],
                    "document": doc,
                    "source": results["metadatas"][0][i]["source"],
                    "score": 1.0 - float(results["distances"][0][i]),  # 转换为相似度
                    "retrieval_type": "vector"
                })
            
            logger.info(f"向量检索返回 {len(search_results)} 个结果")
            return search_results
            
        except Exception as e:
            logger.error(f"向量检索失败: {e}")
            return []


class HybridRetriever:
    """混合检索器 - 结合BM25和向量检索"""
    
    def __init__(self, config_path: str = "config_enhanced.json"):
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = json.load(f)
        
        self.vector_weight = self.config["retrieval"]["hybrid_search"]["vector_weight"]
        self.bm25_weight = self.config["retrieval"]["hybrid_search"]["bm25_weight"]
        
        self.bm25_retriever = BM25Retriever(config_path)
        self.vector_retriever = VectorRetriever(config_path)
        
        # 用于去重和融合的数据结构
        self.doc_scores = {}  # doc_id -> (bm25_score, vector_score, combined_score)
        
    def build_indexes(self, documents: List[str], doc_ids: List[str], sources: List[str]):
        """构建所有索引"""
        # 构建BM25索引
        self.bm25_retriever.build_index(documents, doc_ids, sources)
        
        # 加载向量索引
        self.vector_retriever.load()
        
        logger.info("混合检索器索引构建完成")
    
    def search(self, query: str, top_k: int = 10) -> List[Dict]:
        """混合检索"""
        logger.info(f"执行混合检索，查询: '{query}'")
        
        # 并行执行两种检索
        bm25_results = self.bm25_retriever.search(query, top_k * 2)  # 检索更多结果用于融合
        vector_results = self.vector_retriever.search(query, top_k * 2)
        
        # 融合结果
        fused_results = self._fuse_results(bm25_results, vector_results, top_k)
        
        logger.info(f"混合检索返回 {len(fused_results)} 个最终结果")
        return fused_results
    
    def _fuse_results(self, bm25_results: List[Dict], vector_results: List[Dict], top_k: int) -> List[Dict]:
        """融合BM25和向量检索结果"""
        # 归一化分数
        all_scores = []
        
        # 处理BM25结果
        bm25_scores = [r["score"] for r in bm25_results]
        if bm25_scores:
            bm25_max = max(bm25_scores)
            bm25_min = min(bm25_scores)
            bm25_range = bm25_max - bm25_min if bm25_max != bm25_min else 1
            
            for result in bm25_results:
                normalized_score = (result["score"] - bm25_min) / bm25_range
                all_scores.append((result["doc_id"], result, normalized_score, "bm25"))
        
        # 处理向量结果
        vector_scores = [r["score"] for r in vector_results]
        if vector_scores:
            vector_max = max(vector_scores)
            vector_min = min(vector_scores)
            vector_range = vector_max - vector_min if vector_max != vector_min else 1
            
            for result in vector_results:
                normalized_score = (result["score"] - vector_min) / vector_range
                all_scores.append((result["doc_id"], result, normalized_score, "vector"))
        
        # 按文档ID分组并计算综合分数
        doc_scores = {}
        
        for doc_id, result, score, ret_type in all_scores:
            if doc_id not in doc_scores:
                doc_scores[doc_id] = {
                    "bm25_score": 0,
                    "vector_score": 0,
                    "source": result["source"],
                    "document": result["document"],
                    "retrieval_types": set()
                }
            
            if ret_type == "bm25":
                doc_scores[doc_id]["bm25_score"] = max(doc_scores[doc_id]["bm25_score"], score)
                doc_scores[doc_id]["retrieval_types"].add("bm25")
            else:  # vector
                doc_scores[doc_id]["vector_score"] = max(doc_scores[doc_id]["vector_score"], score)
                doc_scores[doc_id]["retrieval_types"].add("vector")
        
        # 计算综合分数
        final_results = []
        for doc_id, scores in doc_scores.items():
            # 加权融合
            combined_score = (
                self.vector_weight * scores["vector_score"] + 
                self.bm25_weight * scores["bm25_score"]
            )
            
            # 确定主要检索类型
            if scores["vector_score"] > scores["bm25_score"]:
                primary_type = "vector"
            elif scores["bm25_score"] > scores["vector_score"]:
                primary_type = "bm25"
            else:
                primary_type = "hybrid"
            
            final_results.append({
                "doc_id": doc_id,
                "document": scores["document"],
                "source": scores["source"],
                "score": combined_score,
                "bm25_score": scores["bm25_score"],
                "vector_score": scores["vector_score"],
                "retrieval_type": primary_type,
                "retrieval_methods": list(scores["retrieval_types"])
            })
        
        # 按综合分数排序
        final_results.sort(key=lambda x: x["score"], reverse=True)
        
        return final_results[:top_k]


if __name__ == "__main__":
    # 测试代码
    logger.info("混合检索模块测试")
    
    # 创建测试数据
    test_docs = [
        "桂枝汤主治太阳中风，症见发热、汗出、恶风。",
        "麻黄汤主治太阳伤寒，症见无汗而喘。",
        "小柴胡汤主治少阳病，症见寒热往来。"
    ]
    test_ids = [f"doc_{i}" for i in range(len(test_docs))]
    test_sources = ["伤寒论"] * len(test_docs)
    
    # 创建混合检索器
    retriever = HybridRetriever()
    retriever.build_indexes(test_docs, test_ids, test_sources)
    
    # 测试检索
    results = retriever.search("桂枝汤", top_k=3)
    
    for i, result in enumerate(results):
        logger.info(f"结果 {i+1}: {result['retrieval_type']} - 分数: {result['score']:.3f}")
        logger.info(f"文档: {result['document'][:50]}...")
