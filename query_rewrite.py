"""查询重写模块 - 提升查询理解和扩展能力"""
import json
import logging
from typing import List, Dict, Set, Optional, Tuple
import jieba
import jieba.posseg as pseg
import re

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TCMQueryExpander:
    """中医查询扩展器"""
    
    def __init__(self, config_path: str = "config_enhanced.json"):
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = json.load(f)
        
        self.query_rewrite_config = self.config["retrieval"]["query_rewrite"]
        self.max_expansions = self.query_rewrite_config["max_expansions"]
        
        # 中医术语词典
        self.tcm_terms = self._build_tcm_dictionary()
        
        # 初始化jieba分词器
        self._init_jieba()
    
    def _build_tcm_dictionary(self) -> Dict[str, List[str]]:
        """构建中医术语词典"""
        tcm_dict = {
            # 方剂类
            "桂枝汤": ["桂枝芍药汤", "桂枝芍药甘草汤", "桂枝汤方", "桂枝汤证"],
            "麻黄汤": ["麻黄汤方", "麻黄汤证", "麻黄甘草汤"],
            "小柴胡汤": ["柴胡汤", "小柴胡汤方", "小柴胡证"],
            "白虎汤": ["白虎汤方", "白虎证", "石膏知母汤"],
            
            # 症状类
            "发热": ["发烧", "身热", "体温升高", "热象"],
            "恶寒": ["怕冷", "畏寒", "恶风", "寒战"],
            "汗出": ["出汗", "自汗", "盗汗", "汗多"],
            "头痛": ["头疼", "头眩", "头晕", "头部疼痛"],
            "咳嗽": ["咳喘", "咳痰", "咳嗽气逆"],
            
            # 病证类
            "太阳病": ["太阳经病", "太阳表证", "太阳伤寒", "太阳中风"],
            "阳明病": ["阳明经病", "阳明里证", "阳明实热"],
            "少阳病": ["少阳经病", "半表半里证", "少阳胆病"],
            "太阴病": ["太阴经病", "太阴脾病", "太阴虚寒"],
            "少阴病": ["少阴经病", "少阴肾病", "少阴寒热"],
            "厥阴病": ["厥阴经病", "厥阴肝病", "上热下寒"],
            
            # 脏腑类
            "脾": ["脾脏", "脾经", "脾土", "脾胃"],
            "胃": ["胃腑", "胃经", "胃土", "脾胃"],
            "肝": ["肝脏", "肝经", "肝木", "肝胆"],
            "心": ["心脏", "心经", "心火", "心神"],
            "肾": ["肾脏", "肾经", "肾水", "肾精"],
            "肺": ["肺脏", "肺经", "肺金", "肺气"],
            
            # 药物类
            "桂枝": ["肉桂", "桂心", "桂皮"],
            "芍药": ["白芍", "赤芍", "芍药根"],
            "甘草": ["国老", "甜草", "粉甘草"],
            "生姜": ["姜", "生姜汁", "鲜姜"],
            "大枣": ["红枣", "枣", "大枣肉"],
            "麻黄": ["麻黄草", "净麻黄", "麻黄根"],
            "杏仁": ["苦杏仁", "甜杏仁", "杏核"],
            
            # 经络类
            "阳明经": ["阳明脉", "足阳明胃经", "手阳明大肠经"],
            "太阳经": ["太阳脉", "足太阳膀胱经", "手太阳小肠经"],
            "少阳经": ["少阳脉", "足少阳胆经", "手少阳三焦经"],
            "太阴经": ["太阴脉", "足太阴脾经", "手太阴肺经"],
            "少阴经": ["少阴脉", "足少阴肾经", "手少阴心经"],
            "厥阴经": ["厥阴脉", "足厥阴肝经", "手厥阴心包经"]
        }
        
        return tcm_dict
    
    def _init_jieba(self):
        """初始化jieba分词器，添加中医术语"""
        # 添加中医术语到用户词典
        for term_group in self.tcm_terms.values():
            for term in term_group:
                jieba.add_word(term)
    
    def expand_query(self, query: str) -> List[str]:
        """
        扩展查询，生成多个查询变体
        
        Args:
            query: 原始查询文本
            
        Returns:
            扩展后的查询列表
        """
        logger.info(f"开始扩展查询: '{query}'")
        
        # 获取基本扩展
        expansions = [query]  # 保留原始查询
        
        # 1. 中医术语扩展
        tcm_expansions = self._expand_tcm_terms(query)
        expansions.extend(tcm_expansions)
        
        # 2. 同义词扩展
        synonym_expansions = self._expand_synonyms(query)
        expansions.extend(synonym_expansions)
        
        # 3. 相关概念扩展
        concept_expansions = self._expand_concepts(query)
        expansions.extend(concept_expansions)
        
        # 去重并限制数量
        unique_expansions = list(dict.fromkeys(expansions))  # 保持顺序的去重
        final_expansions = unique_expansions[:self.max_expansions]
        
        logger.info(f"查询扩展完成，原始: 1 -> 扩展: {len(final_expansions)}")
        return final_expansions
    
    def _expand_tcm_terms(self, query: str) -> List[str]:
        """中医术语扩展"""
        expansions = []
        
        # 分词并查找匹配的中医术语
        words = list(jieba.cut(query))
        
        for word in words:
            if word in self.tcm_terms:
                expansions.extend(self.tcm_terms[word])
        
        # 也检查完整查询是否匹配
        if query in self.tcm_terms:
            expansions.extend(self.tcm_terms[query])
        
        return expansions
    
    def _expand_synonyms(self, query: str) -> List[str]:
        """同义词扩展"""
        synonyms = {
            "主治": ["治疗", "诊治", "医", "疗", "治"],
            "功效": ["作用", "效果", "疗效", "功能"],
            "症见": ["症状", "表现为", "可见", "出现"],
            "组成": ["配方", "配伍", "成分", "药材"],
            "用法": ["服用方法", "服用", "应用", "使用"]
        }
        
        expansions = []
        words = list(jieba.cut(query))
        
        for word in words:
            if word in synonyms:
                for synonym in synonyms[word]:
                    new_query = query.replace(word, synonym)
                    if new_query != query:
                        expansions.append(new_query)
        
        return expansions
    
    def _expand_concepts(self, query: str) -> List[str]:
        """概念扩展"""
        concept_expansions = {
            "汤": ["方", "剂", "汤剂", "方剂"],
            "病": ["证", "症", "病证", "证候"],
            "经": ["脉", "经络", "经穴"],
            "脏": ["腑", "脏腑", "内脏"]
        }
        
        expansions = []
        words = list(jieba.cut(query))
        
        for word in words:
            if word in concept_expansions:
                for concept in concept_expansions[word]:
                    new_query = query.replace(word, concept)
                    if new_query != query:
                        expansions.append(new_query)
        
        return expansions


