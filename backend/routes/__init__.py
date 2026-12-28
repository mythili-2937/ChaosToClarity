from fastapi import APIRouter
from fastapi.routing import APIRoute
from ..schemas.common import ErrorResponse, unavailable


class FoundationRoute(APIRoute):
    """Keep typed Swagger contracts without parsing files or profiles in B1."""

    def get_route_handler(self):
        async def pending(request):
            unavailable(self.summary or self.name)
        return pending


def pending_router():
    return APIRouter(route_class=FoundationRoute, responses={
        501: {"model": ErrorResponse, "description": "Reserved for a later module"}
    })
