"""
A2A Memory Layer - A2A Protocol Integration
Integrates the memory layer with the A2A (Agent-to-Agent) protocol.

This module provides:
- A2AMemoryBridge: Connects memory layer to A2A tasks
- SharedMemoryService: HTTP service for cross-agent memory access
- A2A-compatible message formats and schemas
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Dict, Any, Optional
import json
import uuid

from models import (
    Memory, MemoryType, MemorySubtype, MemoryScope, CreationMechanism,
    Session, Event, AgentProfile, RollingSummary
)
from memory_manager import MemoryManager
from session_manager import SessionManager


# === A2A Protocol Data Types ===

@dataclass
class A2AMessage:
    """
    A2A protocol message structure.
    
    Based on the A2A specification for agent-to-agent communication.
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    task_id: str = ""
    role: str = "user"  # user, agent
    parts: List[Dict[str, Any]] = field(default_factory=list)  # Content parts
    timestamp: datetime = field(default_factory=datetime.utcnow)
    
    def add_text_part(self, text: str) -> None:
        """Add a text content part"""
        self.parts.append({
            "type": "text",
            "text": text
        })
    
    def add_data_part(self, data: Dict[str, Any], mime_type: str = "application/json") -> None:
        """Add a data content part"""
        self.parts.append({
            "type": "data",
            "mimeType": mime_type,
            "data": data
        })
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "taskId": self.task_id,
            "role": self.role,
            "parts": self.parts,
            "timestamp": self.timestamp.isoformat(),
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "A2AMessage":
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            task_id=data.get("taskId", ""),
            role=data.get("role", "user"),
            parts=data.get("parts", []),
            timestamp=datetime.fromisoformat(data["timestamp"]) if "timestamp" in data else datetime.utcnow(),
        )


