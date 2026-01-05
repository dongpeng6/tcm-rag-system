"""增强检索管理器 - 统一管理所有检索模块"""
import json
import logging
from typing import List, Dict, Optional, Tuple
from datetime import datetime
import time

from hybrid_search import HybridRetriever
from reranker import EnhancedReranker
from query_rewrite import QueryRewriteEngine

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class EnhancedRetrievalManager:
    """增强检索管理器"""
    
    def __init__(self, config_path: str = "config_enhanced.json"):
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = json.load(f)
        
        # 初始化各个组件
        self.query_rewriter = QueryRewriteEngine(config_path)
        self.hybrid_retriever = HybridRetriever(config_path)
        self.reranker = EnhancedReranker(config_path)
        
        # 性能统计
        self.performance_stats = {
            "total_queries": 0,
            "successful_queries": 0,
            "failed_queries": 0,
            "avg_query_time": 0.0,
            "avg_rewrite_time": 0.0,
            "avg_retrieval_time": 0.0,
            "avg_rerank_time": 0.0,
            "query_distribution": {},
            "success_rate": 0.0
        }
        
        # 缓存
        self.query_cache = {}
        self.cache_max_size = 1000
        
        logger.info("增强检索管理器初始化完成")
    
    def search(self, query: str, top_k: int = 5, use_cache: bool = True) -> Dict:
        """
        执行增强检索流程
        
        Args:
            query: 查询文本
            top_k: 返回结果数量
            use_cache: 是否使用缓存
            
        Returns:
            检索结果字典
        """
        start_time = time.time()
        self.performance_stats["total_queries"] += 1
        
        # 检查缓存
        cache_key = f"{query}_{top_k}"
        if use_cache and cache_key in self.query_cache:
            logger.info(f"使用缓存结果: '{query}'")
            cached_result = self.query_cache[cache_key].copy()
            cached_result["from_cache"] = True
            return cached_result
        
        try:
            # 步骤1: 查询重写和扩展
            rewrite_start = time.time()
            rewrite_result = self.query_rewriter.rewrite_query(query)
            rewrite_time = time.time() - rewrite_start
            
            logger.info(f"查询重写完成: {rewrite_result['rewrite_count']} 个变体")
            
            # 步骤2: 执行检索（使用重写后的查询）
            retrieval_start = time.time()
            retrieval_results = []
            
            # 对每个重写的查询进行检索
            for expanded_query in rewrite_result["expanded_queries"]:
                try:
                    results = self.hybrid_retriever.search(expanded_query, top_k=top_k*2)
                    retrieval_results.extend(results)
                except Exception as e:
                    logger.warning(f"查询 '{expanded_query}' 检索失败: {e}")
            
            # 去重并合并结果
            merged_results = self._merge_results(retrieval_results)
            retrieval_time = time.time() - retrieval_start
            
            # 步骤3: 重排序
            rerank_start = time.time()
            final_results = self.reranker.rerank(query, merged_results)
            rerank_time = time.time() - rerank_start
            
            # 限制最终结果数量
            final_results = final_results[:top_k]
            
            # 构建返回结果
            total_time = time.time() - start_time
            
            result = {
                "query": query,
                "original_query": query,
                "rewritten_queries": rewrite_result["expanded_queries"],
                "results": final_results,
                "stats": {
                    "total_time": total_time,
                    "rewrite_time": rewrite_time,
                    "retrieval_time": retrieval_time,
                    "rerank_time": rerank_time,
                    "result_count": len(final_results),
                    "query_type": rewrite_result["analysis"]["query_type"],
                    "query_complexity": rewrite_result["analysis"]["complexity"]
                },
                "performance": {
                    "cache_hit": False,
                    "retrieval_methods": self._get_retrieval_methods(final_results),
                    "avg_score": sum(r.get("score", 0) for r in final_results) / max(1, len(final_results))
                },
                "from_cache": False
            }
            
            # 更新统计
            self._update_stats(total_time, rewrite_time, retrieval_time, rerank_time, True)
            
            # 缓存结果
            if use_cache and len(self.query_cache) < self.cache_max_size:
                self.query_cache[cache_key] = result.copy()
                self.query_cache[cache_key]["from_cache"] = False
            
            logger.info(f"检索完成: '{query}' -> {len(final_results)} 个结果，耗时: {total_time:.3f}秒")
            
            return result
            
        except Exception as e:
            # 更新失败统计
            self.performance_stats["failed_queries"] += 1
            total_time = time.time() - start_time
            
            logger.error(f"检索失败: '{query}' - {e}")
            
            # 返回错误结果
            error_result = {
                "query": query,
                "results": [],
                "error": str(e),
                "stats": {
                    "total_time": total_time,
                    "error": True
                },
                "from_cache": False
            }
            
            return error_result
    
    def _merge_results(self, results: List[Dict]) -> List[Dict]:
        """合并和去重检索结果"""
        if not results:
            return []
        
        # 按文档ID去重，保留最高分数的结果
        doc_scores = {}
        
        for result in results:
            doc_id = result.get("doc_id", str(result.get("document", "")))
            if doc_id not in doc_scores or result.get("score", 0) > doc_scores[doc_id].get("score", 0):
                doc_scores[doc_id] = result
        
        # 转换为列表并按分数排序
        merged = list(doc_scores.values())
        merged.sort(key=lambda x: x.get("score", 0), reverse=True)
        
        return merged
    
    def _get_retrieval_methods(self, results: List[Dict]) -> List[str]:
        """获取使用的检索方法统计"""
        methods = set()
        for result in results:
            ret_type = result.get("retrieval_type", "unknown")
            if ret_type.startswith("reranked_"):
                methods.add("reranking")
            elif ret_type == "hybrid":
                methods.add("hybrid_search")
            elif ret_type == "bm25":
                methods.add("bm25")
            elif ret_type == "vector":
                methods.add("vector")
        
        return list(methods)
    
    def _update_stats(self, total_time: float, rewrite_time: float, 
                     retrieval_time: float, rerank_time: float, success: bool):
        """更新性能统计"""
        if success:
            self.performance_stats["successful_queries"] += 1
        
        # 更新平均时间
        total_queries = self.performance_stats["total_queries"]
        self.performance_stats["avg_query_time"] = (
            (self.performance_stats["avg_query_time"] * (total_queries - 1) + total_time) / total_queries
        )
        self.performance_stats["avg_rewrite_time"] = (
            (self.performance_stats["avg_rewrite_time"] * (total_queries - 1) + rewrite_time) / total_queries
        )
        self.performance_stats["avg_retrieval_time"] = (
            (self.performance_stats["avg_retrieval_time"] * (total_queries - 1) + retrieval_time) / total_queries
        )
        self.performance_stats["avg_rerank_time"] = (
            (self.performance_stats["avg_rerank_time"] * (total_queries - 1) + rerank_time) / total_queries
        )
        
        # 更新成功率
        self.performance_stats["success_rate"] = (
            self.performance_stats["successful_queries"] / total_queries
        )
    
    def get_performance_stats(self) -> Dict:
        """获取性能统计"""
        stats = self.performance_stats.copy()
        
        # 添加组件统计
        stats["query_rewriter"] = self.query_rewriter.get_stats()
        stats["hybrid_retriever"] = getattr(self.hybrid_retriever, 'stats', {})
        stats["reranker"] = self.reranker.get_stats()
        
        return stats
    
    def reset_stats(self):
        """重置性能统计"""
        self.performance_stats = {
            "total_queries": 0,
            "successful_queries": 0,
            "failed_queries": 0,
            "avg_query_time": 0.0,
            "avg_rewrite_time": 0.0,
            "avg_retrieval_time": 0.0,
            "avg_rerank_time": 0.0,
            "query_distribution": {},
            "success_rate": 0.0
        }
        
        # 重置组件统计
        self.query_rewriter.reset_stats()
        self.reranker.reset_stats()
        
        # 清空缓存
        self.query_cache.clear()
        
        logger.info("性能统计已重置")
    
    def clear_cache(self):
        """清空缓存"""
        self.query_cache.clear()
        logger.info("查询缓存已清空")
    
    def benchmark(self, test_queries: List[str], top_k: int = 5) -> Dict:
        """性能基准测试"""
        logger.info(f"开始基准测试: {len(test_queries)} 个查询")
        
        # 重置统计
        self.reset_stats()
        
        start_time = time.time()
        results = []
        
        for i, query in enumerate(test_queries):
            logger.info(f"测试进度: {i+1}/{len(test_queries)} - '{query}'")
            result = self.search(query, top_k, use_cache=False)
            results.append(result)
        
        total_time = time.time() - start_time
        
        # 生成基准测试报告
        stats = self.get_performance_stats()
        
        benchmark_report = {
            "test_info": {
                "query_count": len(test_queries),
                "top_k": top_k,
                "total_time": total_time,
                "avg_time_per_query": total_time / len(test_queries)
            },
            "performance_stats": stats,
            "sample_results": results[:3]  # 只保存前3个结果作为示例
        }
        
        logger.info(f"基准测试完成: 平均查询时间 {stats['avg_query_time']:.3f}秒")
        logger.info(f"成功率: {stats['success_rate']:.2%}")
        
        return benchmark_report


