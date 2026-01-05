"""重排序模块 - 使用 BGE-Reranker 进行精细排序"""
import json
import logging
from typing import List, Dict, Optional
from sentence_transformers import CrossEncoder
import torch
from sklearn.preprocessing import MinMaxScaler
import numpy as np

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BGECrossEncoder:
    """BGE交叉编码器重排序器"""
    
    def __init__(self, config_path: str = "config_enhanced.json"):
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = json.load(f)
        
        self.reranking_config = self.config["retrieval"]["reranking"]
        self.model_name = self.reranking_config["model"]
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        
        self.model = None
        self._load_model()
    
    def _load_model(self):
        """加载BGE重排序模型"""
        try:
            logger.info(f"加载BGE重排序模型: {self.model_name}")
            self.model = CrossEncoder(self.model_name, device=self.device)
            logger.info("BGE重排序模型加载成功")
        except Exception as e:
            logger.error(f"BGE重排序模型加载失败: {e}")
            raise
    
    def rerank(self, query: str, documents: List[Dict], top_k: int = 3) -> List[Dict]:
        """
        使用BGE交叉编码器对文档进行重排序
        
        Args:
            query: 查询文本
            documents: 待重排序的文档列表，每个文档为Dict格式
            top_k: 返回的文档数量
            
        Returns:
            重排序后的文档列表
        """
        if not self.model:
            logger.error("BGE重排序模型未加载")
            return documents[:top_k]  # 返回原始顺序的前top_k个
        
        try:
            logger.info(f"开始重排序，文档数: {len(documents)}")
            
            # 准备输入格式 - CrossEncoder需要(query, document)对的列表
            sentence_pairs = [(query, doc["document"]) for doc in documents]
            
            # 计算相关性分数
            logger.info("计算BGE重排序分数...")
            scores = self.model.predict(sentence_pairs)
            
            # 将分数添加到文档中
            for i, doc in enumerate(documents):
                doc["rerank_score"] = float(scores[i])
                doc["original_score"] = doc.get("score", 0.0)
            
            # 按重排序分数重新排序
            reranked_docs = sorted(documents, key=lambda x: x["rerank_score"], reverse=True)
            
            # 归一化重排序分数到0-1范围
            rerank_scores = [doc["rerank_score"] for doc in reranked_docs]
            if len(rerank_scores) > 1:
                min_score = min(rerank_scores)
                max_score = max(rerank_scores)
                score_range = max_score - min_score if max_score != min_score else 1
                
                for doc in reranked_docs:
                    doc["rerank_score_normalized"] = (doc["rerank_score"] - min_score) / score_range
            else:
                for doc in reranked_docs:
                    doc["rerank_score_normalized"] = 1.0
            
            # 混合原始分数和重排序分数
            for doc in reranked_docs:
                # 使用重排序分数作为主要排序依据，但保留原始分数信息
                doc["final_score"] = doc["rerank_score_normalized"]
                doc["retrieval_type"] = "reranked_" + doc.get("retrieval_type", "unknown")
            
            final_results = reranked_docs[:top_k]
            
            logger.info(f"重排序完成，返回 {len(final_results)} 个结果")
            logger.info(f"最高重排序分数: {final_results[0]['rerank_score']:.4f}")
            
            return final_results
            
        except Exception as e:
            logger.error(f"重排序过程出错: {e}")
            # 出错时返回原始结果
            return documents[:top_k]


class ScoreFusion:
    """分数融合器 - 结合多种分数"""
    
    def __init__(self, config_path: str = "config_enhanced.json"):
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = json.load(f)
    
    def fuse_scores(self, documents: List[Dict], weights: Optional[Dict[str, float]] = None) -> List[Dict]:
        """
        融合多种分数
        
        Args:
            documents: 文档列表
            weights: 各分数的权重，默认使用配置中的权重
            
        Returns:
            融合分数后的文档列表
        """
        if weights is None:
            weights = {
                "original_score": 0.3,
                "rerank_score_normalized": 0.7
            }
        
        # 归一化所有分数到0-1范围
        normalized_docs = self._normalize_scores(documents)
        
        # 计算融合分数
        for doc in normalized_docs:
            fused_score = (
                weights.get("original_score", 0.3) * doc.get("original_score_normalized", 0) +
                weights.get("rerank_score_normalized", 0.7) * doc.get("rerank_score_normalized", 0)
            )
            doc["fused_score"] = fused_score
        
        # 按融合分数排序
        normalized_docs.sort(key=lambda x: x["fused_score"], reverse=True)
        
        return normalized_docs
    
    def _normalize_scores(self, documents: List[Dict]) -> List[Dict]:
        """归一化所有分数"""
        if not documents:
            return documents
        
        # 收集所有分数
        scores_to_normalize = {}
        for doc in documents:
            for score_type in ["score", "rerank_score"]:
                if score_type in doc:
                    if score_type not in scores_to_normalize:
                        scores_to_normalize[score_type] = []
                    scores_to_normalize[score_type].append(doc[score_type])
        
        # 归一化每种分数
        for score_type, scores in scores_to_normalize.items():
            if len(scores) > 1:
                min_score = min(scores)
                max_score = max(scores)
                score_range = max_score - min_score if max_score != min_score else 1
                
                normalized_key = f"{score_type}_normalized"
                for doc in documents:
                    if score_type in doc:
                        doc[normalized_key] = (doc[score_type] - min_score) / score_range
            else:
                # 只有一个值时，归一化结果为1
                normalized_key = f"{score_type}_normalized"
                for doc in documents:
                    if score_type in doc:
                        doc[normalized_key] = 1.0
        
        return documents


