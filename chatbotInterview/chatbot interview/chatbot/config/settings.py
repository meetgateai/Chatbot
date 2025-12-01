from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    # Dify API
    dify_api_key: str
    dify_api_url: str = "https://dify.meetgate.ai/v1/workflows/run"
    preparation_key: str
    
    # Meetgate API
    api_base_url: str = "https://meet.api.meetgate.ai/api"
    meeting_question_endpoint: str = "/MeetingQuestion/GetMeetingQuestionByMeetingInvitationId"
    dify_answer_summary_endpoint: str = "/Dify/AnswerSummary"
    meeting_record_endpoint: str = "/MeetingRecord/CreateMeetingRecord"
    meeting_log_endpoint: str = "/MeetingLog/CreateMeetingLog"
    get_meeting_endpoint: str = "/Meeting/GetMeetingByMeetingInvitationId"
    complete_meeting_endpoint: str = "/MeetingInvitation/CompleteMeetingInvitation"
    meet_api_base_url: str = "https://meet.api.meetgate.ai/api"
    
    # Server
    host: str = "0.0.0.0"
    port: int = 8002
    
    class Config:
        env_file = ".env"
        case_sensitive = False

settings = Settings()