@dataclass 
class A2ATask:
    """
    A2A protocol task structure.
    
    Tasks are the primary unit of work in A2A protocol.
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    status: str = "submitted"  # submitted, working, input_required, completed, failed, canceled
    messages: List[A2AMessage] = field(default_factory=list)
    artifacts: List[Dict[str, Any]] = field(default_factory=list)
    
    # Metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    
    # Agent information
    client_agent_id: str = ""
    remote_agent_id: str = ""
    
    def add_message(self, message: A2AMessage) -> None:
        """Add a message to the task"""
        message.task_id = self.id
        self.messages.append(message)
        self.updated_at = datetime.utcnow()
    
    def add_artifact(self, artifact: Dict[str, Any]) -> None:
        """Add an artifact (output) to the task"""
        self.artifacts.append(artifact)
        self.updated_at = datetime.utcnow()
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "status": self.status,
            "messages": [m.to_dict() for m in self.messages],
            "artifacts": self.artifacts,
            "createdAt": self.created_at.isoformat(),
            "updatedAt": self.updated_at.isoformat(),
            "clientAgentId": self.client_agent_id,
            "remoteAgentId": self.remote_agent_id,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "A2ATask":
        task = cls(
            id=data.get("id", str(uuid.uuid4())),
            status=data.get("status", "submitted"),
            artifacts=data.get("artifacts", []),
            created_at=datetime.fromisoformat(data["createdAt"]) if "createdAt" in data else datetime.utcnow(),
            updated_at=datetime.fromisoformat(data["updatedAt"]) if "updatedAt" in data else datetime.utcnow(),
            client_agent_id=data.get("clientAgentId", ""),
            remote_agent_id=data.get("remoteAgentId", ""),
        )
        task.messages = [A2AMessage.from_dict(m) for m in data.get("messages", [])]
        return task


# === A2A Memory Bridge ===

class A2AMemoryBridge:
    """
    Bridge between A2A protocol and the memory layer.
    
    Handles:
    - Converting A2A tasks/messages to session events
    - Extracting memories from A2A communication
    - Assembling context for A2A responses
    - Syncing memory state between agents
    """
    
    def __init__(
        self,
        memory_manager: MemoryManager,
        session_manager: SessionManager,
        agent_id: str
    ):
        self.memory_manager = memory_manager
        self.session_manager = session_manager
        self.agent_id = agent_id
        
        # Task to session mapping
        self.task_sessions: Dict[str, str] = {}  # task_id -> session_id
    
    # === Task Handling ===
    
    def handle_task(self, task: A2ATask) -> str:
        """
        Handle an incoming A2A task.
        
        Creates a session for the task and processes any messages.
        Returns the session ID.
        """
        # Create or get session for this task
        if task.id in self.task_sessions:
            session_id = self.task_sessions[task.id]
        else:
            # Create new session
            agent_ids = [self.agent_id]
            if task.client_agent_id:
                agent_ids.append(task.client_agent_id)
            if task.remote_agent_id and task.remote_agent_id != self.agent_id:
                agent_ids.append(task.remote_agent_id)
            
            session = self.session_manager.create_session(
                agent_ids=agent_ids,
                task_ids=[task.id]
            )
            self.task_sessions[task.id] = session.id
            session_id = session.id
        
        # Process messages
        for message in task.messages:
            self._process_message(session_id, message)
        
        return session_id
    
    def _process_message(self, session_id: str, message: A2AMessage) -> None:
        """Process an A2A message into the session"""
        # Convert A2A parts to content
        content_parts = []
        for part in message.parts:
            if part.get("type") == "text":
                content_parts.append(part.get("text", ""))
            elif part.get("type") == "data":
                content_parts.append(json.dumps(part.get("data", {})))
        
        content = "\n".join(content_parts)
        
        # Add to session
        self.session_manager.add_event(
            session_id=session_id,
            event_type="message",
            content=content,
            role=message.role,
            agent_id=self.agent_id if message.role == "agent" else "",
            task_id=message.task_id
        )
    
    def create_response_message(
        self,
        task_id: str,
        content: str,
        include_context: bool = True
    ) -> A2AMessage:
        """
        Create a response message for an A2A task.
        
        Optionally includes relevant memory context.
        """
        message = A2AMessage(
            task_id=task_id,
            role="agent"
        )
        
        # Add main response
        message.add_text_part(content)
        
        # Add memory context if requested
        if include_context:
            session_id = self.task_sessions.get(task_id)
            if session_id:
                context = self.get_context_for_task(task_id)
                if context.get("memories"):
                    message.add_data_part({
                        "type": "memory_context",
                        "memories": context["memories"][:3]  # Top 3 relevant memories
                    })
        
        return message
    
    # === Memory Sync ===
    
    def sync_memory_to_task(
        self,
        task_id: str,
        memories: List[Memory]
    ) -> A2AMessage:
        """
        Create an A2A message to sync memories to another agent.
        
        This enables agents to share their learned knowledge.
        """
        message = A2AMessage(
            task_id=task_id,
            role="agent"
        )
        
        # Package memories for sync
        memory_data = {
            "type": "memory_sync",
            "source_agent": self.agent_id,
            "memories": [
                {
                    "content": m.content,
                    "type": m.memory_type.value,
                    "subtype": m.subtype.value,
                    "confidence": m.confidence,
                    "tags": m.tags,
                }
                for m in memories
            ],
            "timestamp": datetime.utcnow().isoformat()
        }
        
        message.add_data_part(memory_data, "application/vnd.a2a.memory-sync+json")
        return message
    
    def receive_memory_sync(self, message: A2AMessage) -> List[Memory]:
        """
        Receive and process a memory sync from another agent.
        
        Returns the memories that were added.
        """
        added_memories = []
        
        for part in message.parts:
            if part.get("type") == "data" and part.get("mimeType") == "application/vnd.a2a.memory-sync+json":
                data = part.get("data", {})
                
                if data.get("type") == "memory_sync":
                    source_agent = data.get("source_agent", "")
                    
                    for m_data in data.get("memories", []):
                        memory = Memory(
                            content=m_data.get("content", ""),
                            memory_type=MemoryType(m_data.get("type", "declarative")),
                            subtype=MemorySubtype(m_data.get("subtype", "semantic")),
                            mechanism=CreationMechanism.SYSTEM,
                            scope=MemoryScope.SHARED,
                            source_agent_id=source_agent,
                            confidence=m_data.get("confidence", 0.8) * 0.9,  # Slight confidence reduction for received
                            tags=m_data.get("tags", []),
                        )
                        
                        self.memory_manager.add_memory(memory)
                        added_memories.append(memory)
        
        return added_memories
    
    # === Context Assembly ===
    
    def get_context_for_task(
        self,
        task_id: str,
        query: Optional[str] = None,
        max_memories: int = 10
    ) -> Dict[str, Any]:
        """
        Assemble full context for responding to an A2A task.
        
        Combines:
        - Session context (conversation history)
        - Long-term memories (semantic search)
        - Agent profiles
        - Rolling summaries
        """
        context = {}
        
        # Get session context
        session_id = self.task_sessions.get(task_id)
        if session_id:
            context["session"] = self.session_manager.get_context(session_id)
            
            # Use recent message as query if not provided
            if not query:
                session = self.session_manager.get_session(session_id)
                if session and session.events:
                    last_event = session.events[-1]
                    if last_event.content:
                        query = str(last_event.content)[:200]
        
        # Get memory context
        memory_context = self.memory_manager.get_context_for_agent(
            agent_id=self.agent_id,
            query=query,
            max_memories=max_memories,
            include_profile=True,
            include_summary=True
        )
        context.update(memory_context)
        
        return context
    
    def format_context_for_prompt(
        self,
        task_id: str,
        system_prompt: str = ""
    ) -> str:
        """
        Format context as a string suitable for LLM prompts.
        """
        context = self.get_context_for_task(task_id)
        
        parts = []
        
        # System prompt
        if system_prompt:
            parts.append(f"System: {system_prompt}")
        
        # Rolling summary
        if context.get("summary"):
            parts.append(f"\nContext Summary:\n{context['summary']}")
        
        # Relevant memories
        if context.get("memories"):
            parts.append("\nRelevant Information:")
            for m in context["memories"][:5]:
                parts.append(f"- {m['content']} (confidence: {m.get('confidence', 'N/A')})")
        
        # Recent conversation
        if context.get("session", {}).get("events"):
            parts.append("\nConversation History:")
            for event in context["session"]["events"][-10:]:
                role = event.get("role", "user").capitalize()
                content = event.get("content", "")
                if isinstance(content, str) and len(content) > 200:
                    content = content[:200] + "..."
                parts.append(f"{role}: {content}")
        
        return "\n".join(parts)
    
    # === Session Management ===
    
    def end_task(self, task_id: str) -> Optional[Session]:
        """
        End an A2A task and process the session for memories.
        
        Returns the final session state.
        """
        session_id = self.task_sessions.get(task_id)
        if not session_id:
            return None
        
        session = self.session_manager.get_session(session_id)
        if not session:
            return None
        
        # Extract memories from session
        extracted = self.memory_manager.process_session(session)
        
        # Close session
        self.session_manager.close_session(session_id)
        
        # Clean up mapping
        del self.task_sessions[task_id]
        
        return session
    
    # === Persistence ===
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize bridge state"""
        return {
            "agent_id": self.agent_id,
            "task_sessions": self.task_sessions,
        }
    
    @classmethod
    def from_dict(
        cls, 
        data: Dict[str, Any],
        memory_manager: MemoryManager,
        session_manager: SessionManager
    ) -> "A2AMemoryBridge":
        """Deserialize bridge state"""
        bridge = cls(
            memory_manager=memory_manager,
            session_manager=session_manager,
            agent_id=data.get("agent_id", "")
        )
        bridge.task_sessions = data.get("task_sessions", {})
        return bridge


