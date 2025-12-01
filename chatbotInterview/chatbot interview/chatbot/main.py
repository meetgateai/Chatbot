from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from models.schemas import InterviewChatRequest, InterviewChatResponse, MeetingIdRequest
from services.interview_service import InterviewService
from config.settings import settings

# Lifespan context manager
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    app.state.interview_service = InterviewService()
    yield
    # Shutdown - cleanup if needed
    pass

# Create FastAPI app
app = FastAPI(
    title="Meetgate Interview Chatbot",
    description="Interview chatbot API",
    version="1.0.0",
    lifespan=lifespan
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "https://admin.meetgate.ai"
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)

# Static files
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
async def root():
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/static/index.html")

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

@app.post("/start-interview", response_model=InterviewChatResponse)
async def start_interview(request: MeetingIdRequest):
    """
    Start interview with meeting invitation ID
    """
    try:
        interview_service: InterviewService = app.state.interview_service
        
        result = await interview_service.start_interview(request.meeting_invitation_id)
        
        return InterviewChatResponse(**result)
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid request: {str(e)}")
    except ConnectionError as e:
        raise HTTPException(status_code=503, detail=f"Service unavailable: {str(e)}")
    except TimeoutError as e:
        raise HTTPException(status_code=504, detail=f"Request timeout: {str(e)}")
    except Exception as e:
        print(f"Unexpected error in start-interview endpoint: {e}")
        raise HTTPException(status_code=500, detail="Internal server error occurred")

@app.post("/chat", response_model=InterviewChatResponse)
async def chat(request: InterviewChatRequest):
    """
    Chat with interview bot
    """
    try:
        interview_service: InterviewService = app.state.interview_service
        
        result = await interview_service.process_message(
            meeting_invitation_id=request.meeting_invitation_id,
            message=request.message,
            session_id=request.session_id,
            step=request.step
        )
        
        return InterviewChatResponse(**result)
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid request: {str(e)}")
    except ConnectionError as e:
        raise HTTPException(status_code=503, detail=f"Service unavailable: {str(e)}")
    except TimeoutError as e:
        raise HTTPException(status_code=504, detail=f"Request timeout: {str(e)}")
    except Exception as e:
        print(f"Unexpected error in chat endpoint: {e}")
        raise HTTPException(status_code=500, detail="Internal server error occurred")

@app.get("/session/{session_id}")
async def get_session_state(session_id: str):
    """Get session state"""
    interview_service: InterviewService = app.state.interview_service
    session_state = interview_service.get_session_state(session_id)
    
    if not session_state:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return session_state

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=True
    )