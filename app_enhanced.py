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
# LLM_MODEL = "qwen:1.5b"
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
    .sub-header {
        font-size: 1rem;
        color: #666;
        text-align: center;
        margin-bottom: 2rem;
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
    .performance-box {
        background: #f8f9fa;
        border: 1px solid #dee2e6;
        padding: 1rem;
        border-radius: 8px;
        margin: 0.5rem 0;
    }
    .quiz-box {
        background: #fff8e6;
        border: 1px solid #FFA500;
        padding: 1.5rem;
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
    """加载嵌入模型（缓存）"""
    return SentenceTransformer(EMBED_MODEL)

@st.cache_resource
def load_vectordb():
    """加载向量数据库（缓存）"""
    client = chromadb.PersistentClient(path=DB_PATH)
    return client.get_collection("tcm_knowledge")

@st.cache_resource
def load_enhanced_manager():
    """加载增强检索管理器（缓存）"""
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


# ============ 页面内容 ============
def main():
    # 标题
    st.markdown(
        '<p class="main-header">🏥 AI 中医导师'
        '<span class="enhanced-badge">增强版</span>'
        '</p>', 
        unsafe_allow_html=True
    )
    st.markdown(
        '<p class="sub-header">基于混合检索与重排序的智能学习系统 | 支持《伤寒论》《金匮要略》《温病条辨》等</p>',
        unsafe_allow_html=True
    )
    
    # 侧边栏
    with st.sidebar:
        st.header("⚙️ 设置")
        
        # 检索模式选择
        retrieval_mode = st.radio(
            "检索模式",
            ["🚀 增强检索", "🔄 传统检索"],
            index=0,
            help="增强检索：混合检索+重排序+查询扩展；传统检索：仅向量检索"
        )
        
        st.divider()
        
        # 检索参数
        top_k = st.slider("检索条数", 1, 10, 5, help="返回的文档数量")
        
        if retrieval_mode == "🚀 增强检索":
            # 增强检索的额外参数
            use_cache = st.checkbox("启用缓存", value=True, help="提高重复查询速度")
            show_performance = st.checkbox("显示性能统计", value=True, help="显示检索各阶段耗时")
        
        st.divider()
        
        st.markdown("### 📚 学习建议")
        st.markdown("""
        - **入门**：太阳病、桂枝汤、麻黄汤
        - **进阶**：六经辨证、方证对应
        - **专题**：温病、伤寒、杂病
        """)
        
        st.divider()
        
        # 状态检测
        st.markdown("### 🔧 系统状态")
        
        # Ollama状态
        try:
            resp = requests.get("http://localhost:11434/api/tags", timeout=2)
            st.success("✅ Ollama 已连接")
        except:
            st.error("❌ Ollama 未启动")
        
        # 知识库状态
        try:
            load_vectordb()
            st.success("✅ 知识库已加载")
        except:
            st.error("❌ 知识库未找到，请先运行 build_enhanced_kb.py")
        
        # 增强检索状态
        if retrieval_mode == "🚀 增强检索":
            try:
                manager = load_enhanced_manager()
                if manager:
                    st.success("✅ 增强检索已就绪")
                else:
                    st.error("❌ 增强检索初始化失败")
            except Exception as e:
                st.error(f"❌ 增强检索错误: {e}")
    
    # 主内容区
    mode = st.radio(
        "选择功能模式",
        ["📖 学习模式", "📝 测验模式", "💬 自由问答", "📊 性能监控"],
        index=0,
        horizontal=True
    )
    
    if mode == "📖 学习模式":
        render_learn_mode(retrieval_mode, top_k, use_cache if retrieval_mode == "🚀 增强检索" else False, 
                         show_performance if retrieval_mode == "🚀 增强检索" else False)
    elif mode == "📝 测验模式":
        render_quiz_mode(retrieval_mode, top_k)
    elif mode == "💬 自由问答":
        render_chat_mode(retrieval_mode, top_k)
    else:
        render_performance_mode()


def render_learn_mode(retrieval_mode: str, top_k: int, use_cache: bool, show_performance: bool):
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
                
                st.markdown(f"**查询类型:** {perf_data.get('query_type', 'N/A')} | **复杂度:** {perf_data.get('query_complexity', 'N/A')}")
            
            # 显示重写查询
            if "rewritten_queries" in result and len(result["rewritten_queries"]) > 1:
                st.markdown("### 🔄 查询扩展")
                st.write("原始查询被扩展为:")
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


def render_quiz_mode(retrieval_mode: str, top_k: int):
    """测验模式"""
    st.header("📝 测验模式")
    st.markdown("选择一个主题，AI会出题考核你对知识的掌握程度。")
    
    # 初始化 session state
    if "quiz_state" not in st.session_state:
        st.session_state.quiz_state = "input"
    if "quiz_question" not in st.session_state:
        st.session_state.quiz_question = ""
    if "quiz_context" not in st.session_state:
        st.session_state.quiz_context = ""
    if "quiz_topic" not in st.session_state:
        st.session_state.quiz_topic = ""
    if "quiz_retrieval_result" not in st.session_state:
        st.session_state.quiz_retrieval_result = {}
    
    # 出题阶段
    if st.session_state.quiz_state == "input":
        col1, col2 = st.columns([4, 1])
        with col1:
            topic = st.text_input(
                "测验主题",
                placeholder="例如：太阳病、六经辨证",
                label_visibility="collapsed"
            )
        with col2:
            if st.button("📝 出题", type="primary", use_container_width=True):
                if topic:
                    with st.spinner("正在出题..."):
                        if retrieval_mode == "🚀 增强检索":
                            # 使用增强检索
                            result = search_knowledge_enhanced(topic, top_k * 2)
                            if "error" not in result and result["results"]:
                                context = "\n---\n".join([r["document"] for r in result["results"]])
                                st.session_state.quiz_retrieval_result = result
                            else:
                                st.error("检索失败，请尝试其他主题")
                                return
                        else:
                            # 使用传统检索
                            context, sources = search_knowledge_legacy(topic, top_k * 2)
                            st.session_state.quiz_retrieval_result = {}
                        
                        if not context:
                            st.warning("未找到相关内容")
                        else:
                            prompt = f"""你是中医考官，根据以下原文出一道单选题。

【典籍原文】
{context}

【要求】
1. 题目必须基于原文
2. 提供 A/B/C/D 四个选项
3
