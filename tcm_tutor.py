# """AI 中医导师系统"""
# import json
# import requests
# import chromadb
# from sentence_transformers import SentenceTransformer

# # 配置
# DB_PATH = "./tcm_chroma_db"
# EMBED_MODEL = "moka-ai/m3e-base"
# OLLAMA_URL = "http://localhost:11434/api/generate"
# LLM_MODEL = "qwen2.5:1.5b"


# class TCMTutor:
#     def __init__(self):
#         print("🚀 初始化中...")
        
#         # 加载嵌入模型
#         self.embedder = SentenceTransformer(EMBED_MODEL)
        
#         # 连接向量库
#         client = chromadb.PersistentClient(path=DB_PATH)
#         self.collection = client.get_collection("tcm_knowledge")
        
#         # 缓存上一次检索的内容（用于测验判卷）
#         self.last_context = ""
#         self.last_topic = ""
        
#         print("✅ 初始化完成\n")

#     def search(self, query: str, top_k: int = 5) -> str:
#         """检索相关文献"""
#         query_vec = self.embedder.encode([query])[0].tolist()
#         results = self.collection.query(
#             query_embeddings=[query_vec],
#             n_results=top_k
#         )
        
#         if not results["documents"][0]:
#             return ""
        
#         # 合并检索结果
#         context = "\n---\n".join(results["documents"][0])
#         return context

#     def ask_llm(self, prompt: str) -> str:
#         """调用 Ollama"""
#         try:
#             resp = requests.post(
#                 OLLAMA_URL,
#                 json={
#                     "model": LLM_MODEL,
#                     "prompt": prompt,
#                     "stream": False,
#                     "options": {"temperature": 0.3}
#                 },
#                 timeout=120
#             )
#             resp.raise_for_status()
#             return resp.json().get("response", "").strip()
#         except requests.exceptions.RequestException as e:
#             return f"[错误] 无法连接 Ollama: {e}"

#     def teach(self, topic: str):
#         """教学模式"""
#         print(f"\n📖 正在检索「{topic}」相关内容...\n")
        
#         context = self.search(topic)
#         if not context:
#             print("❌ 未找到相关内容，请换个关键词试试。")
#             return
        
#         prompt = f"""你是一位严谨的中医老师。根据以下典籍原文，向学生讲解「{topic}」。
                    
#                     【重要规则 - 必须遵守】
#                     1. 只能使用下方【典籍原文】中的内容回答
#                     2. 如果原文中没有相关信息，直接说"原文未提及此内容"
#                     3. 禁止编造任何原文中不存在的内容
#                     4. 禁止使用现代医学术语
#                     5. 回答时先引用原文，再做解释

#                     【典籍原文】
#                     {context}

#                     【要求】
#                     1. 先引用关键原文
#                     2. 用通俗语言解释含义
#                     3. 若涉及方剂，说明组成与功效
#                     4. 语气亲切，像师父带徒弟
#                     【回答格式】
#                     1. 📜 原文引用：（直接引用相关原文）
#                     2. 📖 通俗解释：（用简单语言解释）
#                     3. ⚠️ 注意：如果原文不足以回答问题，必须说明,
#                     请讲解："""

#         print("=" * 50)
#         print(self.ask_llm(prompt))
#         print("=" * 50)

#     def quiz(self, topic: str):
#         """测验模式"""
#         print(f"\n📝 正在准备「{topic}」相关测验...\n")
        
#         context = self.search(topic)
#         if not context:
#             print("❌ 未找到相关内容，请换个关键词试试。")
#             return
        
#         # 缓存，用于判卷
#         self.last_context = context
#         self.last_topic = topic
        
#         prompt = f"""你是中医考官，根据以下原文出一道单选题。

# 【典籍原文】
# {context}

# 【要求】
# 1. 题目必须基于原文
# 2. 提供 A/B/C/D 四个选项
# 3. 只出题，不要给答案
# 4. 格式：
#    题目：...
#    A. ...
#    B. ...
#    C. ...
#    D. ...

# 请出题："""

#         print("-" * 40)
#         print(self.ask_llm(prompt))
#         print("-" * 40)
        
#         # 获取答案
#         answer = input("\n请输入你的答案 (A/B/C/D): ").strip().upper()
#         if answer not in "ABCD":
#             print("无效输入")
#             return
        
#         self.evaluate(answer)

#     def evaluate(self, answer: str):
#         """判卷"""
#         print("\n🔍 正在批改...\n")
        
#         prompt = f"""你是中医老师，刚才针对「{self.last_topic}」出了一道题。

# 【参考原文】
# {self.last_context}

# 【学生答案】
# {answer}

# 请判断对错，给出正确答案，并引用原文解释原因。"""

#         print("=" * 50)
#         print(self.ask_llm(prompt))
#         print("=" * 50)


# def main():
#     tutor = TCMTutor()
    
#     print("👋 欢迎来到中医私塾！")
#     print("   输入 1 听课 | 2 测验 | q 退出\n")
    
