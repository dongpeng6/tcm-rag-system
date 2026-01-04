"""AI 中医导师 - Streamlit 界面"""
import streamlit as st
import requests
import chromadb
from sentence_transformers import SentenceTransformer

# ============ 配置 ============
DB_PATH = "./tcm_chroma_db"
EMBED_MODEL = "moka-ai/m3e-base"
OLLAMA_URL = "http://localhost:11434/api/generate"
# LLM_MODEL = "qwen:1.5b"
LLM_MODEL = "qwen2.5:1.5b"
# ============ 页面配置 ============
st.set_page_config(
    page_title="AI 中医导师",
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


def search_knowledge(query: str, top_k: int = 3) -> tuple[str, list[str]]:
    """检索知识库"""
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
    st.markdown('<p class="main-header">🏥 AI 中医导师</p>', unsafe_allow_html=True)
    st.markdown('<p class="sub-header">基于经典古籍的智能学习系统 | 支持《伤寒论》《金匮要略》《温病条辨》等</p>', unsafe_allow_html=True)
    
    # 侧边栏
    with st.sidebar:
        st.header("⚙️ 设置")
        
        mode = st.radio(
            "选择模式",
            ["📖 学习模式", "📝 测验模式", "💬 自由问答"],
            index=0
        )
        
        st.divider()
        
        top_k = st.slider("检索条数", 1, 5, 3)
        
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
        try:
            resp = requests.get("http://localhost:11434/api/tags", timeout=2)
            st.success("✅ Ollama 已连接")
        except:
            st.error("❌ Ollama 未启动")
        
        try:
            load_vectordb()
            st.success("✅ 知识库已加载")
        except:
            st.error("❌ 知识库未找到，请先运行 build_kb.py")
    
    # 主内容区
    if mode == "📖 学习模式":
        render_learn_mode(top_k)
    elif mode == "📝 测验模式":
        render_quiz_mode(top_k)
    else:
        render_chat_mode(top_k)


def render_learn_mode(top_k: int):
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
        with st.spinner("📚 正在检索典籍..."):
            context, sources = search_knowledge(topic, top_k)
        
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


def render_quiz_mode(top_k: int):
    """测验模式"""
    st.header("📝 测验模式")
    st.markdown("选择一个主题，AI会出题考核你对知识的掌握程度。")
    
    # 初始化 session state
    if "quiz_state" not in st.session_state:
        st.session_state.quiz_state = "input"  # input, answering, result
    if "quiz_question" not in st.session_state:
        st.session_state.quiz_question = ""
    if "quiz_context" not in st.session_state:
        st.session_state.quiz_context = ""
    if "quiz_topic" not in st.session_state:
        st.session_state.quiz_topic = ""
    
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
                        context, sources = search_knowledge(topic, top_k)
                        
                        if not context:
                            st.warning("未找到相关内容")
                        else:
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
                            
                            question = call_ollama(prompt)
                            
                            st.session_state.quiz_question = question
                            st.session_state.quiz_context = context
                            st.session_state.quiz_topic = topic
                            st.session_state.quiz_state = "answering"
                            st.rerun()
    
    # 答题阶段
    elif st.session_state.quiz_state == "answering":
        st.markdown(f'<div class="quiz-box">{st.session_state.quiz_question}</div>', unsafe_allow_html=True)
        
        col1, col2, col3, col4, col5 = st.columns([1, 1, 1, 1, 2])
        
        answer = None
        if col1.button("A", use_container_width=True):
            answer = "A"
        if col2.button("B", use_container_width=True):
            answer = "B"
        if col3.button("C", use_container_width=True):
            answer = "C"
        if col4.button("D", use_container_width=True):
            answer = "D"
        if col5.button("🔄 换一题", use_container_width=True):
            st.session_state.quiz_state = "input"
            st.rerun()
        
        if answer:
            with st.spinner("正在批改..."):
                prompt = f"""你是中医老师，刚才针对「{st.session_state.quiz_topic}」出了一道题。

【参考原文】
{st.session_state.quiz_context}

【出的题目】
{st.session_state.quiz_question}

【学生答案】
{answer}

请判断对错，给出正确答案，并引用原文解释原因。格式如下：
判定：✅正确 / ❌错误
正确答案：X
解析：..."""
                
                result = call_ollama(prompt)
            
            st.markdown("### 📊 批改结果")
            st.markdown(f'<div class="answer-box">{result}</div>', unsafe_allow_html=True)
            
            if st.button("📝 继续测验"):
                st.session_state.quiz_state = "input"
                st.rerun()


def render_chat_mode(top_k: int):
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
        context, sources = search_knowledge(prompt, top_k)
        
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
                    unique_sources = list(set(sources))
                    st.caption(f"📚 参考：{', '.join(unique_sources)}")
        
        st.session_state.messages.append({"role": "assistant", "content": response})
    
    # 清空按钮
    if st.button("🗑️ 清空对话"):
        st.session_state.messages = []
        st.rerun()


if __name__ == "__main__":
    main()