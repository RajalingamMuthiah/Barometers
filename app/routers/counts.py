from datetime import datetime, timezone
from uuid import uuid4

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status

from app.auth import get_current_outlet
from app.db import get_database
from app.models import AddLineInput, LineCorrectionInput, StockCountSessionResponse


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
        created_at=document["created_at"],
        outlet_id=document["outlet_id"],
    )


def serialize_line(document: dict) -> dict:
    return {
        "line_id": document["line_id"],
        "count_id": document["count_id"],
        "created_at": document["created_at"],
        "quantity": document.get("quantity"),
        "unit": document.get("unit"),
        "matched_item_id": document.get("matched_item_id"),
        "confidence": document.get("confidence", 0.0),
        "flagged": document.get("flagged", True),
    }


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
    session_document = {
        "status": "in_progress",
        "created_at": datetime.now(timezone.utc),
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
        {"$set": {"status": "finalized"}},
    )
    finalized_session = await database["stock_counts"].find_one({"_id": count_document["_id"]})
    if finalized_session is None:
        raise stock_count_not_found()

    return serialize_session(finalized_session)