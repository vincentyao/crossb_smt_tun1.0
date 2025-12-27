import os
import shutil
import pickle
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from langchain.retrievers import ParentDocumentRetriever
from langchain.storage import LocalFileStore, EncoderBackedStore
from langchain_text_splitters import RecursiveCharacterTextSplitter
from config import Config
from core.logger import get_logger

logger = get_logger("VectorStore")

_cached_embeddings = None
_cached_retriever = None

def get_embeddings():
    global _cached_embeddings
    if _cached_embeddings is None:
        logger.info("初始化 Embedding 模型 (all-MiniLM-L6-v2)...")
        _cached_embeddings = HuggingFaceEmbeddings(
            model_name="sentence-transformers/all-MiniLM-L6-v2",
            model_kwargs={'device': 'cpu'}
        )
    return _cached_embeddings

def get_retriever():
    global _cached_retriever
    if _cached_retriever is not None:
        return _cached_retriever

    embedding_function = get_embeddings()
    
    # 向量库
    vectorstore = Chroma(
        collection_name="ad_expert_kb",
        embedding_function=embedding_function,
        persist_directory=Config.CHROMA_DB_DIR
    )

    # 文档存储 (Fix memoryview error)
    fs = LocalFileStore(Config.DOC_STORE_DIR)
    
    def key_encoder(key: str) -> str: return key
    def value_serializer(value) -> bytes: return pickle.dumps(value)
    def value_deserializer(serialized: bytes): return pickle.loads(serialized)

    store = EncoderBackedStore(
        store=fs,
        key_encoder=key_encoder,
        value_serializer=value_serializer,
        value_deserializer=value_deserializer
    )

    child_splitter = RecursiveCharacterTextSplitter(chunk_size=200, chunk_overlap=20)
    parent_splitter = RecursiveCharacterTextSplitter(chunk_size=2000, chunk_overlap=200)

    _cached_retriever = ParentDocumentRetriever(
        vectorstore=vectorstore,
        docstore=store,
        child_splitter=child_splitter,
        parent_splitter=parent_splitter,
    )
    return _cached_retriever

def add_documents_to_kb(original_docs):
    logger.info(f"开始入库处理: {len(original_docs)} 个文档片段")
    retriever = get_retriever()
    try:
        retriever.add_documents(original_docs)
        logger.info("✅ 素材入库成功")
        return True
    except Exception as e:
        logger.error(f"❌ 入库失败: {str(e)}")
        raise e 

def reset_knowledge_base():
    global _cached_retriever
    _cached_retriever = None
    try:
        if os.path.exists(Config.CHROMA_DB_DIR): shutil.rmtree(Config.CHROMA_DB_DIR)
        if os.path.exists(Config.DOC_STORE_DIR): shutil.rmtree(Config.DOC_STORE_DIR)
        logger.info("🗑️ 知识库已彻底重置")
        Config.validate()
        return True
    except Exception as e:
        logger.error(f"❌ 重置失败: {str(e)}")
        return False
