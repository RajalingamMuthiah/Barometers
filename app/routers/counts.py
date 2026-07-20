from datetime import datetime, timezone
from uuid import uuid4

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth import get_current_outlet
from app.db import get_database
from app.models import (
    AddLineInput,
    LineCorrectionInput,
    StockCountDetailResponse,
    StockCountSessionResponse,
    StockCountSummaryResponse,
)


router = APIRouter(prefix="/counts", tags=["counts"])


def parse_object_id(raw_id: str) -> ObjectId | None:
    try:
        return ObjectId(raw_id)
    except Exception:
        return None


def stock_count_not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stock count session not found")


def stock_count_line_not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stock count line not found")


def serialize_session(document: dict) -> StockCountSessionResponse:
    return StockCountSessionResponse(
        id=str(document["_id"]),
        status=document["status"],
        started_at=document.get("started_at") or document["created_at"],
        finalized_at=document.get("finalized_at"),
        outlet_id=document["outlet_id"],
    )


def serialize_line(document: dict) -> dict:
    return {
        "line_id": document["line_id"],
        "count_id": document["count_id"],
        "created_at": document["created_at"],
        "item": document.get("item"),
        "quantity": document.get("quantity"),
        "unit": document.get("unit"),
        "location": document.get("location"),
        "matched_item_id": document.get("matched_item_id"),
        "confidence": document.get("confidence", 0.0),
        "flagged": document.get("flagged", True),
    }


def serialize_summary(document: dict, line_count: int, flagged_count: int) -> StockCountSummaryResponse:
    return StockCountSummaryResponse(
        id=str(document["_id"]),
        status=document["status"],
        started_at=document.get("started_at") or document["created_at"],
        finalized_at=document.get("finalized_at"),
        line_count=line_count,
        flagged_count=flagged_count,
    )


async def get_owned_count_or_404(count_id: str, outlet_id: str) -> dict:
    object_id = parse_object_id(count_id)
    if object_id is None:
        raise stock_count_not_found()

    database = get_database()
    count_document = await database["stock_counts"].find_one({"_id": object_id})
    if count_document is None or count_document.get("outlet_id") != outlet_id:
        raise stock_count_not_found()

    return count_document


@router.post("/", response_model=StockCountSessionResponse, status_code=status.HTTP_201_CREATED)
async def create_stock_count_session(
    outlet_id: str = Depends(get_current_outlet),
) -> StockCountSessionResponse:
    database = get_database()
    started_at = datetime.now(timezone.utc)
    session_document = {
        "status": "in_progress",
        "started_at": started_at,
        "created_at": started_at,
        "finalized_at": None,
        "outlet_id": outlet_id,
    }
    result = await database["stock_counts"].insert_one(session_document)
    created_session = await database["stock_counts"].find_one({"_id": result.inserted_id})
    if created_session is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Stock count session could not be created",
        )

    return serialize_session(created_session)


@router.get("/", response_model=list[StockCountSummaryResponse])
async def list_stock_count_sessions(
    limit: int = Query(default=20, ge=1, le=100),
    before: datetime | None = Query(default=None),
    outlet_id: str = Depends(get_current_outlet),
) -> list[StockCountSummaryResponse]:
    database = get_database()
    query: dict[str, object] = {"outlet_id": outlet_id}
    if before is not None:
        query["created_at"] = {"$lt": before}

    sessions = await database["stock_counts"].find(query).sort("created_at", -1).limit(limit).to_list(length=limit)

    response: list[StockCountSummaryResponse] = []
    for session_document in sessions:
        count_id = str(session_document["_id"])
        line_count = await database["stock_count_lines"].count_documents({"count_id": count_id})
        flagged_count = await database["stock_count_lines"].count_documents({"count_id": count_id, "flagged": True})
        response.append(serialize_summary(session_document, line_count=line_count, flagged_count=flagged_count))

    return response


@router.get("/{count_id}", response_model=StockCountDetailResponse)
async def get_stock_count_session_detail(
    count_id: str,
    outlet_id: str = Depends(get_current_outlet),
) -> StockCountDetailResponse:
    count_document = await get_owned_count_or_404(count_id, outlet_id)
    database = get_database()
    line_documents = await database["stock_count_lines"].find({"count_id": count_id}).sort("created_at", 1).to_list(length=None)

    return StockCountDetailResponse(
        session=serialize_session(count_document),
        lines=[serialize_line(document) for document in line_documents],
    )


@router.post("/{count_id}/lines", status_code=status.HTTP_201_CREATED)
async def add_stock_count_line(
    count_id: str,
    body: AddLineInput,
    outlet_id: str = Depends(get_current_outlet),
) -> dict:
    await get_owned_count_or_404(count_id, outlet_id)

    database = get_database()

    line_document = {
        "count_id": count_id,
        "line_id": uuid4().hex,
        "created_at": datetime.now(timezone.utc),
        "item": body.item,
        "quantity": body.qty,
        "unit": body.unit,
        "location": body.location,
        "matched_item_id": body.item,
        "confidence": 100.0,
        "flagged": False,
    }
    await database["stock_count_lines"].insert_one(line_document)

    return serialize_line(line_document)


@router.patch("/{count_id}/lines/{line_id}")
async def correct_stock_count_line(
    count_id: str,
    line_id: str,
    body: LineCorrectionInput,
    outlet_id: str = Depends(get_current_outlet),
) -> dict:
    await get_owned_count_or_404(count_id, outlet_id)

    database = get_database()
    line_document = await database["stock_count_lines"].find_one({"count_id": count_id, "line_id": line_id})
    if line_document is None:
        raise stock_count_line_not_found()

    updates = {
        "quantity": body.quantity,
        "unit": body.unit,
        "matched_item_id": body.matched_item_id,
        "flagged": False,
    }
    await database["stock_count_lines"].update_one(
        {"_id": line_document["_id"]},
        {"$set": updates},
    )
    updated_line = await database["stock_count_lines"].find_one({"_id": line_document["_id"]})
    if updated_line is None:
        raise stock_count_line_not_found()

    return serialize_line(updated_line)


@router.post("/{count_id}/finalize", response_model=StockCountSessionResponse)
async def finalize_stock_count_session(
    count_id: str,
    outlet_id: str = Depends(get_current_outlet),
) -> StockCountSessionResponse:
    count_document = await get_owned_count_or_404(count_id, outlet_id)

    database = get_database()
    unresolved_line = await database["stock_count_lines"].find_one({"count_id": count_id, "flagged": True})
    if unresolved_line is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot finalize session with unresolved flags",
        )

    await database["stock_counts"].update_one(
        {"_id": count_document["_id"]},
        {"$set": {"status": "finalized", "finalized_at": datetime.now(timezone.utc)}},
    )
    finalized_session = await database["stock_counts"].find_one({"_id": count_document["_id"]})
    if finalized_session is None:
        raise stock_count_not_found()

    return serialize_session(finalized_session)