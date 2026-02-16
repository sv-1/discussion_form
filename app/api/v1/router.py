"""
API router composition for version 1 endpoints.
"""

from fastapi import APIRouter

from app.api.v1.admin.routes import router as admin_router
from app.api.v1.auth.routes import router as auth_router
from app.api.v1.comments.routes import router as comments_router
from app.api.v1.moderator.routes import router as moderator_router
from app.api.v1.search.routes import router as search_router
from app.api.v1.threads.routes import router as threads_router
from app.api.v1.users.routes import router as users_router
from app.api.v1.websocket.routes import router as websocket_router

api_router = APIRouter()
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(users_router, prefix="/users", tags=["users"])
api_router.include_router(threads_router, prefix="/threads", tags=["threads"])
api_router.include_router(comments_router, tags=["comments"])
api_router.include_router(search_router, prefix="/search", tags=["search"])
api_router.include_router(admin_router, prefix="/admin", tags=["admin"])
api_router.include_router(moderator_router, prefix="/moderator", tags=["moderator"])
api_router.include_router(websocket_router, tags=["websocket"])
