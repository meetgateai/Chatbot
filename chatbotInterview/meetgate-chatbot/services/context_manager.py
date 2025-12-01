import redis
import json
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
from config.settings import settings
from models.schemas import ConversationContext
import uuid

class ContextManager:
    def __init__(self):
        self.redis_client = redis.Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            db=settings.redis_db,
            decode_responses=True
        )
        self.ttl = 86400  # 24 hours
    
    def _get_key(self, conversation_id: str) -> str:
        return f"conversation:{conversation_id}"
    
    def create_context(self, meeting_id: str) -> ConversationContext:
        """Yeni konuşma context'i oluştur"""
        conversation_id = str(uuid.uuid4())
        context = ConversationContext(
            conversation_id=conversation_id,
            meeting_id=meeting_id
        )
        self.save_context(context)
        return context
    
    def save_context(self, context: ConversationContext):
        """Context'i Redis'e kaydet"""
        key = self._get_key(context.conversation_id)
        self.redis_client.setex(
            key,
            self.ttl,
            context.model_dump_json()
        )
    
    def get_context(self, conversation_id: str) -> Optional[ConversationContext]:
        """Context'i Redis'ten getir"""
        key = self._get_key(conversation_id)
        data = self.redis_client.get(key)
        
        if data:
            return ConversationContext.model_validate_json(data)
        return None
    
    def update_context(
        self,
        conversation_id: str,
        **updates
    ) -> ConversationContext:
        """Context'i güncelle"""
        context = self.get_context(conversation_id)
        if not context:
            raise ValueError(f"Context not found: {conversation_id}")
        
        for key, value in updates.items():
            if hasattr(context, key):
                setattr(context, key, value)
        
        self.save_context(context)
        return context
    
    def add_to_history(
        self,
        conversation_id: str,
        user_message: str,
        assistant_response: str
    ):
        """Konuşma geçmişine ekle"""
        context = self.get_context(conversation_id)
        if context:
            context.history.append({
                "user": user_message,
                "assistant": assistant_response,
                "timestamp": datetime.utcnow().isoformat()
            })
            self.save_context(context)