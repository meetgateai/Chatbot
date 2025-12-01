# Meetgate Interview Chatbot

AI-powered interview chatbot system built with FastAPI and modern web technologies.

## 🚀 Features

- **AI-Powered Interviews**: Intelligent conversation flow using Dify AI
- **Session Management**: Persistent chat sessions with history tracking
- **Real-time Communication**: Async API endpoints for smooth user experience
- **Modern UI**: Responsive web interface with chat history sidebar
- **RESTful API**: Clean and well-documented API endpoints

## 📋 Prerequisites

- Python 3.9+
- pip (Python package manager)

## 🛠️ Installation

1. **Clone the repository**
```bash
cd "chatbot interview/chatbot"
```

2. **Install dependencies**
```bash
pip install -r requirements.txt
```

3. **Configure environment variables**

Create or verify `.env` file with the following variables:

```env
# Dify API Configuration
DIFY_API_KEY=your_dify_api_key
DIFY_API_URL=https://dify.meetgate.ai/v1/workflows/run
PREPARATION_KEY=your_preparation_key

# Meetgate API Configuration
API_BASE_URL=https://meet.api.meetgate.ai/api
MEET_API_BASE_URL=https://meet.api.meetgate.ai/api

# API Endpoints
MEETING_QUESTION_ENDPOINT=/MeetingQuestion/GetMeetingQuestionByMeetingInvitationId
DIFY_ANSWER_SUMMARY_ENDPOINT=/Dify/AnswerSummary
MEETING_RECORD_ENDPOINT=/MeetingRecord/CreateMeetingRecord
MEETING_LOG_ENDPOINT=/MeetingLog/CreateMeetingLog
GET_MEETING_ENDPOINT=/Meeting/GetMeetingByMeetingInvitationId
COMPLETE_MEETING_ENDPOINT=/MeetingInvitation/CompleteMeetingInvitation

# Server Configuration
HOST=0.0.0.0
PORT=8002
```

## 🚀 Running the Application

**Start the FastAPI server:**
```bash
python main.py
```

The application will be available at:
- **Web Interface**: http://localhost:8002
- **API Documentation**: http://localhost:8002/docs
- **Health Check**: http://localhost:8002/health

## 📁 Project Structure

```
chatbot/
├── main.py                      # FastAPI application entry point
├── requirements.txt             # Python dependencies
├── .env                         # Environment variables
├── config/
│   ├── __init__.py
│   └── settings.py             # Application settings
├── models/
│   ├── __init__.py
│   └── schemas.py              # Pydantic models
├── services/
│   ├── __init__.py
│   └── interview_service.py   # Business logic
└── static/
    ├── index.html              # Web interface
    └── logo.svg                # Application logo
```

## 🔌 API Endpoints

### Start Interview
```http
POST /start-interview
Content-Type: application/json

{
  "meeting_invitation_id": "uuid-string"
}
```

### Chat
```http
POST /chat
Content-Type: application/json

{
  "meeting_invitation_id": "uuid-string",
  "message": "user message",
  "session_id": "session-uuid",
  "step": "interview_started"
}
```

### Get Session State
```http
GET /session/{session_id}
```

### Health Check
```http
GET /health
```

## 🔄 Interview Flow

1. **Meeting ID Input**: User provides meeting invitation ID
2. **Greeting**: System welcomes the user
3. **Preparation Check**: AI validates user readiness via Dify API
4. **Interview Start**: First question is presented
5. **Q&A Loop**: 
   - User answers questions
   - AI analyzes responses
   - System logs interactions
   - Next question is presented
6. **Completion**: Interview is finalized and sent for analysis

## 🎯 Interview Steps

- `waiting_for_id`: Waiting for meeting invitation ID
- `greeting`: Initial greeting phase
- `preparation_check`: Checking user readiness
- `interview_started`: Active interview session
- `interview_completed`: Interview finished

## 🛡️ Error Handling

The application includes comprehensive error handling:
- **400**: Invalid request parameters
- **404**: Session not found
- **503**: External service unavailable
- **504**: Request timeout

## 🔧 Configuration

All configuration is managed through environment variables in `.env` file:
- API keys and endpoints
- Server host and port
- External service URLs

## 📝 Development

### Adding New Features

1. **Models**: Add new Pydantic schemas in `models/schemas.py`
2. **Services**: Implement business logic in `services/interview_service.py`
3. **Endpoints**: Add new routes in `main.py`

### Code Style

- Follow PEP 8 guidelines
- Use type hints
- Write descriptive docstrings
- Keep functions focused and small

## 🤝 Integration

The chatbot integrates with:
- **Dify AI**: For intelligent conversation and readiness checks
- **Meetgate API**: For meeting management and logging
- **Browser Storage**: For client-side session persistence

## 📊 Session Management

- Sessions are stored in-memory on the server
- Client-side history is persisted in localStorage
- Sessions include conversation history and current state
- Automatic cleanup of old sessions (24 hours)

## 🔐 Security

- API keys stored in environment variables
- CORS configured for specific origins
- Input validation using Pydantic models
- Timeout protection on external API calls

## 📄 License

Proprietary - Meetgate AI

## 👥 Support

For support and questions, contact the development team.

---

**Built with ❤️ using FastAPI**