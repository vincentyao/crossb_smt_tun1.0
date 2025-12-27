import os
import sys

class Config:
    """
    集中配置管理
    """
    # LLM 配置
    LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.deepseek.com")
    LLM_MODEL_NAME = os.getenv("LLM_MODEL_NAME", "deepseek-chat")
    LLM_API_KEY = os.getenv("LLM_API_KEY")

    # 存储路径
    CHROMA_DB_DIR = os.getenv("CHROMA_DB_DIR", "./data/chroma_db")
    DOC_STORE_DIR = os.getenv("DOC_STORE_DIR", "./data/doc_store")
    CHECKPOINT_DB_PATH = os.path.join(os.getenv("DOC_STORE_DIR", "./data"), "checkpoints.sqlite")

    @classmethod
    def validate(cls):
        """简单的启动检查"""
        os.makedirs(cls.CHROMA_DB_DIR, exist_ok=True)
        os.makedirs(cls.DOC_STORE_DIR, exist_ok=True)
        os.makedirs(os.path.dirname(cls.CHECKPOINT_DB_PATH), exist_ok=True)

Config.validate()