class EnhancedReranker:
    """增强重排序器 - 集成BGE重排序和分数融合"""
    
    def __init__(self, config_path: str = "config_enhanced.json"):
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = json.load(f)
        
        self.reranking_config = self.config["retrieval"]["reranking"]
        self.top_k_rerank = self.reranking_config["top_k_rerank"]
        self.top_k_final = self.reranking_config["top_k_final"]
        
        # 初始化组件
        self.bge_reranker = BGECrossEncoder(config_path)
        self.score_fusion = ScoreFusion(config_path)
        
        # 性能统计
        self.stats = {
            "total_queries": 0,
            "rerank_calls": 0,
            "avg_rerank_time": 0.0,
            "avg_original_score": 0.0,
            "avg_rerank_score": 0.0
        }
    
    def rerank(self, query: str, documents: List[Dict]) -> List[Dict]:
        """
        执行增强重排序
        
        Args:
            query: 查询文本
            documents: 待重排序的文档列表
            
        Returns:
            重排序后的文档列表
        """
        self.stats["total_queries"] += 1
        
        if not documents:
            logger.warning("没有文档需要重排序")
            return documents
        
        # 如果文档数量少于等于最终需要的数量，直接返回
        if len(documents) <= self.top_k_final:
            logger.info(f"文档数量({len(documents)}) <= 目标数量({self.top_k_final})，跳过重排序")
            return documents
        
        # 如果启用了重排序
        if self.reranking_config["enabled"]:
            # 选择要重排序的文档（Top-K）
            docs_to_rerank = documents[:self.top_k_rerank]
            
            logger.info(f"对前 {len(docs_to_rerank)} 个文档进行重排序")
            self.stats["rerank_calls"] += 1
            
            # 执行BGE重排序
            reranked_docs = self.bge_reranker.rerank(query, docs_to_rerank, self.top_k_final)
            
            # 计算性能统计
            self._update_stats(documents[:self.top_k_final], reranked_docs)
            
            # 如果有剩余文档（未被重排序的），保留它们作为备选
            if len(documents) > len(docs_to_rerank):
                remaining_docs = documents[self.top_k_rerank:]
                # 将重排序结果和剩余文档合并，但重排序结果优先
                final_docs = reranked_docs + remaining_docs
            else:
                final_docs = reranked_docs
            
            return final_docs[:self.top_k_final]
        else:
            # 如果未启用重排序，返回原始文档的前top_k_final个
            logger.info("重排序已禁用，返回原始排序结果")
            return documents[:self.top_k_final]
    
    def _update_stats(self, original_docs: List[Dict], reranked_docs: List[Dict]):
        """更新性能统计"""
        if original_docs and reranked_docs:
            # 计算分数改进
            orig_scores = [doc.get("score", 0) for doc in original_docs]
            rerank_scores = [doc.get("rerank_score", 0) for doc in reranked_docs]
            
            if orig_scores:
                self.stats["avg_original_score"] = np.mean(orig_scores)
            if rerank_scores:
                self.stats["avg_rerank_score"] = np.mean(rerank_scores)
            
            logger.info(f"原始平均分数: {self.stats['avg_original_score']:.4f}")
            logger.info(f"重排序平均分数: {self.stats['avg_rerank_score']:.4f}")
    
    def get_stats(self) -> Dict:
        """获取性能统计信息"""
        return self.stats.copy()
    
    def reset_stats(self):
        """重置性能统计"""
        self.stats = {
            "total_queries": 0,
            "rerank_calls": 0,
            "avg_rerank_time": 0.0,
            "avg_original_score": 0.0,
            "avg_rerank_score": 0.0
        }


if __name__ == "__main__":
    # 测试代码
    logger.info("重排序模块测试")
    
    # 创建测试数据
    test_query = "桂枝汤的功效"
    test_docs = [
        {
            "doc_id": "doc_1",
            "document": "桂枝汤主治太阳中风，症见发热、汗出、恶风。",
            "source": "伤寒论",
            "score": 0.8,
            "retrieval_type": "hybrid"
        },
        {
            "doc_id": "doc_2", 
            "document": "桂枝汤由桂枝、芍药、甘草、生姜、大枣组成。",
            "source": "伤寒论",
            "score": 0.6,
            "retrieval_type": "bm25"
        },
        {
            "doc_id": "doc_3",
            "document": "麻黄汤主治太阳伤寒，症见无汗而喘。",
            "source": "伤寒论", 
            "score": 0.4,
            "retrieval_type": "vector"
        }
    ]
    
    # 创建增强重排序器
    reranker = EnhancedReranker()
    
    # 执行重排序
    results = reranker.rerank(test_query, test_docs)
    
    logger.info("重排序结果:")
    for i, doc in enumerate(results):
        logger.info(f"结果 {i+1}: {doc['retrieval_type']} - 原始分数: {doc.get('original_score', 0):.3f} - 重排序分数: {doc.get('rerank_score', 0):.4f}")
        logger.info(f"文档: {doc['document'][:50]}...")
