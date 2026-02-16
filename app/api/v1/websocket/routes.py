"""
HTTP route handlers for the websocket API module.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, WebSocket, status
from starlette.websockets import WebSocketDisconnect

from app.core.logging import get_logger
from app.websocket.events import CONTROL_TYPES, get_thread_event_dispatcher
from app.websocket.manager import WebSocketProtocolError, get_websocket_manager

router = APIRouter()
logger = get_logger(__name__)


@router.websocket("/ws/threads/{thread_id}")
async def websocket_thread_endpoint(websocket: WebSocket, thread_id: UUID) -> None:
    """
    Websocket thread endpoint.

    Args:
        websocket: Websocket.
        thread_id: Thread id.

    Returns:
        None.

    Example:
        >>> await websocket_thread_endpoint(...)
    """
    manager = get_websocket_manager()
    dispatcher = get_thread_event_dispatcher()

    try:
        claims = await manager.authenticate_websocket(websocket)
    except WebSocketProtocolError as exc:
        await websocket.close(code=exc.close_code, reason=exc.message)
        return

    user_id = str(claims["sub"])
    thread_room = manager.thread_room(str(thread_id))
    user_room = manager.normalize_room(f"user:{user_id}")

    async with manager.connection_context(
        websocket=websocket,
        user_id=user_id,
        initial_rooms=[thread_room, user_room],
    ) as connection:
        try:
            await manager.send_personal(
                connection.connection_id,
                {
                    "type": "connected",
                    "connection_id": connection.connection_id,
                    "user_id": user_id,
                    "thread_room": thread_room,
                    "user_room": user_room,
                },
            )

            while True:
                try:
                    raw_message = await websocket.receive_text()
                    parsed = manager.deserialize_message(raw_message)
                    message_type = str(parsed.get("type", "")).strip().lower()

                    if message_type in CONTROL_TYPES:
                        await manager.handle_client_message(
                            connection.connection_id, parsed
                        )
                    else:
                        await dispatcher.handle_message(
                            connection=connection,
                            thread_id=thread_id,
                            message=parsed,
                        )
                except WebSocketDisconnect as exc:
                    await manager.disconnect(
                        connection.connection_id,
                        code=exc.code,
                        reason="client_disconnect",
                        close_socket=False,
                    )
                    break
                except WebSocketProtocolError as exc:
                    await manager.send_personal(
                        connection.connection_id,
                        {
                            "type": "error",
                            "code": "protocol_error",
                            "message": exc.message,
                            "reconnect": False,
                        },
                    )
                except Exception:
                    logger.exception(
                        "Unhandled websocket handler error",
                        extra={
                            "event": "websocket.handler.error",
                            "thread_id": str(thread_id),
                            "user_id": user_id,
                            "connection_id": connection.connection_id,
                        },
                    )
                    await manager.send_personal(
                        connection.connection_id,
                        {
                            "type": "error",
                            "code": "internal_error",
                            "message": "Internal websocket error",
                            "reconnect": True,
                        },
                    )
                    await manager.disconnect(
                        connection.connection_id,
                        code=status.WS_1011_INTERNAL_ERROR,
                        reason="internal_handler_error",
                        close_socket=True,
                    )
                    break
        finally:
            dispatcher.release_connection(connection.connection_id)


@router.websocket("/ws/user")
async def websocket_user_endpoint(websocket: WebSocket) -> None:
    """
    Global user websocket endpoint for notifications.

    Args:
        websocket: Websocket.

    Returns:
        None.

    Example:
        >>> await websocket_user_endpoint(...)
    """
    manager = get_websocket_manager()

    try:
        claims = await manager.authenticate_websocket(websocket)
    except WebSocketProtocolError as exc:
        await websocket.close(code=exc.close_code, reason=exc.message)
        return

    user_id = str(claims["sub"])
    user_room = manager.normalize_room(f"user:{user_id}")

    async with manager.connection_context(
        websocket=websocket,
        user_id=user_id,
        initial_rooms=[user_room],
    ) as connection:
        try:
            await manager.send_personal(
                connection.connection_id,
                {
                    "type": "connected",
                    "connection_id": connection.connection_id,
                    "user_id": user_id,
                    "user_room": user_room,
                },
            )

            while True:
                try:
                    raw_message = await websocket.receive_text()
                    parsed = manager.deserialize_message(raw_message)
                    message_type = str(parsed.get("type", "")).strip().lower()

                    if message_type in CONTROL_TYPES:
                        await manager.handle_client_message(
                            connection.connection_id, parsed
                        )
                except WebSocketDisconnect as exc:
                    await manager.disconnect(
                        connection.connection_id,
                        code=exc.code,
                        reason="client_disconnect",
                        close_socket=False,
                    )
                    break
                except WebSocketProtocolError as exc:
                    await manager.send_personal(
                        connection.connection_id,
                        {
                            "type": "error",
                            "code": "protocol_error",
                            "message": exc.message,
                            "reconnect": False,
                        },
                    )
                except Exception:
                    logger.exception(
                        "Unhandled websocket handler error",
                        extra={
                            "event": "websocket.handler.error",
                            "user_id": user_id,
                            "connection_id": connection.connection_id,
                        },
                    )
                    await manager.send_personal(
                        connection.connection_id,
                        {
                            "type": "error",
                            "code": "internal_error",
                            "message": "Internal websocket error",
                            "reconnect": True,
                        },
                    )
                    await manager.disconnect(
                        connection.connection_id,
                        code=status.WS_1011_INTERNAL_ERROR,
                        reason="internal_handler_error",
                        close_socket=True,
                    )
                    break
        except Exception:
            logger.exception(
                "Fatal websocket error",
                extra={
                    "event": "websocket.fatal.error",
                    "user_id": user_id,
                },
            )

