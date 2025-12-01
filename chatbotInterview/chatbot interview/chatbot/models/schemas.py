from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum

class InterviewStep(str, Enum):
    WAITING_FOR_ID = "waiting_for_id"
    GREETING = "greeting"
    PREPARATION_CHECK = "preparation_check"
    INTERVIEW_STARTED = "interview_started"
    INTERVIEW_COMPLETED = "interview_completed"

class MeetingIdRequest(BaseModel):
    meeting_invitation_id: str = Field(..., description="Meeting invitation ID")

class InterviewChatRequest(BaseModel):
    meeting_invitation_id: str = Field(..., description="Meeting invitation ID")
    message: str = Field(..., description="User message")
    session_id: Optional[str] = Field(None, description="Session ID for context")
    step: Optional[InterviewStep] = Field(InterviewStep.WAITING_FOR_ID, description="Current interview step")

class InterviewChatResponse(BaseModel):
    response: str
    session_id: str
    step: InterviewStep
    is_completed: bool = False
    metadata: Optional[Dict[str, Any]] = None

class MeetingQuestion(BaseModel):
    id: str
    title: str
    description: Optional[str] = None
    isLastQuestion: bool = False

class SessionState(BaseModel):
    session_id: str
    meeting_invitation_id: Optional[str] = None
    step: InterviewStep = InterviewStep.WAITING_FOR_ID
    current_question: Optional[MeetingQuestion] = None
    candidate_name: str = ""
    candidate_surname: str = ""
    welcoming_text: str = ""
    end_text: str = ""
    is_completed: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class DifyApiResponse(BaseModel):
    output: Optional[str] = None
    readyState: Optional[bool] = None
    data: Optional[Dict[str, Any]] = None

class MeetingData(BaseModel):
    candidateName: Optional[str] = None
    candidateSurname: Optional[str] = None
    welcomingText: Optional[str] = None
    endText: Optional[str] = None