from typing import TypedDict, List, Optional, Annotated
import operator

class AgentState(TypedDict):
    question: str
    sql_result: Optional[str]
    doc_results: Optional[List[str]]
    answer: Optional[str]
    citations: Annotated[List[str], operator.add]
    needs_clarification: bool
    error: Optional[str]