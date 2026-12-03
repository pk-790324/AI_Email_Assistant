
import operator

from typing import TypedDict, Annotated

from langgraph.graph import StateGraph, START, END

from app.services.ai_email_service import generate_email


class EmailState(TypedDict):
    instruction: str
    conversation_history: Annotated[list[str], operator.add]
    generated_email: dict
    missing_information: list[str]
    status: str


def generate_email_node(state: EmailState):

    conversation = "\n".join(state["conversation_history"])

    result = generate_email(conversation)

    return {
        "generated_email": result
    }


def validate_email_node(state: EmailState):

    email = state["generated_email"]

    missing = list(email.get("missing_information") or [])

    if not email.get("recipient"):
        missing.append("Recipient email address")

    if not email.get("subject"):
        missing.append("Email subject")

    if not email.get("body"):
        missing.append("Email content")

    missing = list(dict.fromkeys(missing))

    return {
        "missing_information": missing
    }


def route_email(state: EmailState):

    if state["missing_information"]:
        return "clarification"

    return "ready"


def clarification_node(state: EmailState):

    return {"status": "needs_clarification"}


def ready_node(state: EmailState):

    return {"status": "draft_ready"}


def build_email_graph(checkpointer=None):

    workflow = StateGraph(EmailState)

    workflow.add_node("generate", generate_email_node)
    workflow.add_node("validate", validate_email_node)
    workflow.add_node("clarification", clarification_node)
    workflow.add_node("ready", ready_node)

    workflow.add_edge(START, "generate")
    workflow.add_edge("generate", "validate")

    workflow.add_conditional_edges(
        "validate",
        route_email,
        {
            "clarification": "clarification",
            "ready": "ready"
        }
    )

    workflow.add_edge("clarification", END)
    workflow.add_edge("ready", END)

    return workflow.compile(checkpointer=checkpointer)
