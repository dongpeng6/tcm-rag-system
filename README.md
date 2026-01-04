# 中医RAG系统 - 项目文档

## 项目简介

这是一个基于中医经典古籍的智能学习系统，采用RAG（检索增强生成）技术，为用户提供：

- 📖 **智能学习**: 基于古籍原文的AI导师讲解
- 📝 **互动测验**: 智能出题和实时批改  
- 💬 **自由问答**: 专业的中医知识咨询

## 技术架构

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   Streamlit UI  │────│   ChromaDB       │────│   Ollama LLM    │
│                 │    │  (向量数据库)     │    │  (qwen2.5:1.5b) │
└─────────────────┘    └──────────────────┘    └─────────────────┘
         │                       │                       │
         │              ┌──────────────────┐              
         └──────────────│  SentenceTrans   │              
                        │  (m3e-base嵌入)  │              
                        └──────────────────┘              
                                 │                          
                        ┌──────────────────┐              
                        │   古籍知识库      │              
                        │ (伤寒论、金匮等)  │              
                        └──────────────────┘              
```

## 核心文件说明

### 主要应用文件
- **`app.py`**: Streamlit主界面，包含三大功能模式
- **`build_kb.py`**: 向量数据库构建脚本
- **`config_tcm.json`**: 系统配置文件

### 数据文件
- **`tcm_books_clean/`**: 清洗后的中医古籍文本
- **`tcm_chroma_db/`**: ChromaDB向量数据库
- **`books_config.json`**: 书籍配置信息

### 工具脚本
- **`tcm_cleaner.py`**: 文本清洗工具
- **`tcm_crawler.py`**: 网络爬虫（可能用于获取古籍）
- **`tcm_ragas_eval.py`**: RAG系统评估工具

### 简化版本
- **`简化/`**: 包含简化的实现版本
  - `main_tcm_crawler.py`: 主爬虫脚本
  - `rag_chat.py`: 简化的RAG聊天功能
  - `knowledge_base_tcm.py`: 知识库管理

## 快速启动指南

### 1. 环境准备
```bash
# 安装依赖
pip install streamlit chromadb sentence-transformers requests

# 启动Ollama服务
ollama serve

# 下载模型（如果未安装）
ollama pull qwen2.5:1.5b
```

### 2. 构建知识库
```bash
# 确保古籍文件在 tcm_books_clean/ 目录
# 然后运行构建脚本
python build_kb.py
```

### 3. 启动应用
```bash
streamlit run app.py
```

### 4. 访问系统
- 打开浏览器访问: `http://localhost:8501`
- 选择学习模式开始使用

## 使用指南

### 📖 学习模式
1. 在输入框中输入想学习的中医概念（如"桂枝汤"、"太阳病"）
2. 系统会检索相关古籍原文
3. AI导师基于原文进行详细讲解
4. 可查看检索到的原始典籍内容

### 📝 测验模式  
1. 选择测验主题
2. 系统基于古籍内容生成单选题
3. 选择答案后获得即时批改和解析
4. 可继续出题或更换主题

### 💬 自由问答
1. 在聊天框输入任何中医相关问题
2. 系统结合知识库上下文智能回答
3. 对话历史会被保存
4. 可随时清空对话重新开始

## 数据流程

```
原始古籍 → 文本清洗 → 分块处理 → 向量化 → 存储到ChromaDB
    ↓           ↓           ↓          ↓         ↓
tcm_books_raw → tcm_books_clean → 切分片段 → 嵌入模型 → tcm_chroma_db

用户查询 → 向量化 → 相似度检索 → 上下文获取 → LLM生成回答
    ↓         ↓         ↓          ↓         ↓
   问题    → 嵌入   →  匹配片段   →  组合上下文 →  智能回复
```

## 评估与测试

- **`eval_results/`**: 包含系统评估结果
  - `eval_details_*.xlsx`: 详细评估数据
  - `eval_report_*.json`: 评估报告
  - `ragas_*.csv/json`: RAGAS评估指标

- **`judge/`**: 评估框架
  - `eval_framework.py`: 评估基础框架
  - `judge_client.py`: 评判客户端
  - `run_evaluation.py`: 运行评估脚本

## 扩展开发

### 添加新古籍
1. 将文本文件放入 `tcm_books_raw/`
2. 使用 `tcm_cleaner.py` 清洗文本
3. 重新运行 `build_kb.py` 更新向量库

### 自定义模型
- 修改 `app.py` 中的 `EMBED_MODEL` 和 `LLM_MODEL`
- 支持其他嵌入模型和LLM

### 功能扩展
- 在 `app.py` 中添加新的页面模式
- 扩展 `build_kb.py` 支持其他数据格式
- 修改 `tcm_ragas_eval.py` 添加新的评估指标

## 常见问题

**Q: Ollama连接失败？**
A: 确保已启动 `ollama serve` 且端口11434未被占用

**Q: 知识库未找到？**  
A: 确保已运行 `build_kb.py` 且 `tcm_chroma_db/` 目录存在

**Q: 检索结果不准确？**
A: 尝试调整 `top_k` 参数或优化文本清洗流程

**Q: 如何更新古籍数据？**
A: 替换 `tcm_books_clean/` 中的文件后重新运行构建脚本

## 许可证
本项目仅供学习和研究使用。

## 联系方式
如有问题或建议，请通过相关渠道联系开发团队。
