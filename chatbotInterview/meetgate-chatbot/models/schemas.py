from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime

class ChatRequest(BaseModel):
    meeting_id: str = Field(..., description="Görüşme ID'si")
    message: str = Field(..., description="Kullanıcının mesajı")
    conversation_id: Optional[str] = Field(None, description="Konuşma ID'si (context için)")

class ChatResponse(BaseModel):
    response: str
    conversation_id: str
    metadata: Optional[Dict[str, Any]] = None
    suggested_actions: Optional[List[str]] = None

class Candidate(BaseModel):
    id: str
    name: str
    surname: str
    email: str
    statusText: str
    characteristicFeatureScore: float
    criterionScore: float
    avarageScore: float
    sentimentAnalysisComment: Optional[str] = None

class MeetingRecordItem(BaseModel):
    id: str
    givenAnswer: str
    meetingQuestionTitle: str
    meetingQuestionDescription: str
    score: float
    scoreAnalysisReason: str
    weight: int
    sortId: int

class CandidateDetail(BaseModel):
    meetingInvitationId: str
    totalScore: float
    meetingRecordItemList: List[MeetingRecordItem]

class ConversationContext(BaseModel):
    conversation_id: str
    meeting_id: str
    current_candidates: Optional[List[str]] = None
    current_candidate_id: Optional[str] = None
    last_query_type: Optional[str] = None
    history: List[Dict[str, str]] = []
    created_at: datetime = Field(default_factory=datetime.utcnow)