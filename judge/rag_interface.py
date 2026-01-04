# """
# RAG系统统一接口 - 适配 TCMTutor
# """
# import sys
# from pathlib import Path
# from dataclasses import dataclass
# from typing import List
# from abc import ABC, abstractmethod

# # 添加上级目录到路径
# sys.path.append(str(Path(__file__).parent.parent))


# @dataclass
# class RAGResponse:
#     """RAG系统响应的标准格式"""
#     question: str
#     answer: str
#     retrieved_contexts: List[str]
#     sources: List[str]


# class BaseRAGSystem(ABC):
#     """RAG系统抽象基类"""
    
#     @abstractmethod
#     def query(self, question: str) -> RAGResponse:
#         pass
    
#     @abstractmethod
#     def query_without_rag(self, question: str) -> str:
#         pass


# class TCMTutorAdapter(BaseRAGSystem):
#     """适配器：将 TCMTutor 包装成标准接口"""
    
#     def __init__(self):
#         from tcm_tutor import TCMTutor
#         self.tutor = TCMTutor()
    
#     def query(self, question: str) -> RAGResponse:
#         """执行RAG查询"""
        
#         # 1. 检索相关文档
#         context = self.tutor.search(question, top_k=3)
        
#         if not context:
#             return RAGResponse(
#                 question=question,
#                 answer="未找到相关内容。",
#                 retrieved_contexts=[],
#                 sources=[]
#             )
        
#         # 2. 构建prompt（复用你原有的教学prompt风格）
#         prompt = f"""你是一位中医老师，根据以下典籍原文，回答学生的问题。

# 【典籍原文】
# {context}

# 【学生问题】
# {question}

# 【要求】
# 1. 先引用关键原文
# 2. 用通俗语言解释含义
# 3. 若涉及方剂，说明组成与功效
# 4. 语气亲切，像师父带徒弟
# 5. 只根据原文回答，不要编造

# 请回答："""

#         # 3. 调用LLM
#         answer = self.tutor.ask_llm(prompt)
        
#         # 4. 解析检索到的文档（按分隔符拆分）
#         contexts = context.split("\n---\n") if context else []
        
#         return RAGResponse(
#             question=question,
#             answer=answer,
#             retrieved_contexts=contexts,
#             sources=["中医典籍"] * len(contexts)  # 你的代码没存来源，用通用标签
#         )
    
#     def query_without_rag(self, question: str) -> str:
#         """纯LLM回答（不使用RAG检索）"""
        
#         prompt = f"""你是一位中医老师，请回答以下问题。

# 【问题】
# {question}

# 请回答："""

#         return self.tutor.ask_llm(prompt)

"""
RAG系统统一接口 - 适配 TCMTutor（无LangChain依赖）
"""
import sys
from pathlib import Path
from dataclasses import dataclass
from typing import List
from abc import ABC, abstractmethod

# 添加上级目录到路径
sys.path.append(str(Path(__file__).parent.parent))


@dataclass
class RAGResponse:
    """RAG系统响应的标准格式"""
    question: str
    answer: str
    retrieved_contexts: List[str]
    sources: List[str]


class BaseRAGSystem(ABC):
    @abstractmethod
    def query(self, question: str) -> RAGResponse:
        pass
    
    @abstractmethod
    def query_without_rag(self, question: str) -> str:
        pass


class TCMTutorAdapter(BaseRAGSystem):
    """适配你的 TCMTutor"""
    
    def __init__(self):
        from tcm_tutor import TCMTutor
        self.tutor = TCMTutor()
    
    def query(self, question: str) -> RAGResponse:
        """执行RAG查询"""
        
        # 1. 检索相关文档（使用你原有的search方法）
        context = self.tutor.search(question, top_k=3)
        
        if not context:
            return RAGResponse(
                question=question,
                answer="未找到相关内容。",
                retrieved_contexts=[],
                sources=[]
            )
        
        # 2. 构建prompt（复用你原有的教学风格）
        prompt = f"""你是一位中医老师，根据以下典籍原文，回答学生的问题。

【典籍原文】
{context}

【学生问题】
{question}

【要求】
1. 先引用关键原文
2. 用通俗语言解释含义
3. 若涉及方剂，说明组成与功效
4. 只根据原文回答，不要编造

请回答："""

        # 3. 调用LLM（使用你原有的ask_llm方法）
        answer = self.tutor.ask_llm(prompt)
        
        # 4. 拆分检索到的文档
        contexts = context.split("\n---\n") if context else []
        
        return RAGResponse(
            question=question,
            answer=answer,
            retrieved_contexts=contexts,
            sources=["中医典籍"] * len(contexts)
        )
    
    def query_without_rag(self, question: str) -> str:
        """纯LLM回答（不使用RAG检索）"""
        prompt = f"你是一位中医老师，请回答以下问题：{question}"
        return self.tutor.ask_llm(prompt)