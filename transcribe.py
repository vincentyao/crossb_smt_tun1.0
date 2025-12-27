import os
import whisper
import warnings
import torch

# 忽略 Whisper 的 FP16 警告
warnings.filterwarnings("ignore")

class Transcriber:
    def __init__(self, model_size="base"):
        """
        初始化 Whisper 模型
        """
        device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"🎙️ [System] 正在加载 Whisper 模型 ({model_size})，运行设备: {device} ...")
        self.model = whisper.load_model(model_size, device=device)
    
    def transcribe(self, file_path):
        """
        执行转录，注入跨境电商行业术语上下文
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"文件未找到: {file_path}")
        
        filename = os.path.basename(file_path)
        print(f"⏳ [Whisper] 正在转录文件: {filename} ...")
        
        # [核心优化] 行业术语提示词 (ASR Context)
        ad_tech_prompt = (
            "跨境电商, Facebook广告, TikTok Ads, 广告投放, 跑广告, 跑一跑, "
            "CTR, 点击率, ROAS, 投产比, ATC, 加购, CPM, 千次展示费用, "
            "CPA, 转化成本, 独立站, Shopify, 爆品, 素材脚本, 完播率, "
            "受众, 像素, Pixel, 预算, 扩量, 缩量, 关停."
        )

        try:
            result = self.model.transcribe(
                file_path, 
                initial_prompt=ad_tech_prompt,
                language='zh'
            )
            text = result["text"].strip()
            
            if not text:
                print(f"⚠️ [Whisper] 警告: 文件 {filename} 未识别到语音内容。")
                return ""
                
            print(f"✅ [Whisper] 转录完成，长度: {len(text)} 字符")
            return text
            
        except Exception as e:
            print(f"❌ [Whisper] 转录出错 ({filename}): {str(e)}")
            raise e