class QueryAnalyzer:
    """查询分析器"""
    
    def __init__(self, config_path: str = "config_enhanced.json"):
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = json.load(f)
    
    def analyze_query(self, query: str) -> Dict:
        """
        分析查询的类型、复杂度和关键词
        
        Args:
            query: 查询文本
            
        Returns:
            分析结果字典
        """
        # 分词和词性标注
        words = list(jieba.cut(query))
        pos_tags = [(word, pseg.cut(word)[0].flag) for word in words]
        
        # 分析查询类型
        query_type = self._classify_query_type(query, words)
        
        # 分析复杂度
        complexity = self._analyze_complexity(words, pos_tags)
        
        # 提取关键词
        keywords = self._extract_keywords(words, pos_tags)
        
        # 分析意图
        intent = self._analyze_intent(query, words)
        
        return {
            "original_query": query,
            "words": words,
            "pos_tags": pos_tags,
            "query_type": query_type,
            "complexity": complexity,
            "keywords": keywords,
            "intent": intent,
            "word_count": len(words),
            "char_count": len(query)
        }
    
    def _classify_query_type(self, query: str, words: List[str]) -> str:
        """分类查询类型"""
        # 基于关键词和模式匹配
        if any(pattern in query for pattern in ["组成", "配方", "成分"]):
            return "composition"
        elif any(pattern in query for pattern in ["主治", "治疗", "功效", "作用"]):
            return "treatment"
        elif any(pattern in query for pattern in ["症状", "表现", "症见"]):
            return "symptom"
        elif any(pattern in query for pattern in ["用法", "服用", "应用"]):
            return "usage"
        elif any(pattern in query for pattern in ["什么", "何", "为何"]):
            return "definition"
        elif len(words) <= 3:
            return "simple"
        else:
            return "complex"
    
    def _analyze_complexity(self, words: List[str], pos_tags: List[Tuple[str, str]]) -> str:
        """分析查询复杂度"""
        word_count = len(words)
        tcm_term_count = sum(1 for word, _ in pos_tags if self._is_tcm_term(word))
        
        if word_count <= 2 and tcm_term_count <= 1:
            return "simple"
        elif word_count <= 5 and tcm_term_count <= 2:
            return "medium"
        else:
            return "complex"
    
    def _is_tcm_term(self, word: str) -> bool:
        """判断是否为中医术语"""
        tcm_expander = TCMQueryExpander()
        for term_group in tcm_expander.tcm_terms.values():
            if word in term_group:
                return True
        return word in tcm_expander.tcm_terms
    
    def _extract_keywords(self, words: List[str], pos_tags: List[Tuple[str, str]]) -> List[str]:
        """提取关键词"""
        keywords = []
        
        # 优先提取中医术语
        for word, pos in pos_tags:
            if self._is_tcm_term(word):
                keywords.append(word)
        
        # 提取名词和动词
        for word, pos in pos_tags:
            if pos.startswith(('n', 'v')) and word not in keywords:
                keywords.append(word)
        
        return keywords[:5]  # 限制关键词数量
    
    def _analyze_intent(self, query: str, words: List[str]) -> str:
        """分析查询意图"""
        intent_patterns = {
            "informational": ["什么是", "解释", "说明", "定义"],
            "procedural": ["怎么", "如何", "方法", "步骤"],
            "comparative": ["比较", "区别", "不同", "差异"],
            "evaluative": ["好不好", "有效", "推荐", "最佳"],
            "navigation": ["哪里", "什么", "哪个"]
        }
        
        for intent_type, patterns in intent_patterns.items():
            if any(pattern in query for pattern in patterns):
                return intent_type
        
        return "informational"


