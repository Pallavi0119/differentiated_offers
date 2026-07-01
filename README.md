# Differentiated Offers AI Platform

An agentic AI platform built to discover, validate, and score agronomic commercial concepts against a validated Needs Bank and competitor Offer Bank. 

The application utilizes a multi-agent orchestration pattern (compiled using LangGraph) to sequence discovery and validation stages, ensuring deterministic scoring rules and compliance gates are enforced alongside generative AI.

## Technology Stack
- **Backend**: FastAPI (Python)
- **Agent Orchestration**: LangGraph (StateGraph flow coordinator)
- **LLM Engine**: Ollama (Local Llama 3)
- **Database**: PostgreSQL (SQLAlchemy ORM)
- **Infrastructure Emulation**: Docker Compose & LocalStack (S3 config syncing)
- **Frontend**: Single Page Web Dashboard (Glassmorphic dark UI)

---

## Getting Started

### 1. Spin up Infrastructure Services
Start the PostgreSQL database and LocalStack S3 emulator containers:
```bash
docker-compose up -d
```

### 2. Seed Database
Load the Needs Bank and Offer Bank database tables with preset agronomic needs and competitor offerings:
```bash
venv\Scripts\python -m app.seed_data
```

### 3. Setup Local LLM (Ollama)
Ensure the local Ollama daemon is running, and pull the required Llama 3 model:
```bash
ollama serve
ollama pull llama3
```

### 4. Start the FastAPI Web Server
Run the application startup script:
```bash
venv\Scripts\python run_web.py
```

### 5. Access the Web Cockpit
Open your browser and navigate to:
[http://localhost:8000](http://localhost:8000)

---

## System Flow & Architecture

The application implements a decoupled, configuration-driven multi-agent workflow:

1. **Discovery Stage**: Analyzes user concepts, queries validated grower pain points matching the crop and country, and uses Ollama to draft a synthesized opportunity statement.
2. **Validation Stage (Rule Engine & LLM)**:
   - Uses **Ollama (Llama 3)** to generate qualitative sub-scores for customer value, defensibility, simplicity, compliance, and scaling potential.
   - Uses a **Deterministic Rule Engine** in Python to verify database overlap (using Jaccard similarity), check European sustainability compliance rules, and route the concept to its final gate verdict (`PASS`, `KILL`, `BORDERLINE`, or `ESCALATE`).
