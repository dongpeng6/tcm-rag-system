"""AI 中医导师 - 增强版 Streamlit 界面"""
import streamlit as st
import requests
import chromadb
import json
import time
from sentence_transformers import SentenceTransformer

# 导入增强检索模块
from enhanced_retrieval_manager import EnhancedRetrievalManager

# ============ 配置 ============
DB_PATH = "./tcm_chroma_db"
EMBED_MODEL = "moka-ai/m3e-base"
OLLAMA_URL = "http://localhost:11434/api/generate"
LLM_MODEL = "qwen2.5:1.5b"

# ============ 页面配置 ============
st.set_page_config(
    page_title="AI 中医导师 - 增强版",
    page_icon="🏥",
    layout="wide"
)

# ============ 自定义样式 ============
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        color: #8B4513;
        text-align: center;
        margin-bottom: 1rem;
    }
    .enhanced-badge {
        background: linear-gradient(45deg, #FF6B6B, #4ECDC4);
        color: white;
        padding: 0.2rem 0.8rem;
        border-radius: 20px;
        font-size: 0.8rem;
        font-weight: bold;
        margin-left: 0.5rem;
    }
    .quote-box {
        background: linear-gradient(135deg, #f5f0e6 0%, #e8dcc8 100%);
        border-left: 4px solid #8B4513;
        padding: 1rem;
        margin: 1rem 0;
        border-radius: 0 8px 8px 0;
        font-style: italic;
    }
    .answer-box {
        background: #f0f8f0;
        border: 1px solid #4CAF50;
        padding: 1rem;
        border-radius: 8px;
        margin: 1rem 0;
    }
    .enhanced-box {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 1rem;
        border-radius: 8px;
        margin: 1rem 0;
    }
    .source-tag {
        background: #e0e0e0;
        padding: 0.2rem 0.5rem;
        border-radius: 4px;
        font-size: 0.8rem;
        margin: 0.2rem;
        display: inline-block;
    }
    .method-tag {
        background: #007bff;
        color: white;
        padding: 0.2rem 0.5rem;
        border-radius: 4px;
        font-size: 0.7rem;
        margin: 0.1rem;
        display: inline-block;
    }
</style>
""", unsafe_allow_html=True)

# ============ 初始化函数 ============
@st.cache_resource
def load_embedder():
    return SentenceTransformer(EMBED_MODEL)

@st.cache_resource
def load_vectordb():
    client = chromadb.PersistentClient(path=DB_PATH)
    return client.get_collection("tcm_knowledge")

@st.cache_resource
def load_enhanced_manager():
    try:
        return EnhancedRetrievalManager()
    except Exception as e:
        st.error(f"增强检索管理器加载失败: {e}")
        return None

def search_knowledge_enhanced(query: str, top_k: int = 3) -> dict:
    """使用增强检索系统搜索知识库"""
    try:
        manager = load_enhanced_manager()
        if manager is None:
            return {"error": "增强检索管理器未加载"}
        
        result = manager.search(query, top_k=top_k)
        return result
        
    except Exception as e:
        st.error(f"增强检索失败: {e}")
        return {"error": str(e)}

def search_knowledge_legacy(query: str, top_k: int = 3) -> tuple[str, list[str]]:
    """传统检索方法（备用）"""
    embedder = load_embedder()
    collection = load_vectordb()
    
    query_vec = embedder.encode([query])[0].tolist()
    results = collection.query(
        query_embeddings=[query_vec],
        n_results=top_k
    )
    
    if not results["documents"][0]:
        return "", []
    
    context = "\n---\n".join(results["documents"][0])
    sources = [m["source"] for m in results["metadatas"][0]]
    return context, sources

def call_ollama(prompt: str) -> str:
    """调用 Ollama API"""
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
    except requests.exceptions.ConnectionError:
        return "❌ 无法连接 Ollama，请确保已启动 `ollama serve`"
    except requests.exceptions.Timeout:
        return "❌ 请求超时，请稍后重试"
    except Exception as e:
        return f"❌ 发生错误: {str(e)}"

# ============ 主界面 ============
def main():
    # 标题
    st.markdown(
        '<p class="main-header">🏥 AI 中医导师'
        '<span class="enhanced-badge">增强版</span>'
        '</p>', 
        unsafe_allow_html=True
    )
    
    # 侧边栏设置
    with st.sidebar:
        st.header("⚙️ 设置")
        
        # 检索模式选择
        retrieval_mode = st.radio(
            "检索模式",
            ["🚀 增强检索", "🔄 传统检索"],
            index=0,
            help="增强检索：混合检索+重排序+查询扩展"
        )
        
        st.divider()
        top_k = st.slider("检索条数", 1, 10, 5)
        
        if retrieval_mode == "🚀 增强检索":
            show_performance = st.checkbox("显示性能统计", value=True)
        
        st.divider()
        
        # 状态检测
        st.markdown("### 🔧 系统状态")
        
        try:
            resp = requests.get("http://localhost:11434/api/tags", timeout=2)
            st.success("✅ Ollama 已连接")
        except:
            st.error("❌ Ollama 未启动")
        
        try:
            load_vectordb()
            st.success("✅ 知识库已加载")
        except:
            st.error("❌ 知识库未找到，请先运行 build_enhanced_kb.py")
    
    # 主内容区
    mode = st.radio(
        "选择功能模式",
        ["📖 学习模式", "💬 自由问答", "📊 性能监控"],
        index=0,
        horizontal=True
    )
    
    if mode == "📖 学习模式":
        render_learn_mode(retrieval_mode, top_k, show_performance if retrieval_mode == "🚀 增强检索" else False)
    elif mode == "💬 自由问答":
        render_chat_mode(retrieval_mode, top_k)
    else:
        render_performance_mode()

def render_learn_mode(retrieval_mode: str, top_k: int, show_performance: bool):
    """学习模式"""
    st.header("📖 学习模式")
    st.markdown("输入你想学习的中医知识点，AI导师会为你详细讲解。")
    
    col1, col2 = st.columns([4, 1])
    with col1:
        topic = st.text_input(
            "学习主题",
            placeholder="例如：桂枝汤、太阳病、温病初起",
            label_visibility="collapsed"
        )
    with col2:
        search_btn = st.button("🔍 开始学习", type="primary", use_container_width=True)
    
    # 快捷标签
    st.markdown("**快速选择：**")
    quick_topics = ["太阳病", "桂枝汤", "麻黄汤", "小柴胡汤", "白虎汤", "温病"]
    cols = st.columns(len(quick_topics))
    for i, t in enumerate(quick_topics):
        if cols[i].button(t, key=f"quick_{t}"):
            topic = t
            search_btn = True
    
    if search_btn and topic:
        if retrieval_mode == "🚀 增强检索":
            # 增强检索流程
            with st.spinner("🚀 正在使用增强检索..."):
                result = search_knowledge_enhanced(topic, top_k)
            
            if "error" in result:
                st.error(f"检索失败: {result['error']}")
                return
            
            # 显示性能统计
            if show_performance and "stats" in result:
                st.markdown("### 📊 检索性能")
                perf_data = result["stats"]
                
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("总耗时", f"{perf_data['total_time']:.3f}s")
                with col2:
                    st.metric("查询重写", f"{perf_data['rewrite_time']:.3f}s")
                with col3:
                    st.metric("检索时间", f"{perf_data['retrieval_time']:.3f}s")
                with col4:
                    st.metric("重排序", f"{perf_data['rerank_time']:.3f}s")
            
            # 显示重写查询
            if "rewritten_queries" in result and len(result["rewritten_queries"]) > 1:
                st.markdown("### 🔄 查询扩展")
                for i, q in enumerate(result["rewritten_queries"]):
                    st.write(f"{i+1}. {q}")
            
            # 处理检索结果
            if result["results"]:
                # 显示来源
                st.markdown("**📑 参考典籍：**")
                sources = list(set(r["source"] for r in result["results"]))
                for src in sources:
                    st.markdown(f'<span class="source-tag">{src}</span>', unsafe_allow_html=True)
                
                # 显示检索方法
                if "performance" in result and "retrieval_methods" in result["performance"]:
                    st.markdown("**🔧 使用的检索方法：**")
                    for method in result["performance"]["retrieval_methods"]:
                        st.markdown(f'<span class="method-tag">{method}</span>', unsafe_allow_html=True)
                
                # 显示检索到的原文
                with st.expander("📜 查看检索到的原文", expanded=False):
                    for i, doc in enumerate(result["results"]):
                        st.markdown(f'<div class="quote-box">{doc["document"]}</div>', unsafe_allow_html=True)
                
                # 生成讲解
                with st.spinner("🧠 AI导师正在备课..."):
                    context = "\n---\n".join([r["document"] for r in result["results"]])
                    
                    prompt = f"""你是一位中医老师，根据以下典籍原文，向学生讲解「{topic}」。

【典籍原文】
{context}

【要求】
1. 先引用一两句关键原文
2. 用通俗易懂的语言解释含义
3. 若涉及方剂，说明组成与功效
4. 若涉及病症，说明辨证要点
5. 语气亲切，像师父带徒弟

请讲解："""
                    
                    response = call_ollama(prompt)
                
                st.markdown("### 👨‍🏫 导师讲解")
                st.markdown(f'<div class="answer-box">{response}</div>', unsafe_allow_html=True)
                
                # 显示增强特性
                st.markdown("### ✨ 增强特性")
                st.markdown(
                    '<div class="enhanced-box">'
                    '本回答基于增强检索系统生成，结合了混合检索（BM25+向量）、BGE重排序和查询扩展技术，'
                    '确保为您提供最相关和准确的中医知识。'
                    '</div>',
                    unsafe_allow_html=True
                )
            else:
                st.warning("未找到相关内容，请尝试其他关键词。")
        
        else:
            # 传统检索流程
            with st.spinner("🔄 正在检索典籍..."):
                context, sources = search_knowledge_legacy(topic, top_k)
            
            if not context:
                st.warning("未找到相关内容，请尝试其他关键词。")
                return
            
            # 显示来源
            st.markdown("**📑 参考典籍：**")
            unique_sources = list(set(sources))
            for src in unique_sources:
                st.markdown(f'<span class="source-tag">{src}</span>', unsafe_allow_html=True)
            
            # 显示原文
            with st.expander("📜 查看检索到的原文", expanded=False):
                st.markdown(f'<div class="quote-box">{context}</div>', unsafe_allow_html=True)
            
            # 生成讲解
            with st.spinner("🧠 AI导师正在备课..."):
                prompt = f"""你是一位中医老师，根据以下典籍原文，向学生讲解「{topic}」。

【典籍原文】
{context}

【要求】
1. 先引用一两句关键原文
2. 用通俗易懂的语言解释含义
3. 若涉及方剂，说明组成与功效
4. 若涉及病症，说明辨证要点
5. 语气亲切，像师父带徒弟

请讲解："""
                
                response = call_ollama(prompt)
            
            st.markdown("### 👨‍🏫 导师讲解")
            st.markdown(f'<div class="answer-box">{response}</div>', unsafe_allow_html=True)

def render_chat_mode(retrieval_mode: str, top_k: int):
    """自由问答模式"""
    st.header("💬 自由问答")
    st.markdown("向AI导师提出任何中医相关问题。")
    
    # 初始化聊天历史
    if "messages" not in st.session_state:
        st.session_state.messages = []
    
    # 显示历史消息
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
    
    # 输入框
    if prompt := st.chat_input("请输入你的问题..."):
        # 添加用户消息
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        
        # 检索知识
        if retrieval_mode == "🚀 增强检索":
            result = search_knowledge_enhanced(prompt, top_k)
            if "error" not in result and result["results"]:
                context = "\n---\n".join([r["document"] for r in result["results"]])
                sources = list(set(r["source"] for r in result["results"]))
            else:
                context = ""
                sources = []
        else:
            context, sources = search_knowledge_legacy(prompt, top_k)
        
        # 生成回复
        with st.chat_message("assistant"):
            with st.spinner("思考中..."):
                if context:
                    full_prompt = f"""你是一位中医老师。根据以下典籍原文回答学生问题。

【典籍原文】
{context}

【学生问题】
{prompt}

【要求】
1. 回答要基于原文
2. 如果原文信息不足，如实说明
3. 语气亲切专业

请回答："""
                else:
                    full_prompt = f"""你是一位中医老师。学生问了一个问题，但知识库中没有找到直接相关的内容。

【学生问题】
{prompt}

请尽可能根据中医基础知识回答，如果不确定请如实说明。"""
                
                response = call_ollama(full_prompt)
                st.markdown(response)
                
                if sources:
                    st.caption(f"📚 参考：{', '.join(sources)}")
        
        st.session_state.messages.append({"role": "assistant", "content": response})
    
    # 清空按钮
    if st.button("🗑️ 清空对话"):
        st.session_state.messages = []
        st.rerun()

def render_performance_mode():
    """性能监控模式"""
    st.header("📊 性能监控")
    st.markdown("查看增强检索系统的性能统计信息。")
    
    try:
        manager = load_enhanced_manager()
        if manager:
            stats = manager.get_performance_stats()
            
            # 总体统计
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("总查询数", stats["total_queries"])
            with col2:
                st.metric("成功率", f"{stats['success_rate']:.2%}")
            with col3:
                st.metric("平均查询时间", f"{stats['avg_query_time']:.3f}s")
            with col4:
                st.metric("缓存大小", len(manager.query_cache))
            
            # 各阶段耗时
            st.markdown("### ⏱️ 各阶段平均耗时")
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("查询重写", f"{stats['avg_rewrite_time']:.3f}s")
            with col2:
                st.metric("检索时间", f"{stats['avg_retrieval_time']:.3f}s")
            with col3:
                st.metric("重排序", f"{stats['avg_rerank_time']:.3f}s")
            with col4:
                st.metric("总时间", f"{stats['avg_query_time']:.3f}s")
            
            # 操作按钮
            col1, col2 = st.columns(2)
            with col1:
                if st.button("🔄 重置统计"):
                    manager.reset_stats()
                    st.success("统计已重置")
                    st.rerun()
            
            with col2:
                if st.button("🗑️ 清空缓存"):
                    manager.clear_cache()
                    st.success("缓存已清空")
                    st.rerun()
        else:
            st.error("增强检索管理器未初始化")
            
    except Exception as e:
        st.error(f"性能监控加载失败: {e}")

if __name__ == "__main__":
    main()
