"""
RAG系统评测主框架 - 优化版
"""
import json
import pandas as pd
import numpy as np
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional
from dataclasses import dataclass, asdict
from tqdm import tqdm

from rag_interface import TCMTutorAdapter, RAGResponse
from judge_client import JudgeClient
from metrics import METRIC_PROMPTS
"""
RAG系统评测主框架 - 优化版
"""
import sys
from pathlib import Path

# 添加当前目录到路径
sys.path.insert(0, str(Path(__file__).parent))

import json
import pandas as pd
import numpy as np

@dataclass
class EvalResult:
    """单条评测结果"""
    id: str
    category: str
    difficulty: str
    question: str
    ground_truth: str
    ai_answer: str
    retrieved_context: str
    
    # 5维评分
    context_relevance: Optional[float] = None
    faithfulness: Optional[float] = None
    answer_relevancy: Optional[float] = None
    answer_correctness: Optional[float] = None
    persona_compliance: Optional[float] = None
    
    # 详细评语
    context_relevance_reason: str = ""
    faithfulness_reason: str = ""
    answer_relevancy_reason: str = ""
    answer_correctness_reason: str = ""
    persona_compliance_reason: str = ""
    
    # 基线对比
    baseline_answer: str = ""
    baseline_correctness: Optional[float] = None


