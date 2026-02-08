from contextlib import asynccontextmanager
from datetime import datetime, timedelta
import json
from typing import List

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends, HTTPException, status, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordRequestForm
from pydub import AudioSegment
from pywebpush import webpush, WebPushException

from app.auth import get_password_hash, verify_password, create_access_token, get_current_user
from app.core.config import get_settings
from app.database import database, chat_history, users, chat_participants
from app.models import Message, ChatHistory, ChatList, SubscriptionMessage, CreateChatRequest
from app.schemas import UserCreate, Token
from app.services.chat import ConnectionManager, get_or_create_chat

settings = get_settings()
UPLOAD_DIR = settings.upload_dir
VOICE_UPLOAD_DIR = settings.voice_upload_dir

# Define a lifespan manager using @asynccontextmanager
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup logic
    await database.connect()
    print("Database connected.")
    try:
        yield  # This is where the app runs
    finally:
        # Shutdown logic
        await database.disconnect()
        print("Database disconnected.")

# Initialize FastAPI app with lifespan
app = FastAPI(lifespan=lifespan)

@app.get("/ping", response_model=str)
async def ping():
    return "pong"

@app.post("/subscribe")
async def subscribe(subscription: dict):
    # Save the subscription to your database
    subscription_id = await save_subscription_to_db(subscription)
    return {"status": "success", "subscription_id": subscription_id}

@app.post("/send_notification")
async def send_notification(payload: dict):
    if not settings.vapid_private_key or not settings.vapid_subject:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="VAPID_PRIVATE_KEY and VAPID_SUBJECT must be set to send notifications",
        )
    vapid_claims = {"sub": settings.vapid_subject}
    subscriptions = await get_all_subscriptions_from_db()
    for subscription in subscriptions:
        try:
            webpush(
                subscription_info=subscription,
                data=json.dumps(payload),
                vapid_private_key=settings.vapid_private_key,
                vapid_claims=vapid_claims,
            )
        except WebPushException as e:
            print(f"Failed to send notification: {e}")

@app.get("/user/{username}", response_model=dict)
async def get_user_by_username(username: str):
    # Query the database for the user
    query = users.select().where(users.c.username == username)
    user = await database.fetch_one(query)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    return {"id": user["id"], "username": user["username"]}

@app.post("/create_chat/", response_model=dict)
async def create_chat(payload: CreateChatRequest, current_user_id: int = Depends(get_current_user)):
    # Extract user_ids from the payload
    user_ids = payload.user_ids

    # Ensure the current user is included in the participants
    if current_user_id not in user_ids:
        user_ids.append(current_user_id)

    # Get or create the chat
    chat_id = await get_or_create_chat(user_ids)

    return {"chat_id": chat_id}

@app.post("/upload/")
async def upload_file(file: UploadFile = File(...)):
    # Создаем директорию, если она не существует
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    # Сохраняем файл
    file_path = UPLOAD_DIR / file.filename
    with open(file_path, "wb") as f:
        f.write(await file.read())

    # Возвращаем путь к файлу
    return {"file_url": f"/uploads/{file.filename}"}

@app.get("/uploads/{filename}")
async def download_file(filename: str):
    file_path = UPLOAD_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(file_path, filename=filename)

@app.post("/upload_voice/")
async def upload_voice(file: UploadFile = File(...)):
    VOICE_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    # Генерация уникального имени файла
    timestamp = datetime.now().strftime("%Y-%m-%d-%H-%M-%S")
    chatid = "chat_1_2"  # Замените на реальный chatid из запроса
    file_extension = ".mp3"
    file_name = f"{timestamp}-{chatid}{file_extension}"
    file_path = VOICE_UPLOAD_DIR / file_name

    # Конвертация аудио в формат .ogg
    audio = AudioSegment.from_file(file.file)
    audio.export(file_path, format="mp3")

    return {"voice_url": f"/uploads/voice/{file_name}"}
    
@app.get("/uploads/voice/{filename}")
async def download_voice(filename: str):
    file_path = VOICE_UPLOAD_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(file_path, media_type="audio/ogg")