class QueryRewriteEngine:
    """查询重写引擎"""
    
    def __init__(self, config_path: str = "config_enhanced.json"):
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = json.load(f)
        
        self.query_rewrite_config = self.config["retrieval"]["query_rewrite"]
        
        # 初始化组件
        self.expander = TCMQueryExpander(config_path)
        self.analyzer = QueryAnalyzer(config_path)
        
        # 性能统计
        self.stats = {
            "total_queries": 0,
            "expanded_queries": 0,
            "avg_expansions_per_query": 0.0,
            "query_types": {}
        }
    
    def rewrite_query(self, query: str) -> Dict:
        """
        重写查询
        
        Args:
            query: 原始查询
            
        Returns:
            重写结果字典
        """
        self.stats["total_queries"] += 1
        
        # 分析查询
        analysis = self.analyzer.analyze_query(query)
        
        # 更新统计
        query_type = analysis["query_type"]
        if query_type not in self.stats["query_types"]:
            self.stats["query_types"][query_type] = 0
        self.stats["query_types"][query_type] += 1
        
        # 生成扩展查询
        if self.query_rewrite_config["enabled"]:
            expansions = self.expander.expand_query(query)
            self.stats["expanded_queries"] += 1
        else:
            expansions = [query]
        
        # 更新平均扩展数统计
        total_expansions = sum(self.stats["query_types"].values())
        if total_expansions > 0:
            self.stats["avg_expansions_per_query"] = self.stats["expanded_queries"] / total_expansions
        
        result = {
            "original_query": query,
            "analysis": analysis,
            "expanded_queries": expansions,
            "recommended_query": expansions[0] if expansions else query,
            "rewrite_count": len(expansions)
        }
        
        logger.info(f"查询重写完成: '{query}' -> {len(expansions)} 个变体")
        return result
    
    def get_stats(self) -> Dict:
        """获取性能统计"""
        return self.stats.copy()
    
    def reset_stats(self):
        """重置统计"""
        self.stats = {
            "total_queries": 0,
            "expanded_queries": 0,
            "avg_expansions_per_query": 0.0,
            "query_types": {}
        }


if __name__ == "__main__":
    # 测试代码
    logger.info("查询重写模块测试")
    
    # 创建重写引擎
    rewriter = QueryRewriteEngine()
    
    # 测试查询
    test_queries = [
        "桂枝汤主治什么病",
        "麻黄汤的组成",
        "太阳病的症状",
        "如何治疗发热"
    ]
    
    for query in test_queries:
        logger.info(f"\n--- 处理查询: '{query}' ---")
        result = rewriter.rewrite_query(query)
        
        logger.info(f"查询类型: {result['analysis']['query_type']}")
        logger.info(f"复杂度: {result['analysis']['complexity']}")
        logger.info(f"关键词: {result['analysis']['keywords']}")
        logger.info(f"扩展查询数量: {result['rewrite_count']}")
        
        for i, exp_query in enumerate(result['expanded_queries']):
            logger.info(f"  变体 {i+1}: {exp_query}")
    
    # 打印统计信息
    logger.info(f"\n性能统计: {rewriter.get_stats()}")
