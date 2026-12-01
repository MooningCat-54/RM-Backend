from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from database import get_db
import models

router = APIRouter(prefix="/api", tags=["Conversations"])

#form verileri için modeller
class ConversationCreate(BaseModel):
    user_id: int
    recipient_id: int
    product_id: Optional[int] = None
    request_id: Optional[int] = None


#messajı oluşturmak için en az bir karakter
class MessageCreate(BaseModel):
    conversation_id: int
    sender_id: int
    content: str = Field(min_length=1)


#veride eğer bir ilan numarası varsa ilan numarı ile conversation nesnesini özet başka bir nesnede birleştiriyor yardımcı fonksiyon
def conversation_response(
    conversation: models.Conversation,
    user_id: int,
    db: Session,
) -> dict:
    other_user_id = (
        conversation.recipient_id
        if conversation.user_id == user_id
        else conversation.user_id
    )
    other_user = db.query(models.Profile).filter(models.Profile.id == other_user_id).first()
    product = (
        db.query(models.Product).filter(models.Product.id == conversation.product_id).first()
        if conversation.product_id is not None
        else None
    )
    purchase_request = (
        db.query(models.PurchaseRequest).filter(models.PurchaseRequest.id == conversation.request_id).first()
        if conversation.request_id is not None
        else None
    )
    last_message = (
        db.query(models.Message)
        .filter(models.Message.conversation_id == conversation.id)
        .order_by(models.Message.created_at.desc(), models.Message.id.desc())
        .first()
    )
    if other_user is None:
        raise HTTPException(status_code=404, detail="Konuşmadaki kullanıcı bulunamadı.")

    return {
        "id": conversation.id,
        "product_id": conversation.product_id,
        "product_title": product.title if product else None,
        "request_id": conversation.request_id,
        "request_title": purchase_request.title if purchase_request else None,
        "other_user_id": other_user.id,
        "other_user_name": other_user.full_name,
        "last_message": last_message.content if last_message else None,
        "updated_at": conversation.updated_at.isoformat(),
        "unread_count": 0,
    }

#özet nesne yoksa
def message_response(message: models.Message) -> dict:
    return {
        "id": message.id,
        "conversation_id": message.conversation_id,
        "sender_id": message.sender_id,
        "content": message.content,
        "created_at": message.created_at.isoformat() if message.created_at else None,
    }


@router.get("/conversations")
def get_conversations(
    user_id: int = Query(gt=0),
    db: Session = Depends(get_db),
):
    conversations = (
        db.query(models.Conversation)
        .filter(
            or_(
                models.Conversation.user_id == user_id,
                models.Conversation.recipient_id == user_id,
            )
        )
        .order_by(models.Conversation.updated_at.desc())
        .all()
    )
    return [conversation_response(conversation, user_id, db) for conversation in conversations]

@router.post("/conversations", status_code=status.HTTP_201_CREATED)
def start_conversation(
    data: ConversationCreate,
    db: Session = Depends(get_db),
):
    if data.user_id == data.recipient_id:
        raise HTTPException(status_code=400, detail="Kullanıcı kendi kendine konuşma başlatamaz.")

    for user_id in (data.user_id, data.recipient_id):
        if not db.query(models.Profile.id).filter(models.Profile.id == user_id).first():
            raise HTTPException(status_code=404, detail="Kullanıcı bulunamadı.")
    if data.product_id is not None and not db.query(models.Product.id).filter(
        models.Product.id == data.product_id
    ).first():
        raise HTTPException(status_code=404, detail="İlan bulunamadı.")
    if data.request_id is not None and not db.query(models.PurchaseRequest.id).filter(
        models.PurchaseRequest.id == data.request_id
    ).first():
        raise HTTPException(status_code=404, detail="Alım talebi bulunamadı.")
    if data.product_id is not None and data.request_id is not None:
        raise HTTPException(status_code=422, detail="Bir konuşma yalnızca bir ilan türüne bağlanabilir.")

    matching_conversations = (
        db.query(models.Conversation)
        .filter(
            or_(
                (
                    (models.Conversation.user_id == data.user_id)
                    & (models.Conversation.recipient_id == data.recipient_id)
                ),
                (
                    (models.Conversation.user_id == data.recipient_id)
                    & (models.Conversation.recipient_id == data.user_id)
                ),
            ),
            models.Conversation.product_id.is_(data.product_id),
            models.Conversation.request_id.is_(data.request_id),
        )
        .all()
    )
    if matching_conversations:
        conversation = matching_conversations[0]
    else:
        conversation = models.Conversation(
            user_id=data.user_id,
            recipient_id=data.recipient_id,
            product_id=data.product_id,
            request_id=data.request_id,
        )
        db.add(conversation)
        db.commit()
        db.refresh(conversation)

    return conversation_response(conversation, data.user_id, db)


@router.get("/conversations/{conversation_id}/messages")
def get_messages(conversation_id: int, db: Session = Depends(get_db)):
    conversation = (
        db.query(models.Conversation)
        .filter(models.Conversation.id == conversation_id)
        .first()
    )
    if not conversation:
        raise HTTPException(status_code=404, detail="Konuşma bulunamadı.")

    messages = (
        db.query(models.Message)
        .filter(models.Message.conversation_id == conversation_id)
        .order_by(models.Message.created_at.asc(), models.Message.id.asc())
        .all()
    )
    return [message_response(message) for message in messages]


@router.post("/messages", status_code=status.HTTP_201_CREATED)
def send_message(data: MessageCreate, db: Session = Depends(get_db)):
    conversation = (
        db.query(models.Conversation)
        .filter(models.Conversation.id == data.conversation_id)
        .first()
    )
    if not conversation:
        raise HTTPException(status_code=404, detail="Konuşma bulunamadı.")

    if not db.query(models.Profile.id).filter(models.Profile.id == data.sender_id).first():
        raise HTTPException(status_code=404, detail="Gönderen kullanıcı bulunamadı.")

    receiver_id = (
        conversation.recipient_id
        if data.sender_id == conversation.user_id
        else conversation.user_id
    )
    message = models.Message(
        conversation_id=conversation.id,
        sender_id=data.sender_id,
        receiver_id=receiver_id,
        content=data.content,
    )
    conversation.updated_at = datetime.utcnow()
    db.add(message)
    db.commit()
    db.refresh(message)
    return message_response(message)
