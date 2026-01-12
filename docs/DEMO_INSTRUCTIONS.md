# 🎯 A2A Memory Layer Demo Instructions
**Real-World Agent Collaboration with Ollama phi4-mini & 128k Context**

## 🚀 System Overview
This demo showcases a production-ready Agent-to-Agent (A2A) Memory Layer system featuring:
- **LLM Integration**: Ollama phi4-mini with 128k context window
- **Real Agent Collaboration**: Multi-agent task distribution and coordination
- **Shared Memory System**: Cross-agent memory synchronization via A2A protocol
- **Session Management**: Context-aware conversation handling with smart compaction

## 🛠️ Prerequisites & Setup

### 1. Ollama phi4-mini Installation
```bash
# Install Ollama (if not already installed)
curl -fsSL https://ollama.ai/install.sh | sh

# Pull phi4-mini model with 128k context
ollama pull phi4-mini

# Verify model is available and start ollama service
ollama list
ollama serve  # Run in background if not auto-started
```

### 2. System Startup

**Terminal 1 - Backend (with Ollama integration):**
```bash
cd backend
source venv/bin/activate  # Activate Python virtual environment
python3 api.py            # Starts on http://localhost:5001
```

**Terminal 2 - Frontend (Next.js with resizable layout):**
```bash
cd frontend
npm run dev               # Starts on http://localhost:3000
```

## 🎮 Real-World Demo Scenario: Customer Order Issue

### Core Scenario
**Task**: "Customer is reporting that their recent order hasn't arrived and they're asking for a refund. They previously mentioned preferring email communication and are a premium member."

### Agent Roles & Capabilities
1. **Alex (Coordination Agent)**:
   - Primary task coordinator and distributor
   - Manages A2A communication protocol
   - Ensures premium customer service standards
   - Access to shared memory and session management

2. **Sam (Order Management Agent)**:
   - Handles order history and customer account analysis
   - Processes refund eligibility assessments
   - Maintains order database memories
   - Specialized in e-commerce workflows

3. **Jordan (Technical Support Agent)**:
   - Provides system status checks and technical resolution
   - Maintains technical knowledge base
   - Handles backend system integrations
   - Troubleshooting and diagnostics expertise

### Step-by-Step Demo Execution

#### Step 1: Access the Enhanced Agents Interface
1. Navigate to http://localhost:3000/agents
2. **New Feature**: Resizable layout with drag-to-resize panels
   - Left panel: Agent selection and memory overview
   - Right panel: Chat interface and session details
   - Drag the divider between panels to resize

#### Step 2: Prepare Shared Memory Context
Before starting the task, the system ingests these shared memories:

**Customer Profile Memory**:
```json
{
  "type": "entity",
  "content": "Premium customer - Email preference, Account: CUST001, Active status",
  "confidence": 0.95,
  "scope": "shared"
}
```

**Order Resolution Workflow**:
```json
{
  "type": "procedural",
  "content": "Order issue resolution: Check status → Review tracking → Assess refund → Process resolution",
  "confidence": 0.98,
  "scope": "shared"
}
```

**Premium Customer Policy**:
```json
{
  "type": "declarative",
  "content": "Premium members: 48h expedited refunds, mandatory email notifications",
  "confidence": 0.99,
  "scope": "shared"
}
```

#### Step 3: Initiate Task with Alex (Coordination Agent)
1. **Select Alex** from the left agent panel
2. **Send the customer order task**:
   ```
   Customer is reporting that their recent order hasn't arrived and they're asking for a refund. They previously mentioned preferring email communication and are a premium member.
   ```

#### Step 4: Observe Real-Time Agent Collaboration
Watch the A2A protocol in action:

1. **Alex Analysis**:
   - Receives task and analyzes requirements
   - Identifies need for order specialist (Sam) and technical support (Jordan)
   - Initiates A2A coordination protocol

2. **Task Distribution**:
   - Alex sends order analysis request to Sam
   - Alex sends system check request to Jordan
   - Shared memory context automatically distributed

3. **Collaborative Problem-Solving**:
   - Sam accesses customer order history via shared memory
   - Jordan performs technical system diagnostics
   - All agents contribute specialized knowledge to solution

#### Step 5: Monitor Communication via Logs Page
1. **Switch to Logs**: http://localhost:3000/logs
2. **Real-time A2A Communication**:
   - Filter by agent: See individual agent activities
   - Filter by session: Track the customer order session
   - Filter by message type: A2A protocol messages, memory updates, LLM responses

3. **Memory Synchronization Events**:
   - Watch shared memories being updated in real-time
   - Observe cross-agent memory access patterns
   - Track session context sharing between agents

#### Step 6: Verify Shared Memory Evolution
Return to the Agents page and check:
1. **New Episodic Memory**: Customer interaction recorded
2. **Updated Entity Memory**: Customer profile enriched with new interaction data
3. **Enhanced Procedural Memory**: Order resolution workflow refined based on premium customer case

### Expected Collaboration Flow

#### Alex's Coordination Response:
```
"I'll coordinate our team to handle this premium customer issue. Based on our shared memory, this customer prefers email communication and requires expedited service. Let me gather our order specialist Sam and technical expert Jordan to provide comprehensive assistance."
```

#### Sam's Order Analysis:
```
"From an order management perspective, I'll review the customer's purchase history and premium account status. I can see they're eligible for expedited refunds within 48 hours. I'm checking their order status and delivery tracking now."
```

