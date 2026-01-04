# """
# tcm_ragas_eval.py - 使用硅基流动 DeepSeek-V3 进行评测
# """

# import os
# import json
# import math
# import pandas as pd
# from pathlib import Path
# from datetime import datetime

# from ragas import EvaluationDataset, SingleTurnSample
# from ragas import evaluate as ragas_evaluate
# from ragas.metrics import Faithfulness, ResponseRelevancy
# from ragas.llms import LangchainLLMWrapper
# from ragas.embeddings import LangchainEmbeddingsWrapper
# from langchain_openai import ChatOpenAI
# from langchain_community.embeddings import HuggingFaceEmbeddings


# class TCMRagasEvaluator:
#     """中医RAG评测器 - 使用硅基流动"""
    
#     def __init__(self, api_key: str):
#         self.api_key = api_key
#         self.output_dir = Path("./eval_results")
#         self.output_dir.mkdir(exist_ok=True)
        
#         self._init_llm()
#         self._init_embeddings()
        
#     def _init_llm(self):
#         """初始化 Qwen 模型（通过硅基流动）"""
#         print("🤖 初始化裁判模型: Qwen2.5-72B-Instruct (硅基流动)")
        
#         llm = ChatOpenAI(
#             model="Qwen/Qwen2.5-72B-Instruct",  # Qwen 2.5 72B
#             api_key=self.api_key,
#             base_url="https://api.siliconflow.cn/v1",
#             temperature=0,
#         )
#         self.llm = LangchainLLMWrapper(llm)
        
#     def _init_embeddings(self):
#         """初始化嵌入模型"""
#         print("📐 初始化嵌入模型: m3e-base")
        
#         emb = HuggingFaceEmbeddings(
#             model_name="moka-ai/m3e-base",
#             model_kwargs={"device": "cpu"},
#         )
#         self.embeddings = LangchainEmbeddingsWrapper(emb)
    
#     def evaluate(self, samples: list[dict]) -> dict:
#         """执行评测"""
        
#         # 构建数据集
#         eval_samples = []
#         for s in samples:
#             if not s.get("contexts") or not s.get("answer"):
#                 print(f"⚠️ 跳过无效数据: {s.get('question', '')[:20]}...")
#                 continue
            
#             sample = SingleTurnSample(
#                 user_input=s["question"],
#                 response=s["answer"],
#                 retrieved_contexts=s["contexts"],
#             )
#             eval_samples.append(sample)
        
#         if not eval_samples:
#             print("❌ 没有有效数据")
#             return {}
        
#         dataset = EvaluationDataset(samples=eval_samples)
        
#         print(f"\n🔍 开始评测 {len(eval_samples)} 条数据...")
#         print("-" * 50)
        
#         # 执行评测
#         result = ragas_evaluate(
#             dataset=dataset,
#             metrics=[Faithfulness(), ResponseRelevancy()],
#             llm=self.llm,
#             embeddings=self.embeddings,
#         )
        
#         # 处理结果
#         df = result.to_pandas()
        
#         # 保存CSV
#         timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
#         csv_path = self.output_dir / f"result_{timestamp}.csv"
#         df.to_csv(csv_path, index=False, encoding="utf-8-sig")
        
#         # 打印结果
#         print("\n" + "=" * 50)
#         print("📈 评测结果汇总")
#         print("=" * 50)
        
#         results = {}
#         for col in df.columns:
#             if col in ["user_input", "response", "retrieved_contexts"]:
#                 continue
            
#             values = df[col].dropna()
#             if len(values) > 0:
#                 avg = float(values.mean())
#                 results[col] = avg
                
#                 bar_len = int(avg * 20)
#                 bar = "█" * bar_len + "░" * (20 - bar_len)
#                 print(f"{col:25s} {bar} {avg:.2%}")
#             else:
#                 print(f"{col:25s} [无有效数据]")
        
#         print("=" * 50)
#         print(f"📁 详细结果: {csv_path}")
        
#         return results


