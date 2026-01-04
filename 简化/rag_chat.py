import os
from langchain_community.vectorstores import Chroma
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain.chains import RetrievalQA
from langchain.prompts import PromptTemplate

os.environ["OPENAI_API_KEY"] = "sk-xxxxxxxxxxx"
DB_DIR = "./chroma_db"

def chat():
    # 1. 加载向量数据库
    embeddings = OpenAIEmbeddings(model="text-embedding-3-small")
    vector_store = Chroma(persist_directory=DB_DIR, embedding_function=embeddings)
    
    # 2. 定义检索器 (Retriever)
    # search_kwargs={"k": 3} 表示每次只找最相关的3个片段
    retriever = vector_store.as_retriever(search_type="similarity", search_kwargs={"k": 3})

    # 3. 定义大模型
    llm = ChatOpenAI(model_name="gpt-4o-mini", temperature=0)

    # 4. 自定义提示词 (Prompt Template)
    # 告诉模型：你只能基于 Context 回答，不要瞎编
    template = """
    你是一个专业的FastAPI技术助手。请根据下面的【参考信息】回答用户的问题。
    如果参考信息中没有答案，请直接说“知识库中未找到相关信息”，不要编造。

    【参考信息】：
    {context}

    【用户问题】：
    {question}

    【回答】：
    """
    QA_CHAIN_PROMPT = PromptTemplate.from_template(template)

    # 5. 构建检索问答链
    qa_chain = RetrievalQA.from_chain_type(
        llm=llm,
        retriever=retriever,
        return_source_documents=True, # 返回引用的源文档，方便查看
        chain_type_kwargs={"prompt": QA_CHAIN_PROMPT}
    )

    # 6. 交互循环
    print("--- FastAPI 智能助手 (输入 'quit' 退出) ---")
    while True:
        query = input("\n请输入问题: ")
        if query.lower() == 'quit':
            break
        
        # 执行问答
        result = qa_chain.invoke({"query": query})
        
        print(f"\nAI 回答: {result['result']}")
        
        # 打印来源（可选）
        print("\n[参考来源]:")
        for doc in result['source_documents']:
            print(f"- {doc.metadata.get('source', '未知来源')}")

if __name__ == "__main__":
    chat()