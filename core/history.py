import os
import json
import time
import uuid
from glob import glob
from config import Config

# 确保存储目录存在
SESSIONS_DIR = os.path.join(Config.DOC_STORE_DIR, "sessions")
os.makedirs(SESSIONS_DIR, exist_ok=True)

def get_all_sessions():
    """
    获取所有会话列表，按时间倒序排列
    返回: [{"id": "xxx", "title": "xxx", "updated_at": 123}, ...]
    """
    sessions = []
    files = glob(os.path.join(SESSIONS_DIR, "*.json"))
    
    for f in files:
        try:
            with open(f, 'r', encoding='utf-8') as file:
                data = json.load(file)
                # 兼容旧版本或空文件
                session_id = os.path.splitext(os.path.basename(f))[0]
                title = data.get("title", "未命名对话")
                updated_at = data.get("updated_at", os.path.getmtime(f))
                
                sessions.append({
                    "id": session_id,
                    "title": title,
                    "updated_at": updated_at
                })
        except Exception:
            continue
    
    # 按时间倒序 (最新的在上面)
    return sorted(sessions, key=lambda x: x["updated_at"], reverse=True)

def create_new_session():
    """创建一个新的空白会话 ID"""
    return str(uuid.uuid4())

def load_session(session_id):
    """加载指定 ID 的会话内容"""
    file_path = os.path.join(SESSIONS_DIR, f"{session_id}.json")
    if os.path.exists(file_path):
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data.get("messages", [])
        except Exception as e:
            print(f"⚠️ 加载会话 {session_id} 失败: {e}")
            return []
    return []

def save_session(session_id, messages):
    """保存会话内容，并自动生成标题"""
    if not messages:
        return

    file_path = os.path.join(SESSIONS_DIR, f"{session_id}.json")
    
    # 自动生成标题：取用户第一句话的前20个字
    title = "新对话"
    for msg in messages:
        if msg["role"] == "user":
            content = msg["content"]
            title = content[:15] + "..." if len(content) > 15 else content
            break
    
    data = {
        "id": session_id,
        "title": title,
        "updated_at": time.time(),
        "messages": messages
    }
    
    try:
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"❌ 保存会话失败: {e}")

def delete_session(session_id):
    """删除指定会话"""
    file_path = os.path.join(SESSIONS_DIR, f"{session_id}.json")
    if os.path.exists(file_path):
        os.remove(file_path)
