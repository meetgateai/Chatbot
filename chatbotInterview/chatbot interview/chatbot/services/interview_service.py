import json
import uuid
import requests
from typing import Dict, Optional, Any
from datetime import datetime
from models.schemas import (
    InterviewStep, SessionState, MeetingQuestion, 
    DifyApiResponse, MeetingData, InterviewChatResponse
)
from config.settings import settings

class InterviewService:
    def __init__(self):
        self.sessions: Dict[str, SessionState] = {}
    
    def get_session_state(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get session state"""
        session = self.sessions.get(session_id)
        return session.model_dump() if session else None
    
    def _create_session(self, meeting_invitation_id: str) -> str:
        """Create new session"""
        session_id = str(uuid.uuid4())
        self.sessions[session_id] = SessionState(
            session_id=session_id,
            meeting_invitation_id=meeting_invitation_id
        )
        return session_id
    
    def _update_session(self, session_id: str, **kwargs):
        """Update session state"""
        if session_id in self.sessions:
            session = self.sessions[session_id]
            for key, value in kwargs.items():
                if hasattr(session, key):
                    setattr(session, key, value)
            session.updated_at = datetime.utcnow()
    
    async def start_interview(self, meeting_invitation_id: str) -> Dict[str, Any]:
        """Start interview with meeting invitation ID"""
        session_id = self._create_session(meeting_invitation_id)
        
        # Get meeting details first
        meeting_response = await self.get_meeting_by_meeting_invitation_id(meeting_invitation_id)
        
        if meeting_response.get("status") and meeting_response.get("data"):
            meeting_data = meeting_response["data"]
            self._update_session(
                session_id,
                candidate_name=meeting_data.get("candidateName", ""),
                candidate_surname=meeting_data.get("candidateSurname", ""),
                welcoming_text=meeting_data.get("welcomingText", ""),
                end_text=meeting_data.get("endText", ""),
                step=InterviewStep.GREETING
            )
        
        # Return greeting message instead of asking for ID again
        return {
            "response": "Selam ben Meetgate Yapay zeka asistanınız Semih, hazırsanız başlayalım mı?",
            "session_id": session_id,
            "step": InterviewStep.GREETING,
            "is_completed": False
        }
    
    async def process_message(self, meeting_invitation_id: str, message: str, 
                            session_id: Optional[str] = None, step: InterviewStep = InterviewStep.WAITING_FOR_ID) -> Dict[str, Any]:
        """Process user message based on current step"""
        
        if not session_id:
            session_id = self._create_session(meeting_invitation_id)
        
        session = self.sessions.get(session_id)
        if not session:
            session_id = self._create_session(meeting_invitation_id)
            session = self.sessions[session_id]
        
        current_step = session.step
        
        # Step 1: Meeting ID received, show greeting
        if current_step == InterviewStep.WAITING_FOR_ID:
            self._update_session(session_id, meeting_invitation_id=message, step=InterviewStep.GREETING)
            return {
                "response": "Selam ben Meetgate Yapay zeka asistanınız Semih, hazırsanız başlayalım mı?",
                "session_id": session_id,
                "step": InterviewStep.GREETING,
                "is_completed": False
            }
        
        # Step 2: After greeting, call Dify API for preparation check
        elif current_step == InterviewStep.GREETING:
            api_result = await self.call_new_dify_api(message, session.meeting_invitation_id)
            
            output_message = ""
            ready_state = False
            
            if isinstance(api_result, dict):
                if "data" in api_result:
                    if "outputs" in api_result["data"]:
                        outputs = api_result["data"]["outputs"]
                        output_message = outputs.get("output", "")
                        ready_state = outputs.get("readyState", False)
                    else:
                        output_message = api_result["data"].get("output", "")
                        ready_state = api_result["data"].get("readyState", False)
                else:
                    output_message = api_result.get("output", "")
                    ready_state = api_result.get("readyState", False)
            
            self._update_session(session_id, step=InterviewStep.PREPARATION_CHECK)
            
            if ready_state:
                # Start interview - get first question
                interview_start = await self.start_interview_with_meeting_id(session.meeting_invitation_id, session_id)
                if interview_start.startswith("Error:"):
                    self._update_session(session_id, is_completed=True)
                    return {
                        "response": interview_start,
                        "session_id": session_id,
                        "step": InterviewStep.INTERVIEW_COMPLETED,
                        "is_completed": True
                    }
                else:
                    response_text = output_message
                    if output_message and interview_start:
                        response_text = f"{output_message}\n\n{interview_start}"
                    elif interview_start:
                        response_text = interview_start
                    
                    return {
                        "response": response_text,
                        "session_id": session_id,
                        "step": InterviewStep.INTERVIEW_STARTED,
                        "is_completed": False
                    }
            else:
                self._update_session(session_id, is_completed=True)
                return {
                    "response": "Hazır olduğunuzda devam edeceğiz.",
                    "session_id": session_id,
                    "step": InterviewStep.INTERVIEW_COMPLETED,
                    "is_completed": True
                }
        
        # Step 3: Interview Q&A flow
        elif current_step == InterviewStep.INTERVIEW_STARTED:
            ai_response, is_next_question = await self.process_user_answer(message, session_id)
            
            response_text = ai_response if ai_response else ""
            
            # Check if should move to next question
            if is_next_question and not session.current_question.isLastQuestion:
                next_question = await self.get_next_question(session_id)
                if next_question:
                    if response_text:
                        response_text = f"{response_text}\n\n{next_question}"
                    else:
                        response_text = next_question
                else:
                    # End interview
                    await self.complete_meeting_invitation(session.meeting_invitation_id)
                    end_text = session.end_text if session.end_text else "Görüşme tamamlandı. Teşekkürler!"
                    self._update_session(session_id, is_completed=True, step=InterviewStep.INTERVIEW_COMPLETED)
                    return {
                        "response": end_text,
                        "session_id": session_id,
                        "step": InterviewStep.INTERVIEW_COMPLETED,
                        "is_completed": True
                    }
            elif session.current_question and session.current_question.isLastQuestion and is_next_question:
                # Last question completed
                await self.complete_meeting_invitation(session.meeting_invitation_id)
                end_text = session.end_text if session.end_text else "Görüşme tamamlandı. Teşekkürler!"
                self._update_session(session_id, is_completed=True, step=InterviewStep.INTERVIEW_COMPLETED)
                return {
                    "response": end_text,
                    "session_id": session_id,
                    "step": InterviewStep.INTERVIEW_COMPLETED,
                    "is_completed": True
                }
            
            return {
                "response": response_text,
                "session_id": session_id,
                "step": InterviewStep.INTERVIEW_STARTED,
                "is_completed": False
            }
        
        # Interview completed
        else:
            return {
                "response": "Görüşme tamamlandı. Teşekkürler!",
                "session_id": session_id,
                "step": InterviewStep.INTERVIEW_COMPLETED,
                "is_completed": True
            }
    
    async def get_meeting_by_meeting_invitation_id(self, meeting_invitation_id: str) -> Dict[str, Any]:
        """Get meeting details by Meeting Invitation ID"""
        headers = {"Content-Type": "application/json"}
        params = {"meetingInvitationId": meeting_invitation_id}
        
        full_url = f"{settings.meet_api_base_url}{settings.get_meeting_endpoint}"
        
        try:
            response = requests.get(
                full_url,
                headers=headers,
                params=params,
                timeout=30
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                return {"status": False, "error": f"API error: {response.status_code} - {response.text}"}
        except Exception as e:
            return {"status": False, "error": f"Meeting fetch error: {str(e)}"}
    
    async def fetch_meeting_question_by_meeting_invitation_id(self, meeting_invitation_id: str) -> Dict[str, Any]:
        """Fetch question by Meeting Invitation ID"""
        headers = {"Content-Type": "application/json"}
        params = {"meetingInvitationId": meeting_invitation_id}
        
        full_url = f"{settings.meet_api_base_url}{settings.meeting_question_endpoint}"
        
        try:
            response = requests.get(
                full_url,
                headers=headers,
                params=params,
                timeout=30
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                return {"status": False, "error": f"API error: {response.status_code} - {response.text}"}
        except Exception as e:
            return {"status": False, "error": f"Question fetch error: {str(e)}"}
    
    async def create_meeting_log(self, meeting_invitation_id: str, value: str, question_id: str, is_chatbot: bool) -> Dict[str, Any]:
        """Create meeting log"""
        headers = {"Content-Type": "application/json"}
        payload = {
            "meetingInvitationId": meeting_invitation_id,
            "value": value,
            "meetingQuestionId": question_id,
            "isChatbot": is_chatbot
        }
        
        try:
            response = requests.post(
                f"{settings.meet_api_base_url}{settings.meeting_log_endpoint}",
                headers=headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                return {"status": True, "data": response.json()}
            else:
                return {"status": False, "error": f"Log creation error: {response.status_code}"}
        except Exception as e:
            return {"status": False, "error": f"Log creation error: {str(e)}"}
    
    async def create_meeting_record(self, meeting_invitation_id: str, answer: str, question_id: str, 
                                  is_question_passed: bool, is_next_question: bool) -> Dict[str, Any]:
        """Create meeting record"""
        headers = {"Content-Type": "application/json"}
        payload = {
            "meetingInvitationId": meeting_invitation_id,
            "givenAnswer": answer,
            "meetingQuestionId": question_id,
            "isQuestionPassed": is_question_passed,
            "isNextQuestion": is_next_question
        }
        
        try:
            response = requests.post(
                f"{settings.meet_api_base_url}{settings.meeting_record_endpoint}",
                headers=headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                return {"status": True, "data": response.json()}
            else:
                return {"status": False, "error": f"Record creation error: {response.status_code}"}
        except Exception as e:
            return {"status": False, "error": f"Record creation error: {str(e)}"}
    
    async def call_dify_answer_summary(self, language: str, answer: str, question: str, 
                                     meeting_invitation_id: str, conversation_history: str = "", 
                                     type_of_meeting: str = "") -> Dict[str, Any]:
        """Call Dify Answer Summary API"""
        headers = {"Content-Type": "application/json"}
        payload = {
            "Language": language,
            "Answer": answer,
            "Question": question,
            "ConversationHistory": conversation_history,
            "TypeOfMeeting": type_of_meeting,
            "MeetingInvitationId": meeting_invitation_id
        }
        
        try:
            response = requests.post(
                f"{settings.meet_api_base_url}{settings.dify_answer_summary_endpoint}",
                headers=headers,
                json=payload,
                timeout=60
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                return {"error": f"Dify Answer Summary error: {response.status_code} - {response.text}"}
        except Exception as e:
            return {"error": f"Dify Answer Summary error: {str(e)}"}
    
    async def call_new_dify_api(self, user_message: str, meeting_invitation_id: str) -> Dict[str, Any]:
        """Call new Dify API endpoint after greeting"""
        meeting_response = await self.get_meeting_by_meeting_invitation_id(meeting_invitation_id)
        
        user_information = ""
        if meeting_response.get("status") and meeting_response.get("data"):
            meeting_data = meeting_response["data"]
            candidate_name = meeting_data.get("candidateName", "")
            candidate_surname = meeting_data.get("candidateSurname", "")
            user_information = f"{candidate_name} {candidate_surname}".strip()
        
        headers = {
            "Authorization": f"Bearer {settings.preparation_key}",
            "Content-Type": "application/json",
        }
        
        payload = {
            "inputs": {
                "userInput": user_message,
                "userInformation": user_information
            },
            "response_mode": "streaming",
            "user": "chatbot"
        }
        
        try:
            response = requests.post(settings.dify_api_url, headers=headers, json=payload, timeout=60)
            
            if response.status_code == 200:
                response_text = response.text.strip()
                if not response_text:
                    return "Empty response received from API"
                
                lines = response_text.split('\n')
                final_data = None
                for line in lines:
                    if line.startswith('data: '):
                        try:
                            data = json.loads(line[6:])
                            if 'event' in data and data['event'] == 'workflow_finished':
                                final_data = data
                            elif 'data' in data:
                                final_data = data
                            elif 'output' in data or 'readyState' in data:
                                final_data = data
                        except json.JSONDecodeError:
                            continue
                
                if final_data:
                    return final_data
                
                try:
                    return response.json()
                except json.JSONDecodeError:
                    return f"API response could not be parsed: {response_text[:200]}"
            else:
                return f"New Dify API error: {response.status_code} - {response.text}"
        except Exception as e:
            return f"Error calling new Dify API: {str(e)}"
    
    async def start_interview_with_meeting_id(self, meeting_invitation_id: str, session_id: str) -> str:
        """Start interview with Meeting ID using welcomingText from API"""
        session = self.sessions.get(session_id)
        welcoming_text = session.welcoming_text if session else ""
        
        question_response = await self.fetch_meeting_question_by_meeting_invitation_id(meeting_invitation_id)
        
        if question_response.get("status") and question_response.get("data"):
            question_data = question_response["data"]
            question = MeetingQuestion(**question_data)
            
            self._update_session(
                session_id,
                current_question=question,
                step=InterviewStep.INTERVIEW_STARTED
            )
            
            # Log welcoming message if exists
            if welcoming_text:
                await self.create_meeting_log(
                    meeting_invitation_id,
                    welcoming_text,
                    question.id,
                    True
                )
            
            # Log chatbot question
            await self.create_meeting_log(
                meeting_invitation_id,
                question.title,
                question.id,
                True
            )
            
            # Return welcoming text + question or just question
            if welcoming_text:
                return f"{welcoming_text}\n\n{question.title}"
            else:
                return question.title
        else:
            error_msg = question_response.get("error", "Could not fetch question")
            return f"Error: {error_msg}"
    
    async def process_user_answer(self, user_answer: str, session_id: str) -> tuple[str, bool]:
        """Process user answer"""
        session = self.sessions.get(session_id)
        if not session or not session.current_question:
            return "Session error", False
        
        meeting_invitation_id = session.meeting_invitation_id
        current_question = session.current_question
        
        # Log user answer
        await self.create_meeting_log(
            meeting_invitation_id,
            user_answer,
            current_question.id,
            False
        )
        
        # Analyze answer with Dify AI
        summary_response = await self.call_dify_answer_summary(
            language="tr",
            answer=user_answer,
            question=current_question.title,
            meeting_invitation_id=meeting_invitation_id
        )
        
        # Get AI response and isNext flag
        ai_response = ""
        is_next_question = False
        
        if "data" in summary_response:
            ai_response = summary_response["data"].get("answer", "")
            is_next_question = summary_response["data"].get("isNextQuestion", False)
        elif "error" not in summary_response:
            ai_response = summary_response.get("answer", "")
            is_next_question = summary_response.get("isNextQuestion", False)
        
        # Create meeting record
        await self.create_meeting_record(
            meeting_invitation_id,
            user_answer,
            current_question.id,
            False,
            is_next_question
        )
        
        return ai_response, is_next_question
    
    async def get_next_question(self, session_id: str) -> Optional[str]:
        """Get next question"""
        session = self.sessions.get(session_id)
        if not session:
            return None
        
        meeting_invitation_id = session.meeting_invitation_id
        question_response = await self.fetch_meeting_question_by_meeting_invitation_id(meeting_invitation_id)
        
        if question_response.get("status") and question_response.get("data"):
            question_data = question_response["data"]
            question = MeetingQuestion(**question_data)
            
            self._update_session(session_id, current_question=question)
            
            # Log chatbot question
            await self.create_meeting_log(
                meeting_invitation_id,
                question.title,
                question.id,
                True
            )
            
            return question.title
        else:
            return None
    
    async def complete_meeting_invitation(self, meeting_invitation_id: str) -> Dict[str, Any]:
        """Complete meeting invitation and send for analysis"""
        headers = {"Content-Type": "application/json"}
        params = {"meetingInvitationId": meeting_invitation_id}
        
        full_url = f"{settings.meet_api_base_url}{settings.complete_meeting_endpoint}"
        
        try:
            response = requests.get(
                full_url,
                headers=headers,
                params=params,
                timeout=30
            )
            
            if response.status_code == 200:
                return {"status": True, "data": response.json()}
            else:
                return {"status": False, "error": f"Complete meeting error: {response.status_code}"}
        except Exception as e:
            return {"status": False, "error": f"Complete meeting error: {str(e)}"}