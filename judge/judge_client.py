"""
裁判模型客户端 - 带重试、缓存、限流处理
"""
import json
import time
import hashlib
from pathlib import Path
from typing import Dict, Any, Optional
from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential
# export DEEPSEEK_API_KEY="sk-ebc86aeb9f574c3c943349cf84872f55"

class JudgeClient:
    """裁判模型客户端"""
    
    def __init__(
        self,
        api_key: str="sk-ebc86aeb9f574c3c943349cf84872f55",
        base_url: str = "https://api.deepseek.com",
        model: str = "deepseek-chat",
        cache_dir: str = "./eval_cache"
    ):
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = model
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(exist_ok=True)
        
    def _get_cache_key(self, prompt: str) -> str:
        """生成缓存键"""
        return hashlib.md5(prompt.encode()).hexdigest()
    
    def _load_cache(self, key: str) -> Optional[Dict]:
        """加载缓存"""
        cache_file = self.cache_dir / f"{key}.json"
        if cache_file.exists():
            return json.loads(cache_file.read_text(encoding="utf-8"))
        return None
    
    def _save_cache(self, key: str, data: Dict):
        """保存缓存"""
        cache_file = self.cache_dir / f"{key}.json"
        cache_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10)
    )
    def _call_api(self, prompt: str) -> str:
        """调用API（带重试）"""
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            response_format={"type": "json_object"}
        )
        return response.choices[0].message.content
    
    def judge(self, prompt: str, use_cache: bool = True) -> Dict[str, Any]:
        """
        执行评判
        
        Returns:
            包含 score, reason 的字典；失败时返回 None（而非假数据）
        """
        cache_key = self._get_cache_key(prompt)
        
        # 尝试读取缓存
        if use_cache:
            cached = self._load_cache(cache_key)
            if cached:
                return cached
        
        try:
            response_text = self._call_api(prompt)
            result = json.loads(response_text)
            
            # 验证返回格式
            if "score" not in result:
                raise ValueError("Missing 'score' in response")
            
            # 缓存结果
            self._save_cache(cache_key, result)
            return result
            
        except json.JSONDecodeError as e:
            print(f"⚠️ JSON解析失败: {e}")
            return None  # 返回None而非假数据
        except Exception as e:
            print(f"⚠️ API调用失败: {e}")
            return None