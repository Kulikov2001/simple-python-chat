from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

class Message(BaseModel):
    sender_id: int
    receiver_id: int
    chat_id: int
    message: Optional[str] = None
    attachment: Optional[str] = None  # Путь к файлу или URL
    voice_message_url: Optional[str] = None  # Voice message URL (optional)

class ChatHistory(BaseModel):
    timestamp: datetime
    sender_id: int
    receiver_id: int
    chat_id: int
    message: Optional[str] = None
    attachment: Optional[str] = None  # Путь к файлу или URL
    voice_message_url: Optional[str] = None  # Voice message URL (optional)

class ChatList(BaseModel):
    chats: List[int]  # List of unique chatids

class SubscriptionMessage(BaseModel):
    type: str  # e.g., "subscribe" or "unsubscribe"
    chatId: int  # The chat ID to subscribe/unsubscribe to
class CreateChatRequest(BaseModel):
    user_ids: List[int]  # Ensure this is a list of integers