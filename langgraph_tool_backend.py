import os
import sqlite3
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from typing import TypedDict, Annotated
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.prebuilt import ToolNode, tools_condition

from utils.logging_config import get_logger
from src.langchain_tools import search_tool, calculator, get_stock_price

load_dotenv()
logger = get_logger(__name__)


# ------------------- 1. Checkpoint ------------------- #
conn = sqlite3.connect(database='chatbot.db', check_same_thread=False)

# Checkpointer
checkpointer = SqliteSaver(conn=conn)

# -------------------------------------- 2. LLM -------------------------------------- #
llm = ChatOpenAI(model="gpt-4o")


# -------------------------------------- 3. Tools -------------------------------------- #
tools = [search_tool, calculator, get_stock_price]

llm_with_tools = llm.bind_tools(tools)


# -------------------------------------- 4. State -------------------------------------- #
class ChatState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]


# -------------------------------------- 5. Nodes -------------------------------------- #
def tool_calling_llm(state: ChatState):
    """LLM node that may answer or request a tool call."""
    messages = state["messages"]
    response = llm_with_tools.invoke(messages)
    return {"messages": [response]}


# -------------------------------------- 6. Graph -------------------------------------- #
graph = StateGraph(ChatState)
graph.add_node("tool_calling_llm", tool_calling_llm)
graph.add_node("tools", ToolNode(tools))


graph.add_edge(START, "tool_calling_llm")
graph.add_conditional_edges("tool_calling_llm", tools_condition)
graph.add_edge("tools", "tool_calling_llm")

chatbot = graph.compile(checkpointer=checkpointer)


# -------------------------------------- 7. Database Functions -------------------------------------- #

def retrieve_all_threads():
    """Retrieve all threads from the database, sorted by most recent first"""
    thread_timestamps = {}
    
    for checkpoint in checkpointer.list(None):
        if checkpoint.config and 'configurable' in checkpoint.config:
            if 'thread_id' in checkpoint.config['configurable']:
                thread_id = checkpoint.config['configurable']['thread_id']
                # Get the timestamp from checkpoint metadata
                timestamp = getattr(checkpoint.metadata, 'created_at', None)
                if timestamp:
                    # Store the most recent timestamp for each thread
                    if thread_id not in thread_timestamps or timestamp > thread_timestamps[thread_id]:
                        thread_timestamps[thread_id] = timestamp
                else:
                    # If no timestamp, add with a default old timestamp
                    if thread_id not in thread_timestamps:
                        thread_timestamps[thread_id] = 0

    # Sort threads by timestamp (most recent first)
    sorted_threads = sorted(thread_timestamps.items(), key=lambda x: x[1], reverse=True)
    return [thread_id for thread_id, _ in sorted_threads]


def delete_thread_from_db(thread_id: str):
    """Delete all checkpoints for a specific thread from the database"""
    try:
        cursor = conn.cursor()
        # Delete from checkpoints table
        cursor.execute("""
            DELETE FROM checkpoints 
            WHERE thread_id = ?
        """, (thread_id,))
        
        # Delete from writes table
        cursor.execute("""
            DELETE FROM writes
            WHERE thread_id = ?
        """, (thread_id,))
        
        conn.commit()
        return True
    except Exception as e:
        conn.rollback()
        print(f"Error deleting thread {thread_id}: {e}")
        return False






