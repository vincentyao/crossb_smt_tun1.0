from typing import TypedDict, List, Annotated, Dict, Any
from operator import add

class GraphState(TypedDict):
    question: str
    chat_history: List[Dict[str, str]]
    search_query: str
    
    # [修改] documents 现在存的是 [{"content":..., "source":...}] 字典列表
    documents: List[Dict[str, Any]] 
    
    generation: str
    validity_status: str
    retry_count: int
    steps: Annotated[List[str], add]