# def create_test_samples():
#     """测试数据"""
#     return [
#         {
#             "question": "桂枝汤的组成有哪些？",
#             "answer": "根据《伤寒论》记载，桂枝汤由桂枝、芍药、甘草、生姜、大枣五味药组成。",
#             "contexts": [
#                 "桂枝汤方：桂枝三两（去皮），芍药三两，甘草二两（炙），生姜三两（切），大枣十二枚（擘）。"
#             ],
#         },
#         {
#             "question": "太阳病的提纲是什么？",
#             "answer": "太阳病的主要表现是脉浮、头项强痛、恶寒。",
#             "contexts": [
#                 "太阳之为病，脉浮，头项强痛而恶寒。"
#             ],
#         },
#         {
#             "question": "麻黄汤主治什么？",
#             "answer": "麻黄汤主治太阳伤寒表实证，症见恶寒发热、头身疼痛、无汗而喘、脉浮紧。",
#             "contexts": [
#                 "太阳病，头痛发热，身疼腰痛，骨节疼痛，恶风无汗而喘者，麻黄汤主之。"
#             ],
#         },
#     ]


# if __name__ == "__main__":
#     # ============================================
#     #        填写你的硅基流动 API Key
#     # ============================================
    
#     API_KEY = "sk-uwqfgpiwoodbzvhaovwdzksuzagwppxdkbosabrudqynkvra"
    
#     # ============================================
    
#     evaluator = TCMRagasEvaluator(api_key=API_KEY)
#     samples = create_test_samples()
#     results = evaluator.evaluate(samples)


"""
tcm_ragas_eval.py - 完整四指标评测
"""

import os
import json
import math
import pandas as pd
from pathlib import Path
from datetime import datetime

from ragas import EvaluationDataset, SingleTurnSample
from ragas import evaluate as ragas_evaluate
from ragas.metrics import Faithfulness, ResponseRelevancy, ContextPrecision, ContextRecall
from ragas.llms import LangchainLLMWrapper
from ragas.embeddings import LangchainEmbeddingsWrapper
from langchain_openai import ChatOpenAI
from langchain_community.embeddings import HuggingFaceEmbeddings

import warnings
warnings.filterwarnings("ignore")


