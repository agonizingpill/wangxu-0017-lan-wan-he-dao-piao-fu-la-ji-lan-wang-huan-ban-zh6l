"""Routes for interception patrols, estimates, resources and field shifts."""
from fastapi import APIRouter

from domain import load_routes, patrol_routes, resource_routes, shift_routes

router = APIRouter()
for group in (patrol_routes, load_routes, resource_routes, shift_routes):
    router.include_router(group.router)
