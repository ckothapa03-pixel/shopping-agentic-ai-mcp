"""Authenticated delivery address endpoints."""

from fastapi import APIRouter, Response
from app.api.dependencies import User
from app.domains.commerce import address_repository as addresses
from app.schemas import models

router = APIRouter()


@router.get("/api/v1/addresses")
def list_addresses(user: User):
    return addresses.list_addresses(user["user_id"])


@router.post("/api/v1/addresses", status_code=201)
def create_address(data: models.Address, user: User):
    return addresses.create_address(user["user_id"], **data.model_dump())


@router.put("/api/v1/addresses/{address_id}")
def update_address(address_id: int, data: models.Address, user: User):
    return addresses.update_address(user["user_id"], address_id, **data.model_dump())


@router.delete("/api/v1/addresses/{address_id}", status_code=204)
def remove_address(address_id: int, user: User):
    addresses.delete_address(user["user_id"], address_id)
    return Response(status_code=204)
