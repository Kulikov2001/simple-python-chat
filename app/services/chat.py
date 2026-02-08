from typing import Dict, Set
from fastapi import WebSocket

from app.database import database, chat_participants, chats


class ConnectionManager:
    def __init__(self) -> None:
        self.active_connections: Dict[int, Set[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, chat_id: int) -> None:
        await websocket.accept()
        if chat_id not in self.active_connections:
            self.active_connections[chat_id] = set()
        self.active_connections[chat_id].add(websocket)

    def disconnect(self, websocket: WebSocket, chat_id: int) -> None:
        if chat_id in self.active_connections:
            self.active_connections[chat_id].remove(websocket)
            if not self.active_connections[chat_id]:
                del self.active_connections[chat_id]

    async def broadcast(self, chat_id: int, message: dict) -> None:
        if chat_id in self.active_connections:
            for connection in self.active_connections[chat_id]:
                await connection.send_json(message)


async def get_or_create_chat(user_ids: list[int]) -> int:
    query = chat_participants.select().where(chat_participants.c.user_id.in_(user_ids))
    results = await database.fetch_all(query)

    chat_map: Dict[int, Set[int]] = {}
    for result in results:
        chat_map.setdefault(result["chat_id"], set()).add(result["user_id"])

    for chat_id, participants in chat_map.items():
        if set(user_ids).issubset(participants):
            return chat_id

    query = chats.insert().values(type="private" if len(user_ids) == 2 else "group")
    chat_id = await database.execute(query)

    values = [{"chat_id": chat_id, "user_id": user_id} for user_id in user_ids]
    query = chat_participants.insert().values(values)
    await database.execute(query)

    return chat_id