if __name__ == "__main__":
    # 测试代码
    logger.info("增强检索管理器测试")
    
    # 创建检索管理器
    manager = EnhancedRetrievalManager()
    
    # 测试查询
    test_queries = [
        "桂枝汤主治什么病",
        "麻黄汤的组成",
        "太阳病的症状有哪些",
        "如何治疗发热恶寒"
    ]
    
    logger.info("\n=== 单个查询测试 ===")
    for query in test_queries:
        result = manager.search(query, top_k=3)
        
        logger.info(f"\n查询: '{result['query']}'")
        logger.info(f"重写查询数: {len(result['rewritten_queries'])}")
        logger.info(f"结果数量: {result['stats']['result_count']}")
        logger.info(f"总耗时: {result['stats']['total_time']:.3f}秒")
        logger.info(f"检索方法: {result['performance']['retrieval_methods']}")
        
        for i, doc in enumerate(result['results']):
            logger.info(f"  {i+1}. [{doc['retrieval_type']}] 分数: {doc.get('score', 0):.3f}")
            logger.info(f"     {doc['document'][:80]}...")
    
    # 基准测试
    logger.info("\n=== 基准测试 ===")
    benchmark_result = manager.benchmark(test_queries, top_k=3)
    
    logger.info("基准测试结果:")
    logger.info(f"  平均查询时间: {benchmark_result['performance_stats']['avg_query_time']:.3f}秒")
    logger.info(f"  成功率: {benchmark_result['performance_stats']['success_rate']:.2%}")
    logger.info(f"  查询重写平均时间: {benchmark_result['performance_stats']['avg_rewrite_time']:.3f}秒")
    logger.info(f"  检索平均时间: {benchmark_result['performance_stats']['avg_retrieval_time']:.3f}秒")
    logger.info(f"  重排序平均时间: {benchmark_result['performance_stats']['avg_rerank_time']:.3f}秒")
