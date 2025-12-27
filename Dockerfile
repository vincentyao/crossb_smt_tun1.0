FROM python:3.11-slim

WORKDIR /app

# 安装系统级依赖 (ffmpeg 用于 Whisper, sqlite3 用于 Checkpoint)
RUN apt-get update && \
    apt-get install -y ffmpeg sqlite3 && \
    rm -rf /var/lib/apt/lists/*

# 复制依赖并安装
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制所有代码
COPY . .

# 创建数据目录
RUN mkdir -p /app/data/chroma_db /app/data/doc_store /app/data/inputs

# --- 环境变量配置 ---
# [关键] 禁用 Python 输出缓冲，让日志实时显示在 Docker 终端
ENV PYTHONUNBUFFERED=1
# [关键] 禁用 ChromaDB 遥测
ENV ANONYMIZED_TELEMETRY=False

# 路径配置
ENV CHROMA_DB_DIR=/app/data/chroma_db
ENV DOC_STORE_DIR=/app/data/doc_store

# 暴露端口
EXPOSE 8501

# 启动命令
CMD ["streamlit", "run", "main.py", "--server.address=0.0.0.0"]