#     while True:
#         choice = input("请选择 [1/2/q]: ").strip().lower()
        
#         if choice == "q":
#             print("👋 再见，勤加温习！")
#             break
        
#         if choice == "1":
#             topic = input("请输入学习主题（如：桂枝汤、太阳病）: ").strip()
#             if topic:
#                 tutor.teach(topic)
        
#         elif choice == "2":
#             topic = input("请输入测验主题: ").strip()
#             if topic:
#                 tutor.quiz(topic)
        
#         else:
#             print("无效输入，请重试")


# if __name__ == "__main__":
#     main()





#-----------------------ragas------------------------------
"""AI 中医导师系统 - 支持 Ragas 评测版"""
import json
import requests
import chromadb
from sentence_transformers import SentenceTransformer
from dataclasses import dataclass
from typing import Optional
from pathlib import Path
from datetime import datetime

# 配置
DB_PATH = "./tcm_chroma_db"
EMBED_MODEL = "moka-ai/m3e-base"
OLLAMA_URL = "http://localhost:11434/api/generate"
LLM_MODEL = "qwen2.5:1.5b"


@dataclass
class RAGResult:
    """RAG 结果，用于评测"""
    question: str
    answer: str
    contexts: list[str]
    reference: Optional[str] = None


class TCMTutor:
    def __init__(self):
        print("🚀 初始化中...")
        
        # 加载嵌入模型
        self.embedder = SentenceTransformer(EMBED_MODEL)
        
        # 连接向量库
        client = chromadb.PersistentClient(path=DB_PATH)
        self.collection = client.get_collection("tcm_knowledge")
        
        # 缓存
        self.last_context = ""
        self.last_topic = ""
        self.last_contexts_list = []  # 新增：保存检索结果列表
        
        # 评测日志
        self.eval_log: list[RAGResult] = []
        
        print("✅ 初始化完成\n")

    def search(self, query: str, top_k: int = 5) -> tuple[str, list[str]]:
        """
        检索相关文献
        
        Returns:
            (合并的上下文字符串, 原始文档列表)
        """
        query_vec = self.embedder.encode([query])[0].tolist()
        results = self.collection.query(
            query_embeddings=[query_vec],
            n_results=top_k
        )
        
        if not results["documents"][0]:
            return "", []
        
        # 保存原始列表（用于评测）
        docs_list = results["documents"][0]
        
        # 合并检索结果
        context = "\n---\n".join(docs_list)
        
        return context, docs_list

    def ask_llm(self, prompt: str) -> str:
        """调用 Ollama"""
        try:
            resp = requests.post(
                OLLAMA_URL,
                json={
                    "model": LLM_MODEL,
                    "prompt": prompt,
                    "stream": False,
                    "options": {"temperature": 0.3}
                },
                timeout=120
            )
            resp.raise_for_status()
            return resp.json().get("response", "").strip()
        except requests.exceptions.RequestException as e:
            return f"[错误] 无法连接 Ollama: {e}"

    def ask(self, question: str, record: bool = True) -> RAGResult:
        """
        核心问答接口（新增）
        
        Args:
            question: 用户问题
            record: 是否记录到评测日志
            
        Returns:
            RAGResult 对象，包含问题、回答、上下文
        """
        # 检索
        context, contexts_list = self.search(question)
        
        if not context:
            result = RAGResult(
                question=question,
                answer="未找到相关内容",
                contexts=[],
            )
            if record:
                self.eval_log.append(result)
            return result
        
        # 构建 prompt
        prompt = f"""你是一位严谨的中医老师。根据以下典籍原文回答问题。
                    
【重要规则 - 必须遵守】
1. 只能使用下方【典籍原文】中的内容回答
2. 如果原文中没有相关信息，直接说"原文未提及此内容"
3. 禁止编造任何原文中不存在的内容
4. 回答时先引用原文，再做解释

【典籍原文】
{context}

【问题】
{question}

【回答】"""

        # 生成回答
        answer = self.ask_llm(prompt)
        
        # 构建结果
        result = RAGResult(
            question=question,
            answer=answer,
            contexts=contexts_list,
        )
        
        # 记录日志
        if record:
            self.eval_log.append(result)
        
        return result

    def teach(self, topic: str):
        """教学模式"""
        print(f"\n📖 正在检索「{topic}」相关内容...\n")
        
        context, contexts_list = self.search(topic)
        self.last_contexts_list = contexts_list  # 保存用于评测
        
        if not context:
            print("❌ 未找到相关内容，请换个关键词试试。")
            return
        
        prompt = f"""你是一位严谨的中医老师。根据以下典籍原文，向学生讲解「{topic}」。
                    
【重要规则 - 必须遵守】
1. 只能使用下方【典籍原文】中的内容回答
2. 如果原文中没有相关信息，直接说"原文未提及此内容"
3. 禁止编造任何原文中不存在的内容
4. 禁止使用现代医学术语
5. 回答时先引用原文，再做解释

【典籍原文】
{context}

【要求】
1. 先引用关键原文
2. 用通俗语言解释含义
3. 若涉及方剂，说明组成与功效
4. 语气亲切，像师父带徒弟

【回答格式】
1. 📜 原文引用：（直接引用相关原文）
2. 📖 通俗解释：（用简单语言解释）
3. ⚠️ 注意：如果原文不足以回答问题，必须说明

请讲解："""

        answer = self.ask_llm(prompt)
        
        print("=" * 50)
        print(answer)
        print("=" * 50)
        
        # 记录到评测日志
        self.eval_log.append(RAGResult(
            question=f"讲解：{topic}",
            answer=answer,
            contexts=contexts_list,
        ))

    def quiz(self, topic: str):
        """测验模式"""
        print(f"\n📝 正在准备「{topic}」相关测验...\n")
        
        context, contexts_list = self.search(topic)
        if not context:
            print("❌ 未找到相关内容，请换个关键词试试。")
            return
        
        # 缓存
        self.last_context = context
        self.last_topic = topic
        self.last_contexts_list = contexts_list
        
        prompt = f"""你是中医考官，根据以下原文出一道单选题。

【典籍原文】
{context}

【要求】
1. 题目必须基于原文
2. 提供 A/B/C/D 四个选项
3. 只出题，不要给答案
4. 格式：
   题目：...
   A. ...
   B. ...
   C. ...
   D. ...

请出题："""

        print("-" * 40)
        print(self.ask_llm(prompt))
        print("-" * 40)
        
        answer = input("\n请输入你的答案 (A/B/C/D): ").strip().upper()
        if answer not in "ABCD":
            print("无效输入")
            return
        
        self.evaluate(answer)

    def evaluate(self, answer: str):
        """判卷"""
        print("\n🔍 正在批改...\n")
        
        prompt = f"""你是中医老师，刚才针对「{self.last_topic}」出了一道题。

【参考原文】
{self.last_context}

【学生答案】
{answer}

请判断对错，给出正确答案，并引用原文解释原因。"""

        result = self.ask_llm(prompt)
        
        print("=" * 50)
        print(result)
        print("=" * 50)
        
        # 记录评测日志
        self.eval_log.append(RAGResult(
            question=f"测验判卷：{self.last_topic}，学生答案：{answer}",
            answer=result,
            contexts=self.last_contexts_list,
        ))

    # ============ 评测相关方法 ============
    
    def get_eval_samples(self) -> list[dict]:
        """
        获取评测数据（供 Ragas 使用）
        
        Returns:
            符合 Ragas 格式的数据列表
        """
        samples = []
        for r in self.eval_log:
            samples.append({
                "question": r.question,
                "answer": r.answer,
                "contexts": r.contexts,
                "reference": r.reference,
            })
        return samples
    
    def save_eval_log(self, filepath: str = None):
        """保存评测日志到文件"""
        if filepath is None:
            Path("./eval_logs").mkdir(exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filepath = f"./eval_logs/rag_log_{timestamp}.json"
        
        samples = self.get_eval_samples()
        
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(samples, f, ensure_ascii=False, indent=2)
        
        print(f"📁 评测日志已保存: {filepath} ({len(samples)} 条)")
        return filepath
    
    def clear_eval_log(self):
        """清空评测日志"""
        self.eval_log = []
        print("🗑️ 评测日志已清空")
    
    def batch_ask(self, questions: list[str]) -> list[RAGResult]:
        """
        批量问答（用于评测）
        
        Args:
            questions: 问题列表
            
        Returns:
            RAGResult 列表
        """
        results = []
        for i, q in enumerate(questions, 1):
            print(f"[{i}/{len(questions)}] {q[:30]}...")
            result = self.ask(q)
            results.append(result)
        return results


def main():
    tutor = TCMTutor()
    
    print("👋 欢迎来到中医私塾！")
    print("   1 听课 | 2 测验 | 3 问答 | 4 导出日志 | q 退出\n")
    
    while True:
        choice = input("请选择 [1/2/3/4/q]: ").strip().lower()
        
        if choice == "q":
            # 退出前询问是否保存日志
            if tutor.eval_log:
                save = input(f"有 {len(tutor.eval_log)} 条记录，是否保存？[y/n]: ").strip().lower()
                if save == "y":
                    tutor.save_eval_log()
            print("👋 再见，勤加温习！")
            break
        
        elif choice == "1":
            topic = input("请输入学习主题（如：桂枝汤、太阳病）: ").strip()
            if topic:
                tutor.teach(topic)
        
        elif choice == "2":
            topic = input("请输入测验主题: ").strip()
            if topic:
                tutor.quiz(topic)
        
        elif choice == "3":
            question = input("请输入问题: ").strip()
            if question:
                result = tutor.ask(question)
                print("\n" + "=" * 50)
                print(result.answer)
                print("=" * 50 + "\n")
        
        elif choice == "4":
            if tutor.eval_log:
                tutor.save_eval_log()
            else:
                print("暂无记录")
        
        else:
            print("无效输入，请重试")


if __name__ == "__main__":
    main()