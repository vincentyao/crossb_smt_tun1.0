import streamlit as st
import os
import time
import uuid
from langchain_core.documents import Document
from vector_store import add_documents_to_kb, reset_knowledge_base
from core.graph import build_graph
from transcribe import Transcriber
from config import Config
from core.task_manager import get_task_manager
from core.history import get_all_sessions, create_new_session, load_session, save_session, delete_session
from core.file_registry import get_file_hash, is_file_processed, register_file, clear_registry

# --- 1. 页面配置 ---
st.set_page_config(page_title="Cross-Border Ad Expert Pro", page_icon="🚀", layout="wide", initial_sidebar_state="expanded")
st.markdown("""<style>.stChatMessage {border-radius: 12px; padding: 12px; border: 1px solid #f0f2f6;} .stButton>button {width: 100%; border-radius: 8px; text-align: left;} .source-box {font-size: 0.85em; color: #666; background: #f9f9f9; padding: 10px; margin-top: 5px;} .stDeployButton {display:none;} #MainMenu {visibility: hidden;}</style>""", unsafe_allow_html=True)

# --- 2. 初始化 ---
INPUT_DIR = "./data/inputs"
os.makedirs(INPUT_DIR, exist_ok=True)
MAX_FILE_SIZE_MB = 200

if "current_session_id" not in st.session_state:
    st.session_state.current_session_id = create_new_session()
    st.session_state.messages = []

if not st.session_state.messages:
    loaded = load_session(st.session_state.current_session_id)
    if loaded: st.session_state.messages = loaded

if "uploader_key" not in st.session_state: st.session_state.uploader_key = str(uuid.uuid4())
if "etl_success" not in st.session_state: st.session_state.etl_success = False

# ================= 后台任务 Worker =================
def etl_worker_logic(progress_callback, file_info_list, has_media):
    progress_callback(0.1, "🚀 初始化引擎 (Faster-Whisper)...")
    transcriber = None
    if has_media: transcriber = Transcriber(model_size="base")
    
    docs_batch = []
    processed_hashes = []
    total = len(file_info_list)
    
    for idx, info in enumerate(file_info_list):
        path, name, f_hash = info["path"], info["name"], info["hash"]
        current_prog = 0.2 + (0.6 * (idx / total))
        progress_callback(current_prog, f"正在处理: {name}")
        
        try:
            doc_created = False
            ext = os.path.splitext(name)[1].lower()
            
            if ext in ['.txt', '.md', '.csv']:
                with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                    docs_batch.append(Document(page_content=f.read(), metadata={"source": name, "type": "script"}))
                    doc_created = True
            elif transcriber and ext in ['.mp4', '.mp3', '.wav', '.m4a']:
                progress_callback(current_prog, f"🎙️ 转录中 (CPU加速): {name}...")
                text = transcriber.transcribe(path)
                if text:
                    docs_batch.append(Document(page_content=text, metadata={"source": name, "type": "media"}))
                    doc_created = True
            
            if doc_created: processed_hashes.append((f_hash, name))
        except Exception as e: print(f"Error {name}: {e}")

    if docs_batch:
        progress_callback(0.9, f"📥 存入向量库 ({len(docs_batch)}条)...")
        add_documents_to_kb(docs_batch)
        for h, n in processed_hashes: register_file(h, n)