@app.post("/register", response_model=dict)
async def register(user: UserCreate):
    query = users.insert().values(
        username=user.username,
        hashed_password=get_password_hash(user.password),
    )
    await database.execute(query)
    return {"message": "User registered successfully"}

# Login and generate JWT token
@app.post("/token", response_model=Token)
async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends()):
    query = users.select().where(users.c.username == form_data.username)
    user = await database.fetch_one(query)
    if not user or not verify_password(form_data.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=30)
    access_token = create_access_token(
        data={"sub": user["username"], "id": user["id"]}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}


# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

manager = ConnectionManager()

@app.websocket("/ws/{userid}/{chat_id}")
async def websocket_endpoint(websocket: WebSocket, userid: int, chat_id: int):
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=1008, reason="Missing token")
        return

    try:
        # Verify the token and extract the user ID
        current_user_id = await get_current_user(token)
    except HTTPException as e:
        await websocket.close(code=1008, reason=e.detail)
        return

    # Verify that the user ID matches the one in the URL
    if current_user_id != userid:
        await websocket.close(code=1008, reason="Unauthorized access to chat")
        return

    query = chat_participants.select().where(
        (chat_participants.c.chat_id == chat_id) & (chat_participants.c.user_id == userid)
    )
    participant = await database.fetch_one(query)

    if not participant:
        await websocket.close(code=1008, reason="You are not authorized to join this chat")
        return

    await manager.connect(websocket, chat_id)
    try:
        while True:
            raw_data = await websocket.receive_json()

            # Check if the message is a subscription request
            if raw_data.get("type") in ["subscribe", "unsubscribe"]:
                # Validate as a SubscriptionMessage
                subscription_message = SubscriptionMessage(**raw_data)
                if subscription_message.type == "subscribe":
                    print(f"User {userid} subscribed to chat {subscription_message.chatId}")
                elif subscription_message.type == "unsubscribe":
                    print(f"User {userid} unsubscribed from chat {subscription_message.chatId}")
            else:
                # Validate as a regular chat message
                raw_data.setdefault("attachment", None)
                raw_data.setdefault("message", None)
                raw_data.setdefault("voice_message_url", None)
                message = Message(**raw_data)

                # Save message to database
                query = chat_history.insert().values(
                    timestamp=datetime.now(),
                    chat_id=chat_id,
                    sender_id=current_user_id,
                   # receiver_id=message.receiver_id,
                    receiver_id=0,
                    message=message.message,
                    attachment=message.attachment,
                    voice_message_url=message.voice_message_url,
                )
                await database.execute(query)

                # Broadcast message to all participants in the chat
                await manager.broadcast(chat_id, message.dict())
    except WebSocketDisconnect:
        print(f"User {userid} disconnected from chat {chat_id}")
        manager.disconnect(websocket, chat_id)

@app.get("/chats/{userid}", response_model=ChatList)
async def get_user_chats(
    userid: int,
    current_user_id: int = Depends(get_current_user),
):
    # Ensure the user is authorized to view their own chats
    if userid != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view this user's chats",
        )

    # Fetch chat IDs from chat_participants
    query = chat_participants.select().where(chat_participants.c.user_id == userid)
    results = await database.fetch_all(query)
    chat_ids = [result["chat_id"] for result in results]

    return ChatList(chats=chat_ids)
#, dependencies=[Depends(get_current_user)]
@app.get("/history/{chat_id}", response_model=List[ChatHistory])
async def get_chat_history(
    chat_id: int,
    current_user_id: int = Depends(get_current_user),
    limit: int = 50,
    offset: int = 0,
):
    # Check if the user is a participant in the chat
    query = chat_participants.select().where(
        (chat_participants.c.chat_id == chat_id) & (chat_participants.c.user_id == current_user_id)
    )
    participant = await database.fetch_one(query)

    if not participant:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view this chat",
        )

    # Fetch paginated chat history
    query = (
        chat_history.select()
        .where(chat_history.c.chat_id == chat_id)
        .order_by(chat_history.c.timestamp)
        .limit(limit)
        .offset(offset)
    )
    results = await database.fetch_all(query)

    return [ChatHistory(**result) for result in results]
