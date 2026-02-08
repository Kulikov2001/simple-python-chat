from databases import Database
from sqlalchemy import MetaData, Table, Column, Integer, String, Text, TIMESTAMP, ForeignKey, PrimaryKeyConstraint
from sqlalchemy.sql import func

from app.core.config import get_settings

settings = get_settings()

# Database connection URL
DATABASE_URL = settings.database_url

# Initialize database connection
database = Database(DATABASE_URL)
metadata = MetaData()

users = Table(
    "users",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("username", String, unique=True, nullable=False),
    Column("hashed_password", String, nullable=False),
)

# Define the chat_history table
chat_history = Table(
    "chat_history",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("timestamp", TIMESTAMP(timezone=True), server_default=func.now()),
    Column("sender_id", Integer, nullable=False),
    Column("receiver_id", Integer, nullable=False),
    Column("chat_id", Integer, ForeignKey("chats.id", ondelete="CASCADE"), nullable=False),
    Column("message", Text, nullable=True),
    Column("attachment", String, nullable=True),
    Column("voice_message_url", String, nullable=True),
)
# Define the chat_participants table
chat_participants = Table(
    "chat_participants",
    metadata,
    Column("chat_id", Integer, ForeignKey("chats.id", ondelete="CASCADE"), nullable=False),  # References chats.id
    Column("user_id", Integer, nullable=False),  # ID of a participant in the chat
    PrimaryKeyConstraint("chat_id", "user_id"),  # Composite primary key
)
chats = Table(
    "chats",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("created_at", TIMESTAMP(timezone=True), server_default=func.now()),
    Column("type", String(50), nullable=False, server_default="private"),
)
