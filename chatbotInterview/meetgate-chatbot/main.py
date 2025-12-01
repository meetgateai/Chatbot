from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from models.schemas import ChatRequest, ChatResponse
from services.vanna_service import VannaChatbotService
from config.settings import settings

# Lifespan context manager
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    app.state.chatbot = VannaChatbotService()
    yield
    # Shutdown
    await app.state.chatbot.meetgate_api.close()

# Create FastAPI app
app = FastAPI(
    title="Meetgate AI Chatbot",
    description="Görüşme analiz chatbot API",
    version="1.0.0",
    lifespan=lifespan
)

# CORS - Production güvenlik ayarları
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "https://admin.meetgate.ai"  # Meetgate admin paneli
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

@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Chatbot ile konuş
    
    Örnek istek:
    {
        "meeting_id": "09ab650a-f529-4f76-87f9-e2368dc88e6f",
        "message": "En yüksek puanlı 5 aday kimdir?",
        "conversation_id": null
    }
    """
    try:
        chatbot: VannaChatbotService = app.state.chatbot
        
        result = await chatbot.chat(
            meeting_id=request.meeting_id,
            message=request.message,
            conversation_id=request.conversation_id
        )
        
        return ChatResponse(**result)
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid request: {str(e)}")
    except ConnectionError as e:
        raise HTTPException(status_code=503, detail=f"Service unavailable: {str(e)}")
    except TimeoutError as e:
        raise HTTPException(status_code=504, detail=f"Request timeout: {str(e)}")
    except Exception as e:
        print(f"Unexpected error in chat endpoint: {e}")
        raise HTTPException(status_code=500, detail="Internal server error occurred")

@app.get("/context/{conversation_id}")
async def get_conversation_context(conversation_id: str):
    """Konuşma context'ini getir"""
    chatbot: VannaChatbotService = app.state.chatbot
    context = chatbot.context_manager.get_context(conversation_id)
    
    if not context:
        raise HTTPException(status_code=404, detail="Context not found")
    
    return context.model_dump()

@app.get("/test-meetgate/{meeting_id}")
async def test_meetgate_api(meeting_id: str):
    """Meetgate API'yi test et (sadece API bağlantısı)"""
    try:
        chatbot: VannaChatbotService = app.state.chatbot
        candidates = await chatbot.meetgate_api.get_meeting_candidates(meeting_id)
        
        return {
            "status": "success",
            "meeting_id": meeting_id,
            "candidate_count": len(candidates),
            "candidates": [
                {
                    "id": c.id,
                    "name": c.name,
                    "surname": c.surname,
                    "averageScore": c.avarageScore
                } for c in candidates[:5]  # İlk 5 aday
            ]
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Meetgate API Error: {str(e)}")

@app.get("/competencies/{meeting_id}")
async def get_competencies(meeting_id: str):
    """Görüşmedeki yetkinlikleri getir"""
    try:
        chatbot: VannaChatbotService = app.state.chatbot
        
        # İlk adayı al ve onun yetkinliklerini çek
        candidates = await chatbot.meetgate_api.get_meeting_candidates(meeting_id)
        if not candidates:
            return {"competencies": []}
        
        # İlk adayın yetkinliklerini al
        characteristics = await chatbot.meetgate_api.get_candidate_characteristics(candidates[0].id)
        
        # Yetkinlik isimlerini çıkar
        competencies = []
        if "data" in characteristics and "meetingInvitationCharacteristicFeatureItemList" in characteristics["data"]:
            for item in characteristics["data"]["meetingInvitationCharacteristicFeatureItemList"]:
                competencies.append({
                    "name": item["name"],
                    "description": item.get("description", "")
                })
        
        return {"competencies": competencies}
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching competencies: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=True
    )