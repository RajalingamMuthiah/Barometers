from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.auth import get_current_outlet
from app.db import get_database
from app.models import InventoryItemCreate, InventoryItemResponse


router = APIRouter(prefix="/inventory", tags=["inventory"])


def serialize_inventory_item(document: dict) -> InventoryItemResponse:
    return InventoryItemResponse(
        id=str(document["_id"]),
        name=document["name"],
        unit=document["unit"],
        aliases=document.get("aliases", []),
    )


def parse_item_id(item_id: str) -> ObjectId | None:
    try:
        return ObjectId(item_id)
    except Exception:
        return None


@router.get("/", response_model=list[InventoryItemResponse])
async def list_inventory_items(
    outlet_id: str = Depends(get_current_outlet),
) -> list[InventoryItemResponse]:
    database = get_database()
    cursor = database["inventory_items"].find({"outlet_id": outlet_id})
    items = await cursor.to_list(length=None)
    return [serialize_inventory_item(item) for item in items]


@router.post("/", response_model=InventoryItemResponse, status_code=status.HTTP_201_CREATED)
async def create_inventory_item(
    payload: InventoryItemCreate,
    outlet_id: str = Depends(get_current_outlet),
) -> InventoryItemResponse:
    database = get_database()
    document = payload.model_dump()
    document["outlet_id"] = outlet_id

    result = await database["inventory_items"].insert_one(document)
    created_item = await database["inventory_items"].find_one({"_id": result.inserted_id})
    if created_item is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Inventory item could not be created",
        )

    return serialize_inventory_item(created_item)


@router.put("/{item_id}", response_model=InventoryItemResponse)
async def update_inventory_item(
    item_id: str,
    payload: InventoryItemCreate,
    outlet_id: str = Depends(get_current_outlet),
) -> InventoryItemResponse:
    object_id = parse_item_id(item_id)
    if object_id is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory item not found")

    database = get_database()
    existing_item = await database["inventory_items"].find_one({"_id": object_id})
    if existing_item is None or existing_item.get("outlet_id") != outlet_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory item not found")

    update_document = payload.model_dump()
    await database["inventory_items"].update_one(
        {"_id": object_id},
        {"$set": update_document},
    )
    updated_item = await database["inventory_items"].find_one({"_id": object_id})
    if updated_item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory item not found")

    return serialize_inventory_item(updated_item)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_inventory_item(
    item_id: str,
    outlet_id: str = Depends(get_current_outlet),
) -> Response:
    object_id = parse_item_id(item_id)
    if object_id is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory item not found")

    database = get_database()
    existing_item = await database["inventory_items"].find_one({"_id": object_id})
    if existing_item is None or existing_item.get("outlet_id") != outlet_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory item not found")

    await database["inventory_items"].delete_one({"_id": object_id})
    return Response(status_code=status.HTTP_204_NO_CONTENT)