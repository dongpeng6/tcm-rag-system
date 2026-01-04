"""
执行评测
"""
import sys
from pathlib import Path

# 确保能导入上级目录的模块
sys.path.append(str(Path(__file__).parent.parent))

from rag_interface import TCMTutorAdapter
from judge_client import JudgeClient
from eval_framework import RAGEvaluator


def main():
    # ========== 配置 ==========
    # DeepSeek API（便宜好用）
    JUDGE_API_KEY = "sk-ebc86aeb9f574c3c943349cf84872f55"  # ← 改成你的真实 API Key
    JUDGE_BASE_URL = "https://api.deepseek.com"
    JUDGE_MODEL = "deepseek-chat"
    
    # 或者用阿里云通义千问
    # JUDGE_API_KEY = "sk-xxxxxx"
    # JUDGE_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    # JUDGE_MODEL = "qwen-max"
    
    TEST_DATASET = str(Path(__file__).parent / "test_dataset.json")
    
    # ========== 初始化 ==========
    print("正在初始化...")
    
    # 1. 初始化RAG系统
    rag_system = TCMTutorAdapter()
    
    # 2. 初始化裁判
    judge = JudgeClient(
        api_key=JUDGE_API_KEY,
        base_url=JUDGE_BASE_URL,
        model=JUDGE_MODEL
    )
    
    # 3. 初始化评测器
    evaluator = RAGEvaluator(
        rag_system=rag_system,
        judge_client=judge
    )
    
    # ========== 运行评测 ==========
    df = evaluator.run_evaluation(
        test_dataset_path=TEST_DATASET,
        include_baseline=True
    )
    
    # ========== 生成报告 ==========
    report = evaluator.generate_report(df)
    evaluator.save_results(df, report)


if __name__ == "__main__":
    main()