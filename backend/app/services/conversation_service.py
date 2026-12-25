
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Conversation, Message


class ConversationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_or_create_conversation(
        self,
        shipment_id: uuid.UUID,
        channel: str = "web_chat",
    ) -> Conversation:
        query = (
            select(Conversation)
            .where(
                Conversation.shipment_id == shipment_id,
                Conversation.status == "active",
                Conversation.channel == channel,
            )
            .options(selectinload(Conversation.messages))
            .order_by(Conversation.started_at.desc())
        )

        result = await self.db.execute(query)
        conversation = result.scalars().first()

        if conversation:
            return conversation

        conversation = Conversation(
            shipment_id=shipment_id,
            channel=channel,
            status="active",
            context={},
        )

        self.db.add(conversation)
        await self.db.flush()

        return conversation

    async def add_message(
        self,
        conversation_id: uuid.UUID,
        sender: str,
        content: str,
    ) -> Message:
        message = Message(
            conversation_id=conversation_id,
            sender=sender,
            content=content,
            message_type="text",
        )

        self.db.add(message)
        await self.db.flush()

        return message

    async def update_context(
        self,
        conversation: Conversation,
        context: dict,
    ) -> None:
        conversation.context = context
        await self.db.flush()
