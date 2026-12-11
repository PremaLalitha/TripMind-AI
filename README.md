# AI Travel Sidekick

An experience-based personalized travel planning assistant built with FastAPI, SQLite, LangGraph, and local Llama models via Ollama.

## Current Status
- **Phase 1:** Environment setup and project folder creation (Complete)
- **Phase 2:** Backend setup using FastAPI (Complete)
- **Phase 3:** SQLite database and table creation (Complete)
- **Phase 4:** Authentication and user profiles (Complete)
- **Phase 5:** Frontend dashboard and navigation (Complete)
- **Phase 6:** Llama and Ollama integration (Complete)
- **Phase 7:** Travel assistant conversation workflow (Complete)
- **Phase 8:** Itinerary generation and management (Complete)
- **Phase 9:** Feedback collection (Complete)
- **Phase 10:** Persistent travel memory (Complete)
- **Phase 11:** Adaptive second-trip recommendations (Complete)

## Running the Application
```powershell
ollama serve
.\.venv\Scripts\Activate.ps1
uvicorn backend.main:app --reload
```
Open `http://127.0.0.1:8000/` in your browser for the Web UI, or `http://127.0.0.1:8000/docs` for Swagger API docs.

## Running Tests
```powershell
.\.venv\Scripts\Activate.ps1
pytest -v
```
