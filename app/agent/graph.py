from langgraph.graph import StateGraph, END
from app.config import Provider
from app.state import AgentState
from app.agent.nodes import route_question, run_sql_node, run_docs_node, generate_answer
from app.providers import create_chat_model


def build_graph(provider: Provider):
    workflow = StateGraph(AgentState)
    llm = create_chat_model(provider)

    def sql_node(state: AgentState):
        return run_sql_node(state, llm)

    def answer_node(state: AgentState):
        return generate_answer(state, llm)

    workflow.add_node("sql", sql_node)
    workflow.add_node("docs", run_docs_node)
    workflow.add_node("answer", answer_node)

    workflow.set_conditional_entry_point(
        route_question,
        {
            "sql": "sql",
            "docs": "docs",
        }
    )

    workflow.add_edge("sql", "answer")
    workflow.add_edge("docs", "answer")
    workflow.add_edge("answer", END)

    return workflow.compile()