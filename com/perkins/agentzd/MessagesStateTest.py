import os
from typing import Annotated
from typing_extensions import TypedDict
from dotenv import load_dotenv
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.postgres import PostgresSaver

load_dotenv()

class State(TypedDict):
    messages: Annotated[list, add_messages]

llm = ChatOpenAI(
    base_url=os.getenv("base_url", ""),
    api_key=os.getenv("api_key", ""),
    model=os.getenv("model", ""),
)

def chat_node(state: State):
    return {"messages": [llm.invoke(state["messages"])]}

builder = StateGraph(State)
builder.add_node("chat", chat_node)
builder.add_edge(START, "chat")
builder.add_edge("chat", END)

DB_URI = os.getenv("pg_uri", "")
# with PostgresSaver.from_conn_string(DB_URI) as checkpointer:
#     checkpointer.setup()  # 首次建表，幂等，可重复执行；不必每次请求都调
#     graph = builder.compile(checkpointer=checkpointer)
#
#     # thread_id 是“会话”维度，用短业务标识/UUID，不要塞整段对话 JSON
#     config = {"configurable": {"thread_id": "card-demo-001"}}
#
#     r = graph.invoke(
#         {"messages": [("user", "你好，我是业务员，先记住卡号 13800000001")]},
#         config,
#     )
#     print("AI:", r["messages"][-1].content)
#
#     # 查看该线程最新状态（验证检查点可读）
#     snap = graph.get_state(config)
#     print("state keys:", list(snap.values.keys()))

with PostgresSaver.from_conn_string(DB_URI) as checkpointer:
    graph = builder.compile(checkpointer=checkpointer)
    config = {"configurable": {"thread_id": "card-demo-001"}}
    r = graph.invoke(
        {"messages": [("user", "我刚才告诉你的卡号是多少？")]},
        config,
    )
    print("AI:", r["messages"][-1].content)