# ================= 侧边栏 =================
with st.sidebar:
    st.title("🚀 投放控制台 Pro")
    
    # [会话管理]
    with st.expander("💬 会话列表", expanded=True):
        if st.button("➕ 开启新对话", type="primary"):
            st.session_state.current_session_id = create_new_session()
            st.session_state.messages = []
            st.rerun()

        sessions = get_all_sessions()
        curr_id = st.session_state.current_session_id
        if not any(s['id'] == curr_id for s in sessions):
            sessions.insert(0, {"id": curr_id, "title": "🆕 新对话 (当前)", "updated_at": time.time()+1000})

        for s in sessions:
            label = f"{'🟢' if s['id']==curr_id else '📄'} {s['title']}"
            c1, c2 = st.columns([0.85, 0.15])
            if c1.button(label, key=f"s_{s['id']}"):
                st.session_state.current_session_id = s["id"]
                st.session_state.messages = []
                st.rerun()
            if c2.button("✕", key=f"d_{s['id']}"):
                delete_session(s['id'])
                if s['id'] == curr_id:
                    st.session_state.current_session_id = create_new_session()
                    st.session_state.messages = []
                st.rerun()

    st.markdown("---")
    
    # [API Key]
    env_key = os.getenv("LLM_API_KEY")
    if env_key and len(env_key) > 5:
        st.success("✅ DeepSeek 服务已连接")
        Config.LLM_API_KEY = env_key
    else:
        user_key = st.text_input("API Key", type="password")
        if user_key: Config.LLM_API_KEY = user_key

    # [任务状态]
    tm = get_task_manager()
    status = tm.get_status()
    state = status["state"]

    if state == "running":
        st.info("⏳ 后台处理中...")
        st.progress(status["progress"])
        st.caption(status["log"])
    elif state == "completed":
        st.success(status["log"])
        if not st.session_state.etl_success:
            st.session_state.etl_success = True
            st.rerun()
        if st.button("🔄 继续上传"):
            tm.reset()
            st.session_state.etl_success = False
            st.rerun()
    elif state == "failed":
        st.error(status["log"])
        if st.button("重试"): tm.reset(); st.rerun()
    elif not st.session_state.etl_success:
        st.subheader("📂 素材入库")
        files = st.file_uploader("支持音视频/文本", type=['mp4','mp3','wav','m4a','txt','md','csv'], accept_multiple_files=True, key=st.session_state.uploader_key)
        if files and st.button("⚡ 开始分析"):
            if not Config.LLM_API_KEY: st.error("缺 API Key")
            else:
                valid_f = [f for f in files if f.size <= MAX_FILE_SIZE_MB*1024*1024]
                to_process = []
                skipped = 0
                has_media = False
                for f in valid_f:
                    bytes_data = f.getvalue()
                    fh = get_file_hash(bytes_data)
                    if is_file_processed(fh): 
                        skipped += 1
                        continue
                    path = os.path.join(INPUT_DIR, f.name)
                    with open(path, "wb") as w: w.write(bytes_data)
                    to_process.append({"path":path, "name":f.name, "hash":fh})
                    if f.name.lower().endswith(('.mp4','.mp3','.wav','.m4a')): has_media = True
                
                if not to_process:
                    if skipped > 0:
                        # [核心修复点] 
                        # 发现重复文件时，使用 warning 提示，但绝对不去修改 etl_success 状态
                        # 这样 rerun 后，上传框依然会显示，用户可以直接传下一个文件
                        st.warning(f"⚠️ 检测到 {skipped} 个重复文件，已自动跳过。")
                        time.sleep(2)
                        st.rerun()
                    else: st.warning("无有效文件")
                else:
                    tm.start_task(etl_worker_logic, file_info_list=to_process, has_media=has_media)
                    st.rerun()

    if st.button("🗑️ 重置系统"):
        if reset_knowledge_base():
            clear_registry()
            tm.reset()
            st.success("已重置")
            time.sleep(1); st.rerun()

# ================= 主界面 =================
st.title("📈 跨境电商广告专家 Agent")

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if "sources" in msg:
            with st.expander("📚 参考来源"):
                for idx, src in enumerate(msg["sources"]):
                    st.markdown(f"**{idx+1}. {src['source']}**")
                    st.caption(src['content'][:200]+"...")

if prompt := st.chat_input("输入问题..."):
    if not Config.LLM_API_KEY: st.error("请配置 API Key"); st.stop()
    
    st.session_state.messages.append({"role": "user", "content": prompt})
    save_session(st.session_state.current_session_id, st.session_state.messages)
    with st.chat_message("user"): st.markdown(prompt)

    with st.chat_message("assistant"):
        placeholder = st.empty()
        status_box = st.status("思考中...", expanded=True)
        full_resp = ""
        used_docs = []
        try:
            app = build_graph()
            inputs = {"question": prompt, "chat_history": st.session_state.messages[:-1]}
            config = {"configurable": {"thread_id": st.session_state.current_session_id}}
            
            for event in app.stream(inputs, config):
                for node, state in event.items():
                    if "steps" in state: 
                        for s in state["steps"]: status_box.write(s)
                    if node == "retrieve" and "documents" in state: used_docs = state["documents"]
                    if "generation" in state: full_resp = state["generation"]
            
            status_box.update(label="完成", state="complete", expanded=False)
            if full_resp:
                placeholder.markdown(full_resp)
                if used_docs:
                    with st.expander("📚 参考来源"):
                        for idx, src in enumerate(used_docs):
                            st.markdown(f"**{idx+1}. {src['source']}**")
                            st.caption(src['content'][:200]+"...")
                st.session_state.messages.append({"role": "assistant", "content": full_resp, "sources": used_docs})
                save_session(st.session_state.current_session_id, st.session_state.messages)
            else: placeholder.error("生成失败")
        except Exception as e:
            status_box.update(label="错误", state="error")
            st.error(f"Error: {e}")

if state == "running":
    time.sleep(1)
    st.rerun()