class RAGEvaluator:
    """RAG系统评测器"""
    
    def __init__(
        self,
        rag_system: TCMTutorAdapter,
        judge_client: JudgeClient,
        output_dir: str = "./eval_results"
    ):
        self.rag = rag_system
        self.judge = judge_client
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
    def load_test_dataset(self, path: str) -> List[Dict]:
        """加载测试数据集"""
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    
    def evaluate_single(
        self, 
        test_item: Dict,
        include_baseline: bool = True
    ) -> EvalResult:
        """评测单个问题"""
        
        question = test_item["question"]
        ground_truth = test_item.get("ground_truth", "")
        key_points = test_item.get("key_points", [])
        
        # Step 1: 运行RAG系统
        rag_response: RAGResponse = self.rag.query(question)
        context_str = "\n\n".join(rag_response.retrieved_contexts)
        
        # Step 2: 运行基线（可选）
        baseline_answer = ""
        if include_baseline:
            baseline_answer = self.rag.query_without_rag(question)
        
        # Step 3: 初始化结果
        result = EvalResult(
            id=test_item["id"],
            category=test_item.get("category", "unknown"),
            difficulty=test_item.get("difficulty", "unknown"),
            question=question,
            ground_truth=ground_truth,
            ai_answer=rag_response.answer,
            retrieved_context=context_str[:500] + "..." if len(context_str) > 500 else context_str,
            baseline_answer=baseline_answer
        )
        
        # Step 4: 多维度评分
        # 4.1 检索相关性
        eval_result = self.judge.judge(
            METRIC_PROMPTS["context_relevance"].format(
                question=question,
                context=context_str
            )
        )
        if eval_result:
            result.context_relevance = eval_result["score"]
            result.context_relevance_reason = eval_result.get("reason", "")
        
        # 4.2 忠实度
        eval_result = self.judge.judge(
            METRIC_PROMPTS["faithfulness"].format(
                context=context_str,
                answer=rag_response.answer
            )
        )
        if eval_result:
            result.faithfulness = eval_result["score"]
            result.faithfulness_reason = eval_result.get("reason", "")
        
        # 4.3 答案相关性
        eval_result = self.judge.judge(
            METRIC_PROMPTS["answer_relevancy"].format(
                question=question,
                answer=rag_response.answer
            )
        )
        if eval_result:
            result.answer_relevancy = eval_result["score"]
            result.answer_relevancy_reason = eval_result.get("reason", "")
        
        # 4.4 答案正确性（需要ground_truth）
        if ground_truth:
            eval_result = self.judge.judge(
                METRIC_PROMPTS["answer_correctness"].format(
                    question=question,
                    ground_truth=ground_truth,
                    answer=rag_response.answer,
                    key_points=", ".join(key_points) if key_points else "无"
                )
            )
            if eval_result:
                result.answer_correctness = eval_result["score"]
                result.answer_correctness_reason = eval_result.get("reason", "")
            
            # 基线正确性对比
            if baseline_answer:
                baseline_eval = self.judge.judge(
                    METRIC_PROMPTS["answer_correctness"].format(
                        question=question,
                        ground_truth=ground_truth,
                        answer=baseline_answer,
                        key_points=", ".join(key_points) if key_points else "无"
                    )
                )
                if baseline_eval:
                    result.baseline_correctness = baseline_eval["score"]
        
        # 4.5 人设符合度
        eval_result = self.judge.judge(
            METRIC_PROMPTS["persona_compliance"].format(
                answer=rag_response.answer
            )
        )
        if eval_result:
            result.persona_compliance = eval_result["score"]
            result.persona_compliance_reason = eval_result.get("reason", "")
        
        return result
    
    def run_evaluation(
        self,
        test_dataset_path: str,
        include_baseline: bool = True
    ) -> pd.DataFrame:
        """运行完整评测"""
        
        test_data = self.load_test_dataset(test_dataset_path)
        results: List[EvalResult] = []
        
        print(f"🚀 开始评测，共 {len(test_data)} 个测试用例")
        print(f"{'='*60}")
        
        for item in tqdm(test_data, desc="评测进度"):
            result = self.evaluate_single(item, include_baseline)
            results.append(result)
        
        # 转换为DataFrame
        df = pd.DataFrame([asdict(r) for r in results])
        return df
    
    
        """生成统计报告"""
        
        metrics = [
            "context_relevance", 
            "faithfulness", 
            "answer_relevancy",
            "answer_correctness",
            "persona_compliance"
        ]
        
        report = {
            "timestamp": datetime.now().isoformat(),
            "total_samples": len(df),
            "overall_metrics": {},
            "by_difficulty": {},
            "by_category": {},
            "rag_vs_baseline": {}
        }
        
        # 总体指标
        for metric in metrics:
            valid_scores = df[metric].dropna()
            if len(valid_scores) > 0:
                report["overall_metrics"][metric] = {
                    "mean": round(valid_scores.mean(), 2),
                    "std": round(valid_scores.std(), 2),
                    "min": round(valid_scores.min(), 2),
                    "max": round(valid_scores.max(), 2),
                    "median": round(valid_scores.median(), 2)
                }
        
        # 按难度分层
        for difficulty in df["difficulty"].unique():
            subset = df[df["difficulty"] == difficulty]
            report["by_difficulty"][difficulty] = {
                metric: round(subset[metric].dropna().mean(), 2)
                for metric in metrics
                if len(subset[metric].dropna()) > 0
            }
        
        # 按类型分层
        for category in df["category"].unique():
            subset = df[df["category"] == category]
            report["by_category"][category] = {
                metric: round(subset[metric].dropna().mean(), 2)
                for metric in metrics
                if len(subset[metric].dropna()) > 0
            }
        
        # RAG vs 基线对比
        rag_scores = df["answer_correctness"].dropna()
        baseline_scores = df["baseline_correctness"].dropna()
        
        if len(rag_scores) > 0 and len(baseline_scores) > 0:
            report["rag_vs_baseline"] = {
                "rag_avg_correctness": round(rag_scores.mean(), 2),
                "baseline_avg_correctness": round(baseline_scores.mean(), 2),
                "improvement": round(rag_scores.mean() - baseline_scores.mean(), 2),
                "rag_win_rate": round(
                    (df["answer_correctness"] > df["baseline_correctness"]).mean() * 100, 1
                )
            }
        
        return report
    def generate_report(self, df: pd.DataFrame) -> Dict:
        metrics = ["context_relevance", "faithfulness", "answer_relevancy", "answer_correctness"]
        
        report = {
            "timestamp": datetime.now().isoformat(),
            "total_samples": int(len(df)),  # 转换为 int
            "overall_metrics": {},
            "by_difficulty": {},
            "rag_vs_baseline": {}
        }
    
        # 总体指标
        for metric in metrics:
            valid_scores = df[metric].dropna()
            if len(valid_scores) > 0:
                report["overall_metrics"][metric] = {
                    "mean": float(round(valid_scores.mean(), 2)),
                    "std": float(round(valid_scores.std(), 2)),
                    "min": float(round(valid_scores.min(), 2)),
                    "max": float(round(valid_scores.max(), 2)),
                }
        
        # 按难度分层
        for difficulty in df["difficulty"].unique():
            subset = df[df["difficulty"] == difficulty]
            report["by_difficulty"][str(difficulty)] = {}
            for metric in metrics:
                valid = subset[metric].dropna()
                if len(valid) > 0:
                    report["by_difficulty"][str(difficulty)][metric] = float(round(valid.mean(), 2))
        
        # RAG vs 基线
        rag_scores = df["answer_correctness"].dropna()
        baseline_scores = df["baseline_correctness"].dropna()
        
        if len(rag_scores) > 0 and len(baseline_scores) > 0:
            report["rag_vs_baseline"] = {
                "rag_avg": float(round(rag_scores.mean(), 2)),
                "baseline_avg": float(round(baseline_scores.mean(), 2)),
                "improvement": float(round(rag_scores.mean() - baseline_scores.mean(), 2)),
            }
        
        return report


    def save_results(self, df: pd.DataFrame, report: Dict):
        """保存结果"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 保存详细数据
        excel_path = self.output_dir / f"eval_details_{timestamp}.xlsx"
        df.to_excel(excel_path, index=False)
        
        # 保存报告
        report_path = self.output_dir / f"eval_report_{timestamp}.json"
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        
        # 打印摘要
        self._print_summary(report)
        
        print(f"\n📁 结果已保存:")
        print(f"   详细数据: {excel_path}")
        print(f"   统计报告: {report_path}")
        
    def _print_summary(self, report: Dict):
        print("\n" + "=" * 60)
        print("📊 RAG 系统评测报告")
        print("=" * 60)
        
        metric_names = {
            "context_relevance": "检索相关性",
            "faithfulness": "回答忠实度",
            "answer_relevancy": "答案相关性",
            "answer_correctness": "答案正确性",
        }
        
        print("\n【总体评分】(1-10分)")
        for metric, stats in report.get("overall_metrics", {}).items():
            name = metric_names.get(metric, metric)
            print(f"  {name}: {stats['mean']:.1f} ± {stats['std']:.1f}")
        
        if report.get("rag_vs_baseline"):
            rvb = report["rag_vs_baseline"]
            print("\n【RAG vs 纯LLM 对比】")
            print(f"  RAG 平均正确性:   {rvb.get('rag_avg', 0):.1f}")
            print(f"  纯LLM 平均正确性: {rvb.get('baseline_avg', 0):.1f}")
            print(f"  RAG 提升:         +{rvb.get('improvement', 0):.1f}")
        
        if report.get("by_difficulty"):
            print("\n【按难度分层】")
            for diff, scores in report["by_difficulty"].items():
                if scores:
                    avg = sum(scores.values()) / len(scores)
                    print(f"  {diff}: 平均 {avg:.1f}")
        
        print("=" * 60)