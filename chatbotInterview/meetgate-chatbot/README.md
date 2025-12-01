# Meetgate AI Chatbot

AI-powered meeting analysis chatbot using Groq LLM and Redis for context management.

## 🏗️ Architecture

```
FastAPI Backend → Groq LLM → Meetgate API
                ↓
            Redis Cache (Context Management)
```

## 🛠️ Tech Stack

- **Backend**: FastAPI 0.115+
- **LLM**: Groq (llama models)
- **Cache**: Redis
- **HTTP Client**: httpx (async)
- **Validation**: Pydantic v2

## 📋 Prerequisites

- Python 3.9+
- Redis Server
- Groq API Key
- Meetgate API Access

## 🚀 Installation

```bash
# Install dependencies
pip install -r requirements.txt

# Start Redis (if not running)
redis-server
```

## ⚙️ Configuration

Create `.env` file:

```env
# Groq LLM
GROQ_API_KEY=your_groq_api_key

# Meetgate API
MEETGATE_API_BASE_URL=https://meet.api.meetgate.ai/api
MEETGATE_BEARER_TOKEN=your_bearer_token

# Redis
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0

# Server
HOST=0.0.0.0
PORT=8000
```

## 🏃 Running

```bash
python main.py
```

Server starts at: `http://localhost:8000`

## 📁 Project Structure

```
meetgate-chatbot/
├── main.py                      # FastAPI app & endpoints
├── requirements.txt             # Dependencies
├── .env                         # Environment variables
├── config/
│   └── settings.py             # Pydantic settings
├── models/
│   ├── prompts.py              # LLM system prompts
│   └── schemas.py              # Pydantic models
├── services/
│   ├── context_manager.py      # Redis context management
│   ├── meetgate_api.py         # Meetgate API client
│   └── vanna_service.py        # Main chatbot logic
└── static/
    └── index.html              # Web UI
```

## 🔌 API Endpoints

### POST /chat
Main chat endpoint for candidate analysis queries.

**Request:**
```json
{
  "meeting_id": "uuid",
  "message": "en yüksek puanlı 5 aday kimdir?",
  "conversation_id": "uuid (optional)"
}
```

**Response:**
```json
{
  "response": "formatted answer with links",
  "conversation_id": "uuid",
  "metadata": {
    "function_calls": 2,
    "context_used": true,
    "query_intent": "top_candidates_list"
  }
}
```

### GET /context/{conversation_id}
Retrieve conversation context from Redis.

### GET /test-meetgate/{meeting_id}
Test Meetgate API connectivity.

### GET /competencies/{meeting_id}
Get available competencies for a meeting.

### GET /health
Health check endpoint.

## 🧠 Core Components

### 1. VannaChatbotService
Main service handling:
- Query intent analysis
- Function orchestration
- Response formatting
- Context management

### 2. MeetgateAPIService
Async HTTP client for Meetgate API:
- `get_meeting_candidates()` - Fetch all candidates
- `get_candidate_detail()` - Get Q&A details
- `get_candidate_characteristics()` - Get competency scores
- `get_top_candidates()` - Get ranked candidates
- `compare_candidates_by_characteristic()` - Compare competencies

### 3. ContextManager
Redis-based conversation context:
- 24-hour TTL
- Stores candidate IDs, query history
- Enables context-aware queries

## 🎯 Query Intent Analysis

The system analyzes natural language queries and determines:

1. **Single Candidate Queries**
   - "en yüksek puanlı aday" → Top 1 candidate
   - "X hakkında bilgi" → Specific candidate details

2. **Multiple Candidate Queries**
   - "en yüksek puanlı 5 aday" → Top 5 candidates
   - "tüm adaylar" → All candidates

3. **Competency Comparison**
   - "müşteri odaklılık puanları" → Competency analysis
   - "kim daha iyi iletişim becerisine sahip" → Competency ranking

4. **Q&A Analysis**
   - "hangi sorulara nasıl cevap vermiş" → Interview Q&A details
   - "en zayıf cevabı" → Answer analysis

## 🔄 Data Flow

```
User Query → Intent Analysis → Function Selection → API Calls → Format Response
                                                          ↓
                                                    Update Context
```

## 📊 Response Formatting

All responses include:
- Clickable admin panel links: `https://admin.meetgate.ai/analyse/result/{candidate_id}`
- Structured data with scores
- Markdown formatting
- Contextual suggestions

## 🔐 Security

- Bearer token authentication for Meetgate API
- CORS configured for specific origins
- Environment-based configuration
- No sensitive data in responses

## 🐛 Error Handling

- HTTP exceptions with proper status codes
- Async timeout handling (30s)
- Graceful degradation on API failures
- Detailed error logging

## 📦 Dependencies

```
fastapi==0.115.4
uvicorn[standard]==0.32.0
httpx==0.28.1
redis==5.2.1
groq==0.13.0
pydantic==2.10.4
pydantic-settings==2.7.0
python-dotenv==1.0.1
```

## 🧪 Testing Endpoints

```bash
# Test Meetgate API
curl http://localhost:8000/test-meetgate/{meeting_id}

# Test chat
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"meeting_id":"uuid","message":"en yüksek puanlı aday kimdir?"}'

# Health check
curl http://localhost:8000/health
```

## 🔧 Development

### Adding New Competencies

Edit `models/prompts.py`:
```python
COMPETENCY_MAPPING = {
    "new_keyword": "Official Competency Name",
    # ...
}
```

### Modifying Query Intent

Edit `services/vanna_service.py` → `_analyze_query_intent()`

### Custom Response Formatting

Edit formatting methods in `VannaChatbotService`:
- `_format_candidates_with_links()`
- `_format_competency_analysis_new()`
- `_format_single_candidate_with_details()`

## 📝 Notes

- Redis must be running before starting the app
- Context expires after 24 hours
- Supports Turkish language queries
- Async operations for better performance

---

**Built with FastAPI + Groq + Redis**