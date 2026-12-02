import streamlit as st
from app.config import Provider, get_chat_provider
from app.agent.graph import build_graph
from app.tools.doc_tool import init_docs

st.set_page_config(page_title="queryGuard", page_icon="🛡️", layout="centered")

st.title("🛡️ queryGuard")
st.caption("Operational Analyst Agent — SQL + Documents with Guardrails")

try:
    provider = get_chat_provider()
except ValueError as error:
    st.error(str(error))
    st.stop()

st.sidebar.caption(f"Chat provider: {provider}")
st.sidebar.caption("Change LLM_PROVIDER, LLM_MODEL, and LLM_API_KEY in .env.")


@st.cache_resource
def startup(selected_provider: Provider):
    init_docs()
    return build_graph(selected_provider)


try:
    graph = startup(provider)
except ValueError as error:
    st.error(str(error))
    st.stop()
except Exception as error:
    st.error(
        "Couldn't initialize queryGuard. "
        f"Check your provider settings and database/docs configuration ({type(error).__name__})."
    )
    st.stop()

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("Ask an operational question..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Analyzing..."):
            result = {}
            try:
                result = graph.invoke({
                    "question": prompt,
                    "citations": [],
                    "needs_clarification": False
                })
                answer = result.get("answer") or "Something went wrong."
            except Exception as error:
                answer = (
                    "I couldn't complete the request because the agent runtime "
                    f"returned an error ({type(error).__name__})."
                )

            st.markdown(answer)

            citations = result.get("citations") or []
            if citations:
                with st.expander("Sources"):
                    for c in citations:
                        st.write(f"- {c}")

    st.session_state.messages.append({"role": "assistant", "content": answer})