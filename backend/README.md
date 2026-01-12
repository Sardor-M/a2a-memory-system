# A2A Memory Layer - Backend

Python backend implementation of the A2A Memory Layer based on Google's Context Engineering whitepaper.

## Features

- **Memory Management**: Store and retrieve declarative/procedural memories with semantic search
- **Session Management**: Handle conversation sessions with automatic compaction
- **A2A Integration**: Agent-to-Agent protocol support for cross-agent memory sharing
- **REST API**: Flask-based API for frontend integration

## Quick Start

### 1. Set Up Virtual Environment (Recommended)

```bash
cd backend
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install Flask Flask-CORS
```

Alternatively, install system-wide (if allowed):
```bash
pip install -r requirements.txt
```

### 2. Run the Demo

```bash
python demo.py
```

This runs a comprehensive demonstration of all memory layer features.

### 3. Start the API Server

```bash
python api.py
```

The API server starts on `http://localhost:5000` and provides endpoints for:
- Agent memory management
- Session handling
- Cross-agent memory synchronization
- Real-time memory extraction

## API Endpoints

### Core Endpoints

- `GET /api/health` - Health check
- `GET /api/agents` - List all agents
- `GET /api/status` - System status

### Agent Operations

- `GET /api/agents/{agent_id}/memories` - Get agent memories
- `GET /api/agents/{agent_id}/sessions` - Get agent sessions
- `POST /api/agents/{agent_id}/messages` - Send message to agent
- `POST /api/agents/{agent_id}/memories/search` - Search memories

### Memory Synchronization

- `POST /api/memory/sync` - Sync memories between agents
- `POST /api/memory/broadcast` - Broadcast memory to all agents

### Session Management

- `GET /api/agents/{agent_id}/sessions/{session_id}/events` - Get session events
- `POST /api/agents/{agent_id}/sessions/{session_id}/compact` - Compact session

## Architecture

```
backend/
├── src/                          # Core library code
│   ├── models.py                 # Data structures
│   ├── memory_manager.py         # Memory operations
│   ├── session_manager.py        # Session handling
│   ├── a2a_integration.py        # A2A protocol
│   ├── vector_store.py           # Semantic search
│   └── __init__.py              # Package exports
├── demo.py                      # Comprehensive demo
├── api.py                       # REST API server
└── requirements.txt             # Dependencies
```

## Usage Examples

### Send a Message

```bash
curl -X POST http://localhost:5000/api/agents/concierge/messages \
  -H "Content-Type: application/json" \
  -d '{"content": "Remember that I prefer email communication"}'
```

### Search Memories

```bash
curl -X POST http://localhost:5000/api/agents/concierge/memories/search \
  -H "Content-Type: application/json" \
  -d '{"query": "email preference", "top_k": 3}'
```

### Sync Memories Between Agents

```bash
curl -X POST http://localhost:5000/api/memory/sync \
  -H "Content-Type: application/json" \
  -d '{"source_agent": "concierge", "target_agent": "order"}'
```

## Key Components

### Memory Types
- **Declarative**: Facts and events (semantic, entity, episodic)
- **Procedural**: Skills and workflows

### Session Compaction
- **Sliding Window**: Keep last N turns
- **Token-Based**: Truncate to fit context budget
- **Summarization**: Replace old content with summaries

### A2A Protocol
- Cross-agent memory sharing
- Task-based communication
- Context assembly for LLM prompts

## Production Notes

This is a reference implementation. For production:

1. Replace `SimpleEmbedder` with real embedding models (OpenAI, SentenceTransformers)
2. Replace `SemanticMemoryStore` with vector databases (Pinecone, Weaviate)
3. Add authentication and encryption
4. Implement distributed storage
5. Add comprehensive error handling and logging