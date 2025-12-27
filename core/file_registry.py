import os
import json
import hashlib
from config import Config
from core.logger import get_logger

logger = get_logger("FileRegistry")
REGISTRY_FILE = os.path.join(Config.DOC_STORE_DIR, "processed_registry.json")

def get_file_hash(file_bytes):
    md5_hash = hashlib.md5()
    md5_hash.update(file_bytes)
    return md5_hash.hexdigest()

def load_registry():
    if os.path.exists(REGISTRY_FILE):
        try:
            with open(REGISTRY_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"加载注册表失败: {e}")
            return {}
    return {}

def save_registry(registry):
    try:
        with open(REGISTRY_FILE, 'w', encoding='utf-8') as f:
            json.dump(registry, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"保存注册表失败: {e}")

def is_file_processed(file_hash):
    registry = load_registry()
    return file_hash in registry

def register_file(file_hash, filename):
    registry = load_registry()
    registry[file_hash] = {
        "filename": filename,
        "processed_at": os.path.getmtime(REGISTRY_FILE) if os.path.exists(REGISTRY_FILE) else 0
    }
    save_registry(registry)
    logger.info(f"文件已注册: {filename} (Hash: {file_hash[:8]}...)")

def clear_registry():
    if os.path.exists(REGISTRY_FILE):
        os.remove(REGISTRY_FILE)
        logger.info("注册表已清空")
