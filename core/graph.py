import sqlite3
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.sqlite import SqliteSaver
from core.state import GraphState
from core.nodes import gatekeeper_node, retrieve_node, generate_node, query_expansion_node
from config import Config

def correction_logic(state: GraphState):
    status = state.get("validity_status", "invalid")
    retry = state.get("retry_count", 0)
    
    if status == "invalid" and retry < 2:
        return "expand_query"
    return "end"

def build_graph():
    workflow = StateGraph(GraphState)

    workflow.add_node("gatekeeper", gatekeeper_node)
    workflow.add_node("retrieve", retrieve_node)
    workflow.add_node("generate", generate_node)
    workflow.add_node("expand_query", query_expansion_node)

    workflow.set_entry_point("gatekeeper")
    workflow.add_edge("gatekeeper", "retrieve")
    workflow.add_edge("retrieve", "generate")
    
    workflow.add_conditional_edges(
        "generate", 
        correction_logic, 
        {
            "expand_query": "expand_query", 
            "end": END
        }
    )
    workflow.add_edge("expand_query", "retrieve")

    conn = sqlite3.connect(Config.CHECKPOINT_DB_PATH, check_same_thread=False)
    memory = SqliteSaver(conn)
    
    return workflow.compile(checkpointer=memory)
