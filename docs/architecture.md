# AI Travel Sidekick — System Architecture

## 1. High-Level System Architecture

```mermaid
flowchart TB
    UI["Frontend Web UI (HTML / CSS / JS + Leaflet OSM)"] -->|REST + Bearer JWT| API["FastAPI Backend (backend/main.py)"]

    subgraph Routers["API Routers (backend/routers/)"]
        R1["auth & profile"]
        R2["chat & ai"]
        R3["trips & itineraries"]
        R4["feedback & memories"]
    end

    API --> Routers
    Routers --> Auth["Auth & User Isolation (bcrypt + PyJWT)"]
    Routers --> Domain["Travel Domain Validator (Python Gatekeeper)"]

    Domain -->|Non-Travel Query| Redirect["Polite Travel Redirect (No LLM Call)"]
    Domain -->|Valid Travel Query| LG["LangGraph Travel Workflow (travel_graph.py)"]

    subgraph AI["AI & Tools Layer (backend/ai/)"]
        LG --> Tools["Travel Info Tools (travel_tools.py)"]
        LG --> Itin["Itinerary Generator (itinerary_generator.py)"]
        Itin --> Ollama["Ollama Client (ollama_client.py)"]
        LG --> Ollama
        Ollama --> Llama["Local Llama 3.2 (Ollama localhost:11434)"]
    end

    subgraph Data["Persistence Layer (SQLAlchemy + SQLite)"]
        Mem["Memory Service (memory_service.py)"]
        DB[("SQLite Database (data/travel_sidekick.db)")]
    end

    Routers --> DB
    LG --> Mem
    Mem --> DB
```

## 2. Experience-Based Adaptive Learning Loop

```mermaid
flowchart LR
    T1["Session 1: First Trip (Baseline, No Memories)"] --> C1["Mark Trip Completed"]
    C1 --> FB["Post-Trip Feedback (feedback_service.py)"]
    FB --> Filter["One-Time Filter (Removes Destinations & Dates)"]
    Filter --> Mem["Persistent Travel Memory (travel_memories)"]
    Mem --> T2["Session 2: New Trip Request"]
    T2 --> Recall["LangGraph retrieve_memories Node"]
    Recall -->|User Accepts or Overrides| Itin2["Adapted Llama Itinerary + Rationale"]
```

## 3. Relational Database Schema (8 Tables)

```mermaid
erDiagram
    users ||--o| traveller_profiles : has
    users ||--o{ trips : owns
    users ||--o{ conversations : owns
    users ||--o{ feedback : submits
    users ||--o{ travel_memories : owns
    trips ||--o{ itineraries : has_versions
    trips ||--o{ conversations : links
    trips ||--o{ feedback : receives
    conversations ||--o{ messages : contains
    feedback ||--o{ travel_memories : derives
```
