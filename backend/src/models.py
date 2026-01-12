"""
A2A Memory Layer - Core Models
Based on Google's Context Engineering: Sessions & Memory whitepaper

This module defines the core data structures for the memory layer including:
- Memory types (Declarative, Procedural)
- Memory organization patterns (Collections, Structured Profile, Rolling Summary)
- Session and Event structures for A2A communication
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
import uuid
import hashlib

class MemoryType(Enum):
    """Types of memory based on cognitive science classification"""
    DECLARATIVE = "declarative"  # Facts, figures, events ("knowing what")
    PROCEDURAL = "procedural"    # Skills and workflows ("knowing how")


class MemorySubtype(Enum):
    """Subtypes for more granular classification"""
    # Declarative subtypes
    SEMANTIC = "semantic"        # General world knowledge
    ENTITY = "entity"            # Specific facts about entities
    EPISODIC = "episodic"        # Specific events/experiences
    
    # Procedural subtypes
    SKILL = "skill"              # How to perform a task
    WORKFLOW = "workflow"        # Sequence of operations


class CreationMechanism(Enum):
    """How the memory was created"""
    EXPLICIT = "explicit"        # Direct user command to remember
    IMPLICIT = "implicit"        # Inferred from conversation
    SYSTEM = "system"            # System-generated memory


class MemoryScope(Enum):
    """Scope of the memory - who can access it"""
    PRIVATE = "private"          # Single agent only
    SHARED = "shared"            # Shared between specific agents
    GLOBAL = "global"            # Available to all agents in network


@dataclass
class Memory:
    """
    Core memory unit representing a single piece of information.
    
    Design follows the whitepaper's guidance on atomic facts and 
    knowledge representation.
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    content: str = ""
    memory_type: MemoryType = MemoryType.DECLARATIVE
    subtype: MemorySubtype = MemorySubtype.SEMANTIC
    mechanism: CreationMechanism = CreationMechanism.IMPLICIT
    scope: MemoryScope = MemoryScope.SHARED
    
    # Metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    source_agent_id: str = ""
    confidence: float = 1.0
    
    # For vector storage
    embedding: Optional[List[float]] = None
    
    # Relationships (for knowledge graph-like queries)
    related_memories: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    
    # A2A specific
    task_id: Optional[str] = None  # Associated A2A task
    session_id: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize memory to dictionary"""
        return {
            "id": self.id,
            "content": self.content,
            "memory_type": self.memory_type.value,
            "subtype": self.subtype.value,
            "mechanism": self.mechanism.value,
            "scope": self.scope.value,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "source_agent_id": self.source_agent_id,
            "confidence": self.confidence,
            "related_memories": self.related_memories,
            "tags": self.tags,
            "task_id": self.task_id,
            "session_id": self.session_id,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Memory":
        """Deserialize memory from dictionary"""
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            content=data.get("content", ""),
            memory_type=MemoryType(data.get("memory_type", "declarative")),
            subtype=MemorySubtype(data.get("subtype", "semantic")),
            mechanism=CreationMechanism(data.get("mechanism", "implicit")),
            scope=MemoryScope(data.get("scope", "shared")),
            created_at=datetime.fromisoformat(data["created_at"]) if "created_at" in data else datetime.utcnow(),
            updated_at=datetime.fromisoformat(data["updated_at"]) if "updated_at" in data else datetime.utcnow(),
            source_agent_id=data.get("source_agent_id", ""),
            confidence=data.get("confidence", 1.0),
            related_memories=data.get("related_memories", []),
            tags=data.get("tags", []),
            task_id=data.get("task_id"),
            session_id=data.get("session_id"),
        )
    
    def content_hash(self) -> str:
        """Generate hash for deduplication"""
        return hashlib.sha256(self.content.encode()).hexdigest()[:16]


@dataclass
class Event:
    """
    A single event in a session's chronological log.
    Events capture user messages, agent responses, and tool calls.
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = field(default_factory=datetime.utcnow)
    event_type: str = "message"  # message, tool_call, artifact, status
    role: str = "user"  # user, agent, system
    content: Any = None
    agent_id: str = ""
    
    # A2A task tracking
    task_id: Optional[str] = None
    
    # Token count for context management
    token_count: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "timestamp": self.timestamp.isoformat(),
            "event_type": self.event_type,
            "role": self.role,
            "content": self.content,
            "agent_id": self.agent_id,
            "task_id": self.task_id,
            "token_count": self.token_count,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Event":
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            timestamp=datetime.fromisoformat(data["timestamp"]) if "timestamp" in data else datetime.utcnow(),
            event_type=data.get("event_type", "message"),
            role=data.get("role", "user"),
            content=data.get("content"),
            agent_id=data.get("agent_id", ""),
            task_id=data.get("task_id"),
            token_count=data.get("token_count", 0),
        )


@dataclass
class SessionState:
    """
    Working state of a session - structured data like cart items,
    workflow progress, etc.
    """
    data: Dict[str, Any] = field(default_factory=dict)
    
    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)
    
    def set(self, key: str, value: Any) -> None:
        self.data[key] = value
    
    def update(self, updates: Dict[str, Any]) -> None:
        self.data.update(updates)