class TCMRagasEvaluator:
    """中医RAG评测器"""
    
    def __init__(self, api_key: str, model: str = "Qwen/Qwen2.5-32B-Instruct"):
        self.api_key = api_key
        self.model = model
        self.output_dir = Path("./eval_results")
        self.output_dir.mkdir(exist_ok=True)
        
        self._init_llm()
        self._init_embeddings()
        
    def _init_llm(self):
        print(f"🤖 初始化裁判模型: {self.model}")
        llm = ChatOpenAI(
            model=self.model,
            api_key=self.api_key,
            base_url="https://api.siliconflow.cn/v1",
            temperature=0,
        )
        self.llm = LangchainLLMWrapper(llm)
        
    def _init_embeddings(self):
        print("📐 初始化嵌入模型: m3e-base")
        emb = HuggingFaceEmbeddings(
            model_name="moka-ai/m3e-base",
            model_kwargs={"device": "cpu"},
        )
        self.embeddings = LangchainEmbeddingsWrapper(emb)
    
    def evaluate(self, samples: list[dict], full_metrics: bool = False) -> dict:
        """
        执行评测
        
        Args:
            samples: 评测数据
            full_metrics: 是否使用全部4个指标（需要reference）
        """
        
        # 构建数据集
        eval_samples = []
        for s in samples:
            if not s.get("contexts") or not s.get("answer"):
                continue
            
            sample = SingleTurnSample(
                user_input=s["question"],
                response=s["answer"],
                retrieved_contexts=s["contexts"],
                reference=s.get("reference"),  # 标准答案
            )
            eval_samples.append(sample)
        
        if not eval_samples:
            print("❌ 没有有效数据")
            return {}
        
        dataset = EvaluationDataset(samples=eval_samples)
        
        # 选择指标
        if full_metrics:
            # 检查是否都有 reference
            has_ref = all(s.get("reference") for s in samples)
            if has_ref:
                metrics = [
                    Faithfulness(),
                    ResponseRelevancy(),
                    ContextPrecision(),
                    ContextRecall(),
                ]
                print("📊 使用完整4指标评测")
            else:
                metrics = [Faithfulness(), ResponseRelevancy()]
                print("⚠️ 缺少 reference，仅使用2指标")
        else:
            metrics = [Faithfulness(), ResponseRelevancy()]
        
        print(f"\n🔍 开始评测 {len(eval_samples)} 条数据...")
        print("-" * 50)
        
        result = ragas_evaluate(
            dataset=dataset,
            metrics=metrics,
            llm=self.llm,
            embeddings=self.embeddings,
        )
        
        df = result.to_pandas()
        
        # 保存
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        csv_path = self.output_dir / f"result_{timestamp}.csv"
        df.to_csv(csv_path, index=False, encoding="utf-8-sig")
        
        # 打印结果
        print("\n" + "=" * 50)
        print("📈 评测结果汇总")
        print("=" * 50)
        
        results = {}
        skip_cols = ["user_input", "response", "retrieved_contexts", "reference"]
        
        for col in df.columns:
            if col in skip_cols:
                continue
            
            values = df[col].dropna()
            if len(values) > 0:
                avg = float(values.mean())
                results[col] = avg
                bar_len = int(avg * 20)
                bar = "█" * bar_len + "░" * (20 - bar_len)
                
                # 评价等级
                if avg >= 0.9:
                    grade = "✅ 优秀"
                elif avg >= 0.7:
                    grade = "⚠️ 中等"
                else:
                    grade = "❌ 需改进"
                
                print(f"{col:25s} {bar} {avg:.2%} {grade}")
            else:
                print(f"{col:25s} [无有效数据]")
        
        print("=" * 50)
        print(f"📁 详细结果: {csv_path}")
        
        return results


def create_test_samples():
    """测试数据 - 包含标准答案"""
    return [
        {
            "question": "桂枝汤的组成有哪些？",
            "answer": "根据《伤寒论》记载，桂枝汤由桂枝、芍药、甘草、生姜、大枣五味药组成。",
            "contexts": [
                "桂枝汤方：桂枝三两（去皮），芍药三两，甘草二两（炙），生姜三两（切），大枣十二枚（擘）。"
            ],
            "reference": "桂枝汤由桂枝、芍药、甘草、生姜、大枣组成。",  # 标准答案
        },
        {
            "question": "太阳病的提纲是什么？",
            "answer": "太阳病的主要表现是脉浮、头项强痛、恶寒。",
            "contexts": [
                "太阳之为病，脉浮，头项强痛而恶寒。"
            ],
            "reference": "太阳之为病，脉浮，头项强痛而恶寒。",  # 标准答案
        },
        {
            "question": "麻黄汤主治什么？",
            "answer": "麻黄汤主治太阳伤寒表实证，症见恶寒发热、头身疼痛、无汗而喘、脉浮紧。",
            "contexts": [
                "太阳病，头痛发热，身疼腰痛，骨节疼痛，恶风无汗而喘者，麻黄汤主之。"
            ],
            "reference": "麻黄汤主治太阳伤寒，头痛发热，身疼腰痛，骨节疼痛，恶风无汗而喘。",  # 标准答案
        },
    ]


if __name__ == "__main__":
    # ============================================
    API_KEY = "sk-uwqfgpiwoodbzvhaovwdzksuzagwppxdkbosabrudqynkvra"
    MODEL = "Qwen/Qwen2.5-72B-Instruct"
    # ============================================
    
    evaluator = TCMRagasEvaluator(api_key=API_KEY, model=MODEL)
    samples = create_test_samples()
    
    # full_metrics=True 启用全部4个指标
    results = evaluator.evaluate(samples, full_metrics=True)    