# === Shared Memory Service ===

class SharedMemoryService:
    """
    HTTP-style service for cross-agent memory operations.
    
    This simulates what would be an actual HTTP service in production,
    implementing the "universal common data layer" concept from the whitepaper.
    """
    
    def __init__(self):
        self.bridges: Dict[str, A2AMemoryBridge] = {}
        self.shared_memories: Dict[str, Memory] = {}  # Global shared memories
    
    def register_agent(
        self,
        agent_id: str,
        memory_manager: MemoryManager,
        session_manager: SessionManager
    ) -> A2AMemoryBridge:
        """Register an agent with the shared service"""
        bridge = A2AMemoryBridge(
            memory_manager=memory_manager,
            session_manager=session_manager,
            agent_id=agent_id
        )
        self.bridges[agent_id] = bridge
        return bridge
    
    def get_bridge(self, agent_id: str) -> Optional[A2AMemoryBridge]:
        """Get the bridge for an agent"""
        return self.bridges.get(agent_id)
    
    # === Shared Memory Operations ===
    
    def publish_memory(self, memory: Memory) -> str:
        """Publish a memory to the shared pool"""
        memory.scope = MemoryScope.GLOBAL
        self.shared_memories[memory.id] = memory
        return memory.id
    
    def get_shared_memory(self, memory_id: str) -> Optional[Memory]:
        """Get a shared memory by ID"""
        return self.shared_memories.get(memory_id)
    
    def search_shared_memories(
        self,
        query: str,
        top_k: int = 5
    ) -> List[Memory]:
        """
        Search shared memories.
        
        Simple keyword search - in production would use vector similarity.
        """
        results = []
        query_lower = query.lower()
        
        for memory in self.shared_memories.values():
            if query_lower in memory.content.lower():
                results.append(memory)
        
        # Sort by confidence
        results.sort(key=lambda m: m.confidence, reverse=True)
        return results[:top_k]
    
    # === Cross-Agent Sync ===
    
    def sync_memories_between_agents(
        self,
        source_agent_id: str,
        target_agent_id: str,
        memory_ids: Optional[List[str]] = None
    ) -> int:
        """
        Sync memories from source to target agent.
        
        Returns count of memories synced.
        """
        source_bridge = self.bridges.get(source_agent_id)
        target_bridge = self.bridges.get(target_agent_id)
        
        if not source_bridge or not target_bridge:
            return 0
        
        synced = 0
        source_memories = source_bridge.memory_manager.memories
        
        for memory_id, memory in source_memories.items():
            # Filter by IDs if specified
            if memory_ids and memory_id not in memory_ids:
                continue
            
            # Only sync shared memories
            if memory.scope not in [MemoryScope.SHARED, MemoryScope.GLOBAL]:
                continue
            
            # Add to target
            target_bridge.memory_manager.add_memory(memory)
            synced += 1
        
        return synced
    
    def broadcast_memory(
        self,
        source_agent_id: str,
        memory: Memory
    ) -> int:
        """
        Broadcast a memory to all registered agents.
        
        Returns count of agents that received the memory.
        """
        memory.scope = MemoryScope.GLOBAL
        count = 0
        
        for agent_id, bridge in self.bridges.items():
            if agent_id != source_agent_id:
                bridge.memory_manager.add_memory(memory)
                count += 1
        
        # Also add to shared pool
        self.publish_memory(memory)
        
        return count
    
    # === Service Status ===
    
    def get_status(self) -> Dict[str, Any]:
        """Get service status"""
        return {
            "registered_agents": list(self.bridges.keys()),
            "shared_memories_count": len(self.shared_memories),
            "agent_memory_counts": {
                agent_id: bridge.memory_manager.semantic_store.size()
                for agent_id, bridge in self.bridges.items()
            }
        }