@dataclass
class Session:
    """
    A self-contained container for one continuous conversation.
    
    Contains:
    - Events: Chronological log of all messages and actions
    - State: Structured working memory for the session
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    
    # Participating agents
    agent_ids: List[str] = field(default_factory=list)
    
    # Event log
    events: List[Event] = field(default_factory=list)
    
    # Working state
    state: SessionState = field(default_factory=SessionState)
    
    # Session metadata
    status: str = "active"  # active, paused, completed
    task_ids: List[str] = field(default_factory=list)  # Associated A2A tasks
    
    # Token tracking for compaction
    total_tokens: int = 0
    max_tokens: int = 4000  # Default context budget
    
    # Compaction tracking
    compacted_summary: Optional[str] = None
    compaction_count: int = 0
    
    def add_event(self, event: Event) -> None:
        """Add an event to the session"""
        self.events.append(event)
        self.total_tokens += event.token_count
        self.updated_at = datetime.utcnow()
    
    def get_recent_events(self, n: int = 10) -> List[Event]:
        """Get the N most recent events"""
        return self.events[-n:]
    
    def needs_compaction(self) -> bool:
        """Check if session needs context compaction"""
        return self.total_tokens > self.max_tokens * 0.8
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "agent_ids": self.agent_ids,
            "events": [e.to_dict() for e in self.events],
            "state": self.state.data,
            "status": self.status,
            "task_ids": self.task_ids,
            "total_tokens": self.total_tokens,
            "max_tokens": self.max_tokens,
            "compacted_summary": self.compacted_summary,
            "compaction_count": self.compaction_count,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Session":
        session = cls(
            id=data.get("id", str(uuid.uuid4())),
            created_at=datetime.fromisoformat(data["created_at"]) if "created_at" in data else datetime.utcnow(),
            updated_at=datetime.fromisoformat(data["updated_at"]) if "updated_at" in data else datetime.utcnow(),
            agent_ids=data.get("agent_ids", []),
            status=data.get("status", "active"),
            task_ids=data.get("task_ids", []),
            total_tokens=data.get("total_tokens", 0),
            max_tokens=data.get("max_tokens", 4000),
            compacted_summary=data.get("compacted_summary"),
            compaction_count=data.get("compaction_count", 0),
        )
        session.events = [Event.from_dict(e) for e in data.get("events", [])]
        session.state = SessionState(data=data.get("state", {}))
        return session


@dataclass
class AgentProfile:
    """
    Structured profile for an agent - like a contact card that's
    continuously updated with stable information.
    """
    agent_id: str
    name: str = ""
    description: str = ""
    capabilities: List[str] = field(default_factory=list)
    
    # A2A Agent Card info
    endpoint: str = ""
    supported_modalities: List[str] = field(default_factory=list)
    
    # Learned preferences and behaviors
    preferences: Dict[str, Any] = field(default_factory=dict)
    
    # Interaction statistics
    total_interactions: int = 0
    last_interaction: Optional[datetime] = None
    
    # Trust and reliability metrics
    reliability_score: float = 1.0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "description": self.description,
            "capabilities": self.capabilities,
            "endpoint": self.endpoint,
            "supported_modalities": self.supported_modalities,
            "preferences": self.preferences,
            "total_interactions": self.total_interactions,
            "last_interaction": self.last_interaction.isoformat() if self.last_interaction else None,
            "reliability_score": self.reliability_score,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AgentProfile":
        return cls(
            agent_id=data["agent_id"],
            name=data.get("name", ""),
            description=data.get("description", ""),
            capabilities=data.get("capabilities", []),
            endpoint=data.get("endpoint", ""),
            supported_modalities=data.get("supported_modalities", []),
            preferences=data.get("preferences", {}),
            total_interactions=data.get("total_interactions", 0),
            last_interaction=datetime.fromisoformat(data["last_interaction"]) if data.get("last_interaction") else None,
            reliability_score=data.get("reliability_score", 1.0),
        )


@dataclass
class RollingSummary:
    """
    A single, evolving document that represents a natural-language
    summary of the entire relationship/history.
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    content: str = ""
    version: int = 1
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    
    # Scope
    agent_ids: List[str] = field(default_factory=list)  # Which agents this summary covers
    
    # Update tracking
    sessions_summarized: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "content": self.content,
            "version": self.version,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "agent_ids": self.agent_ids,
            "sessions_summarized": self.sessions_summarized,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RollingSummary":
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            content=data.get("content", ""),
            version=data.get("version", 1),
            created_at=datetime.fromisoformat(data["created_at"]) if "created_at" in data else datetime.utcnow(),
            updated_at=datetime.fromisoformat(data["updated_at"]) if "updated_at" in data else datetime.utcnow(),
            agent_ids=data.get("agent_ids", []),
            sessions_summarized=data.get("sessions_summarized", []),
        )
