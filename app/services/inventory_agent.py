from __future__ import annotations
import json
from typing import Literal, NotRequired, TypedDict
from langchain_groq import ChatGroq
from langgraph.graph import END, StateGraph

class InventoryState(TypedDict):
    raw_transcript: str
    item: NotRequired[str | None]
    qty: NotRequired[int | None]
    unit: NotRequired[str | None]
    location: NotRequired[str | None]
    status: Literal["COMPLETE", "CLARIFY", "FAILED"]
    clarification_prompt: NotRequired[str | None]

def parsing_node(state: InventoryState) -> InventoryState:
    transcript = (state.get("raw_transcript") or "").strip()
    if not transcript:
        return {
            **state,
            "item": None,
            "qty": None,
            "unit": None,
            "location": None,
            "status": "FAILED",
            "clarification_prompt": "I did not catch anything. Please say the item and quantity.",
        }

    # SENIOR FIX: Swapping the decommissioned model string for the active production model
    llm = ChatGroq(
        model="llama-3.3-70b-versatile", 
        temperature=0,
        model_kwargs={"response_format": {"type": "json_object"}}
    )

    system_prompt = (
        "You are a strict data extraction engine. Analyze the user's transcript "
        "and return a raw JSON object with these EXACT keys: 'item', 'qty', 'unit', 'location'.\n"
        "Rules:\n"
        "- 'item': string or null\n"
        "- 'qty': integer or null\n"
        "- 'unit': string or null\n"
        "- 'location': string or null\n\n"
        "Example output: {\"item\": \"tomatoes\", \"qty\": 12, \"unit\": \"units\", \"location\": \"rack 4\"}"
    )

    response = llm.invoke([
        ("system", system_prompt),
        ("human", transcript)
    ])

    data = json.loads(response.content)

    return {
        **state,
        "item": data.get("item"),
        "qty": data.get("qty"),
        "unit": data.get("unit"),
        "location": data.get("location"),
    }

def validation_node(state: InventoryState) -> InventoryState:
    item = state.get("item")
    qty = state.get("qty")

    missing: list[str] = []
    if not item or not str(item).strip():
        missing.append("item")
    if qty is None or not isinstance(qty, int) or qty <= 0:
        missing.append("quantity")

    if not missing:
        return {
            **state,
            "status": "COMPLETE",
            "clarification_prompt": None,
        }

    if len(missing) == 2:
        prompt = "Please tell me the item name and quantity."
    elif missing[0] == "item":
        prompt = "Please tell me which item this is for."
    else:
        prompt = "Please tell me the quantity for this item."

    return {
        **state,
        "status": "CLARIFY",
        "clarification_prompt": prompt,
    }

def route_post_validation(state: InventoryState) -> str:
    status = state.get("status")
    if status == "COMPLETE":
        return "COMPLETE"
    if status == "CLARIFY":
        return "CLARIFY"
    return "FAILED"

_inventory_builder = StateGraph(InventoryState)
_inventory_builder.add_node("parsing_node", parsing_node)
_inventory_builder.add_node("validation_node", validation_node)
_inventory_builder.set_entry_point("parsing_node")
_inventory_builder.add_edge("parsing_node", "validation_node")
_inventory_builder.add_conditional_edges(
    "validation_node",
    route_post_validation,
    {
        "COMPLETE": END,
        "CLARIFY": END,
        "FAILED": END,
    },
)

inventory_graph = _inventory_builder.compile()