import json
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_exception_type
from langchain_openai import ChatOpenAI
from core.state import GraphState
from vector_store import get_retriever
from config import Config
from core.logger import get_logger

logger = get_logger("AgentNodes")

llm = ChatOpenAI(
    base_url=Config.LLM_BASE_URL,
    model=Config.LLM_MODEL_NAME,
    api_key=Config.LLM_API_KEY,
    temperature=0.1 
)

# --- 装饰器：API 调用重试机制 (商业化必备) ---
# 如果遇到任何错误，重试 3 次，每次等待 2 秒
@retry(stop=stop_after_attempt(3), wait=wait_fixed(2))
def safe_invoke_llm(prompt):
    return llm.invoke(prompt).content.strip()

def gatekeeper_node(state: GraphState):
    question = state["question"]
    history = state.get("chat_history", [])
    recent_history = history[-4:] if history else []
    history_str = "\n".join([f"{msg['role']}: {msg['content']}" for msg in recent_history])
    
    logger.info(f"Gatekeeper 处理: {question}")
    
    prompt = f"""
    你是一名跨境电商广告专家助手。
    
    【对话历史】
    {history_str}
    
    【当前用户指令】
    "{question}"
    
    【任务】
    1. 指代消解：补全用户问题中的代词。
    2. 关键词提取：提取 3-5 个检索关键词。
    
    【输出格式】
    Strictly Output: YES||补全后的完整问题||关键词1 关键词2
    """
    
    try:
        response = safe_invoke_llm(prompt)
        parts = response.split("||")
        if len(parts) >= 3:
            rewritten_q = parts[1]
            query = parts[2]
            step_log = f"🧠 理解意图: '{rewritten_q}'\n🔍 生成检索词: {query}"
        else:
            query = question
            step_log = f"🔍 检索词: {query}"
    except Exception as e:
        logger.error(f"Gatekeeper 失败: {e}")
        query = question
        step_log = f"⚠️ 意图识别超时，直接搜索: {query}"
    
    return {
        "search_query": query, 
        "retry_count": 0,
        "steps": [step_log]
    }

def retrieve_node(state: GraphState):
    query = state["search_query"]
    logger.info(f"执行检索: {query}")
    
    retriever = get_retriever()
    retrieved_docs = []
    
    try:
        # 获取完整的 Document 对象，包含 metadata
        docs = retriever.invoke(query)
        # 将 Document 对象序列化为字典，方便后续处理和前端展示
        retrieved_docs = [
            {"content": d.page_content, "source": d.metadata.get("source", "未知来源")} 
            for d in docs
        ]
    except Exception as e:
        logger.error(f"检索异常: {e}")
        
    step_msg = f"📚 命中 {len(retrieved_docs)} 条素材"
    # 注意：这里我们把完整的 doc 结构存入 state，而不仅仅是 content string
    return {"documents": retrieved_docs, "steps": [step_msg]}

def generate_node(state: GraphState):
    question = state["question"]
    # 这里的 docs 是字典列表
    docs = state["documents"]
    
    if not docs:
        return {
            "validity_status": "invalid", 
            "generation": "抱歉，知识库中未找到相关内容。建议您上传更多相关素材。",
            "steps": ["⚠️ 知识库未命中，结束生成"]
        }

    # 将素材格式化为 LLM 可读的字符串
    context_str = json.dumps(docs, ensure_ascii=False)

    prompt = f"""
    你是一名资深跨境电商广告投放专家。
    
    【参考素材】: 
    {context_str}

    【用户问题】: {question}
    
    【任务】
    基于素材回答问题。
    
    【商业化规则】
    1. **数据严谨**：严格区分用户提供的“0.3%”和素材中的“3%”。如果数据极差，直接建议关停/止损。
    2. **拒绝闲聊**：如果素材是报销单等无关内容，直接标记 invalid。
    3. **引用来源**：在回答的关键结论后，可以提及是基于哪个素材（如“根据录音xxx”）。

    【输出格式 (JSON)】:
    {{
        "validity_status": "valid" 或 "invalid",
        "answer": "你的专业回答..."
    }}
    """
    
    try:
        response = safe_invoke_llm(prompt)
        clean_json = response.replace("```json", "").replace("```", "").strip()
        data = json.loads(clean_json)
        status = data.get("validity_status", "invalid")
        answer = data.get("answer", "分析生成失败")
    except Exception as e:
        logger.error(f"Generate 失败: {e}")
        status = "invalid"
        answer = "系统繁忙，请稍后再试。"
        
    return {
        "generation": answer,
        "validity_status": status,
        "steps": [f"🤖 专家分析完成 (状态: {status})"]
    }

def query_expansion_node(state: GraphState):
    original_query = state["search_query"]
    prompt = f"将搜索词 '{original_query}' 转换为跨境电商广告行业术语（黑话）。只输出新词。"
    try:
        new_query = safe_invoke_llm(prompt)
    except:
        new_query = original_query
    
    return {
        "search_query": new_query,
        "retry_count": state["retry_count"] + 1,
        "steps": [f"🔄 策略调整: 尝试行业术语 '{new_query}'"]
    }
