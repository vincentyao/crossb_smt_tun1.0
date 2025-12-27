import threading
import time
import streamlit as st

class TaskManager:
    """
    全局后台任务管理器 (单例模式)
    作用：在后台线程执行耗时任务，使前端刷新页面不丢失进度。
    """
    def __init__(self):
        # 任务状态存储: idle (空闲), running (运行中), completed (完成), failed (失败)
        self.status = {
            "state": "idle", 
            "progress": 0.0, 
            "log": "", 
            "result": None
        }
        self._lock = threading.Lock() # 线程锁，防止读写冲突
    
    def start_task(self, task_func, *args, **kwargs):
        """启动一个后台守护线程来执行任务"""
        with self._lock:
            # 如果已有任务在跑，拒绝新任务
            if self.status["state"] == "running":
                return False 
            
            # 初始化状态
            self.status = {
                "state": "running",
                "progress": 0.0,
                "log": "🚀 任务启动...",
                "result": None
            }
            
            # 启动线程
            thread = threading.Thread(target=self._run_wrapper, args=(task_func,) + args, kwargs=kwargs)
            thread.daemon = True # 设置为守护线程，主程序退出时它也会退出
            thread.start()
            return True

    def _run_wrapper(self, task_func, *args, **kwargs):
        """线程内部的包装器，用于捕获异常和更新最终状态"""
        try:
            # 执行传入的具体函数，并将 update_status 作为回调传进去
            task_func(progress_callback=self.update_status, *args, **kwargs)
            
            with self._lock:
                self.status["state"] = "completed"
                self.status["progress"] = 1.0
                self.status["log"] = "✅ 处理完成"
                
        except Exception as e:
            with self._lock:
                self.status["state"] = "failed"
                self.status["log"] = f"❌ 错误: {str(e)}"

    def update_status(self, progress: float, log_msg: str):
        """供后台任务调用的回调函数，用于实时更新进度"""
        with self._lock:
            self.status["progress"] = progress
            self.status["log"] = log_msg

    def get_status(self):
        """前端轮询获取当前状态"""
        with self._lock:
            return self.status.copy()

    def reset(self):
        """重置管理器状态"""
        with self._lock:
            self.status = {"state": "idle", "progress": 0.0, "log": "", "result": None}

@st.cache_resource
def get_task_manager():
    """获取全局唯一的管理器实例 (单例)"""
    return TaskManager()