#### Jordan's Technical Assessment:
```
"I'll perform technical system checks to ensure all customer-facing services are functioning properly. I'm also verifying our email notification systems are operational for the required premium customer communications."
```

#### Final Coordinated Response:
```
"Thank you for contacting us. Our team has collaborated to provide comprehensive assistance. Based on our analysis: [Sam's order findings] + [Jordan's technical verification] + [Premium customer protocol adherence]. We're processing your expedited refund and will send email confirmation within 24 hours."
```

## 🧪 Testing Features

### Memory Types
- **EXPLICIT**: Direct commands like "remember that..."
- **IMPLICIT**: Inferred preferences like "I prefer..."

### Memory Scopes
- **SHARED**: Default for most memories
- **GLOBAL**: System-wide announcements
- **PRIVATE**: Agent-specific (future feature)

### Compaction Strategies
- **Token-based**: Removes old content when context is full
- **Sliding window**: Keeps last N conversation turns
- **Summarization**: Replaces old content with summaries

## 🔍 Behind the Scenes

### Backend API Endpoints
While using the demo, you can also test the API directly:

```bash
# Send a message
curl -X POST http://localhost:5000/api/agents/concierge/messages \
  -H "Content-Type: application/json" \
  -d '{"content": "Remember that I prefer email"}'

# Search memories
curl -X POST http://localhost:5000/api/agents/concierge/memories/search \
  -H "Content-Type: application/json" \
  -d '{"query": "email", "top_k": 3}'

# Get system status
curl http://localhost:5000/api/status
```

### Frontend Features
- **Real-time Updates**: Memory and session data refresh automatically
- **Error Handling**: Network errors are caught and displayed
- **Responsive Design**: Works on desktop and mobile
- **Activity Logging**: See every operation as it happens

## 🎨 Advanced Demo Scenarios

### Scenario 1: Customer Service Flow
1. **Concierge Agent**: "Remember that customer John prefers email and has order #12345"
2. **Sync to Order Agent**
3. **Order Agent**: "John is asking about his order status"
4. See how the order agent already knows John's preferences!

### Scenario 2: Cross-Team Knowledge Sharing
1. **Support Agent**: "Note that the wifi issue is fixed by router restart"
2. **Sync to all agents**
3. Any agent can now help users with wifi issues

### Scenario 3: Session Management
1. Have a long conversation with any agent
2. Watch token count increase
3. Use "Compact" to see session optimization
4. Continue conversation with compressed history

## 🚀 What You're Seeing

This demo showcases:

✅ **Real Memory Extraction** from natural language
✅ **Semantic Memory Search** with confidence scoring
✅ **Cross-Agent Knowledge Sharing** via A2A protocol
✅ **Session Management** with automatic compaction
✅ **REST API Integration** between frontend and backend
✅ **Real-time Memory Synchronization** across multiple agents

## 🎯 Key Takeaways

1. **Automatic Memory Extraction**: The system identifies and stores important information without explicit commands
2. **Cross-Agent Collaboration**: Agents can share knowledge seamlessly
3. **Efficient Context Management**: Sessions are automatically compacted to fit LLM context windows
4. **Production-Ready Architecture**: Clean separation between memory layer, API, and UI

## 🔧 API Endpoints for Demo Testing

### Multi-Agent Collaboration
```bash
# Trigger the customer order collaboration scenario
curl -X POST http://localhost:5001/api/agents/collaborate \
  -H "Content-Type: application/json" \
  -d '{"task": "Customer is reporting that their recent order hasn'\''t arrived and they'\''re asking for a refund. They previously mentioned preferring email communication and are a premium member."}'

# Monitor real-time agent logs
curl http://localhost:5001/api/logs?limit=50&type=collaboration

# Check active sessions
curl http://localhost:5001/api/sessions
```

### Memory Ingestion for Demo
```bash
# Pre-load customer profile memory
curl -X POST http://localhost:5001/api/memory/ingest \
  -H "Content-Type: application/json" \
  -d '{
    "type": "entity",
    "content": "Premium customer CUST001: Email communication preference, expedited service eligibility, active account status",
    "metadata": {"customer_id": "CUST001", "tier": "premium", "contact_pref": "email"},
    "scope": "shared"
  }'

# Load order resolution workflow
curl -X POST http://localhost:5001/api/memory/ingest \
  -H "Content-Type: application/json" \
  -d '{
    "type": "procedural",
    "content": "Order refund workflow for premium customers: 1) Verify order status 2) Check delivery tracking 3) Assess refund eligibility 4) Process expedited refund 5) Send email confirmation",
    "metadata": {"workflow": "premium_refund", "steps": 5, "sla": "48h"},
    "scope": "shared"
  }'
```

## 🚀 Production Features Demonstrated

✅ **Real Ollama phi4-mini Integration**: Live LLM responses with 128k context
✅ **Multi-Agent Orchestration**: Alex coordinates Sam and Jordan dynamically
✅ **Shared Memory Architecture**: Cross-agent knowledge synchronization
✅ **Context-Aware Processing**: Memory-augmented generation for all agents
✅ **Session Management**: Intelligent conversation context handling
✅ **A2A Protocol**: Real-time inter-agent communication
✅ **Resizable Interface**: Drag-to-resize UI panels
✅ **Live Monitoring**: Real-time logs and session tracking

🎉 **Ready to test the future of AI agent collaboration!** 🧠✨