"""
A2A Memory Layer - Session Manager
Manages short-term session state with compaction strategies.

Implements the whitepaper's compaction approaches:
- Sliding window (keep last N turns)
- Token-based truncation
- Recursive summarization
"""

from datetime import datetime
from typing import List, Dict, Any, Optional, Callable
import json

from models import Session, Event, SessionState


class CompactionStrategy:
    """Base class for session compaction strategies"""
    
    def compact(self, session: Session) -> Session:
        """Compact the session. Override in subclasses."""
        raise NotImplementedError


class SlidingWindowCompaction(CompactionStrategy):
    """
    Keep only the last N turns of conversation.
    
    Simple and predictable, but may lose important early context.
    """
    
    def __init__(self, window_size: int = 20):
        self.window_size = window_size
    
    def compact(self, session: Session) -> Session:
        """Keep only the last N events"""
        if len(session.events) <= self.window_size:
            return session
        
        # Keep the most recent events
        session.events = session.events[-self.window_size:]
        
        # Recalculate token count
        session.total_tokens = sum(e.token_count for e in session.events)
        session.compaction_count += 1
        
        return session


class TokenBasedCompaction(CompactionStrategy):
    """
    Remove oldest content once token budget is reached.
    
    More granular than sliding window, respects actual context limits.
    """
    
    def __init__(self, max_tokens: int = 4000):
        self.max_tokens = max_tokens
    
    def compact(self, session: Session) -> Session:
        """Truncate to fit within token budget"""
        if session.total_tokens <= self.max_tokens:
            return session
        
        # Remove oldest events until within budget
        while session.total_tokens > self.max_tokens and len(session.events) > 1:
            removed = session.events.pop(0)
            session.total_tokens -= removed.token_count
        
        session.compaction_count += 1
        return session


class SummarizationCompaction(CompactionStrategy):
    """
    Replace older conversation chunks with AI-generated summaries.
    
    Preserves more semantic information but requires an LLM.
    This implementation uses a simple rule-based summary for demo purposes.
    """
    
    def __init__(
        self, 
        summary_threshold: int = 10,  # Summarize after this many events
        summarizer: Optional[Callable[[List[Event]], str]] = None
    ):
        self.summary_threshold = summary_threshold
        self.summarizer = summarizer or self._default_summarizer
    
    def _default_summarizer(self, events: List[Event]) -> str:
        """
        Simple rule-based summarizer.
        In production, replace with LLM-based summarization.
        """
        # Extract key information
        agents = set()
        topics = []
        
        for event in events:
            if event.agent_id:
                agents.add(event.agent_id)
            if event.content:
                content = str(event.content)[:100]  # Truncate
                topics.append(content)
        
        summary = f"Previous conversation involving {', '.join(agents) if agents else 'agents'}: "
        summary += "; ".join(topics[:5])  # Keep first 5 topics
        
        return summary
    
    def compact(self, session: Session) -> Session:
        """Summarize older events"""
        if len(session.events) <= self.summary_threshold:
            return session
        
        # Split into old and recent
        split_point = len(session.events) - self.summary_threshold
        old_events = session.events[:split_point]
        recent_events = session.events[split_point:]
        
        # Generate summary
        summary = self.summarizer(old_events)
        
        # Update session
        if session.compacted_summary:
            session.compacted_summary = f"{session.compacted_summary}\n{summary}"
        else:
            session.compacted_summary = summary
        
        session.events = recent_events
        session.total_tokens = sum(e.token_count for e in recent_events)
        session.compaction_count += 1
        
        return session


class SessionManager:
    """
    Manages sessions with automatic compaction and lifecycle management.
    """
    
    def __init__(
        self,
        default_max_tokens: int = 4000,
        compaction_strategy: Optional[CompactionStrategy] = None,
        auto_compact: bool = True
    ):
        self.sessions: Dict[str, Session] = {}
        self.default_max_tokens = default_max_tokens
        self.compaction_strategy = compaction_strategy or TokenBasedCompaction(default_max_tokens)
        self.auto_compact = auto_compact
    
    # === Session Lifecycle ===
    
    def create_session(
        self,
        agent_ids: List[str],
        task_ids: Optional[List[str]] = None,
        max_tokens: Optional[int] = None,
        initial_state: Optional[Dict[str, Any]] = None
    ) -> Session:
        """Create a new session"""
        session = Session(
            agent_ids=agent_ids,
            task_ids=task_ids or [],
            max_tokens=max_tokens or self.default_max_tokens,
        )
        
        if initial_state:
            session.state = SessionState(data=initial_state)
        
        self.sessions[session.id] = session
        return session
    
    def get_session(self, session_id: str) -> Optional[Session]:
        """Get a session by ID"""
        return self.sessions.get(session_id)
    
    def close_session(self, session_id: str) -> Optional[Session]:
        """Close a session (mark as completed)"""
        session = self.sessions.get(session_id)
        if session:
            session.status = "completed"
            session.updated_at = datetime.utcnow()
        return session
    
    def delete_session(self, session_id: str) -> bool:
        """Delete a session entirely"""
        if session_id in self.sessions:
            del self.sessions[session_id]
            return True
        return False
    
    # === Event Management ===
    
    def add_event(
        self,
        session_id: str,
        event_type: str,
        content: Any,
        role: str = "user",
        agent_id: str = "",
        task_id: Optional[str] = None,
        token_count: int = 0
    ) -> Optional[Event]:
        """Add an event to a session"""
        session = self.sessions.get(session_id)
        if not session:
            return None
        
        # Estimate token count if not provided
        if token_count == 0 and content:
            content_str = str(content)
            # Rough estimate: 1 token ≈ 4 characters
            token_count = len(content_str) // 4
        
        event = Event(
            event_type=event_type,
            role=role,
            content=content,
            agent_id=agent_id,
            task_id=task_id,
            token_count=token_count,
        )
        
        session.add_event(event)
        
        # Auto-compact if needed
        if self.auto_compact and session.needs_compaction():
            self.compact_session(session_id)
        
        return event
    
    def add_message(
        self,
        session_id: str,
        content: str,
        role: str = "user",
        agent_id: str = ""
    ) -> Optional[Event]:
        """Convenience method to add a message event"""
        return self.add_event(
            session_id=session_id,
            event_type="message",
            content=content,
            role=role,
            agent_id=agent_id
        )
    
    def add_tool_call(
        self,
        session_id: str,
        tool_name: str,
        arguments: Dict[str, Any],
        result: Any,
        agent_id: str = ""
    ) -> Optional[Event]:
        """Add a tool call event"""
        return self.add_event(
            session_id=session_id,
            event_type="tool_call",
            content={
                "tool": tool_name,
                "arguments": arguments,
                "result": result
            },
            role="agent",
            agent_id=agent_id
        )
    
    # === Compaction ===
    
    def compact_session(self, session_id: str) -> Optional[Session]:
        """Apply compaction strategy to a session"""
        session = self.sessions.get(session_id)
        if not session:
            return None
        
        return self.compaction_strategy.compact(session)
    
    def set_compaction_strategy(self, strategy: CompactionStrategy) -> None:
        """Change the compaction strategy"""
        self.compaction_strategy = strategy
    
    # === Context Assembly ===
    
    def get_context(
        self,
        session_id: str,
        include_summary: bool = True,
        include_state: bool = True,
        max_events: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Get the current context from a session.
        
        This is the main method for assembling session context for LLM prompts.
        """
        session = self.sessions.get(session_id)
        if not session:
            return {}
        
        context = {
            "session_id": session.id,
            "status": session.status,
            "agents": session.agent_ids,
            "tasks": session.task_ids,
        }
        
        # Add compacted summary if available
        if include_summary and session.compacted_summary:
            context["summary"] = session.compacted_summary
        
        # Add events
        events = session.events
        if max_events and len(events) > max_events:
            events = events[-max_events:]
        
        context["events"] = [
            {
                "timestamp": e.timestamp.isoformat(),
                "type": e.event_type,
                "role": e.role,
                "content": e.content,
                "agent": e.agent_id,
            }
            for e in events
        ]
        
        # Add state
        if include_state:
            context["state"] = session.state.data
        
        return context
    
    def get_conversation_history(
        self,
        session_id: str,
        format: str = "messages"
    ) -> List[Dict[str, Any]]:
        """
        Get conversation history in a format suitable for LLM APIs.
        
        Args:
            session_id: Session to get history from
            format: "messages" for OpenAI-style, "text" for plain text
        """
        session = self.sessions.get(session_id)
        if not session:
            return []
        
        if format == "messages":
            # OpenAI-style message format
            messages = []
            
            # Add summary as system message if available
            if session.compacted_summary:
                messages.append({
                    "role": "system",
                    "content": f"Previous context: {session.compacted_summary}"
                })
            
            # Add events
            for event in session.events:
                if event.event_type == "message":
                    messages.append({
                        "role": event.role,
                        "content": event.content
                    })
            
            return messages
        
        elif format == "text":
            # Plain text format
            lines = []
            
            if session.compacted_summary:
                lines.append(f"[Summary: {session.compacted_summary}]")
                lines.append("")
            
            for event in session.events:
                role = event.role.capitalize()
                lines.append(f"{role}: {event.content}")
            
            return [{"text": "\n".join(lines)}]
        
        return []
    
    # === Multi-Agent Support ===
    
    def get_sessions_for_agent(self, agent_id: str) -> List[Session]:
        """Get all sessions involving a specific agent"""
        return [
            session for session in self.sessions.values()
            if agent_id in session.agent_ids
        ]
    
    def get_active_sessions(self) -> List[Session]:
        """Get all active sessions"""
        return [
            session for session in self.sessions.values()
            if session.status == "active"
        ]
    
    # === Persistence ===
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize all sessions"""
        return {
            "sessions": {id: s.to_dict() for id, s in self.sessions.items()},
            "default_max_tokens": self.default_max_tokens,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SessionManager":
        """Deserialize sessions"""
        manager = cls(default_max_tokens=data.get("default_max_tokens", 4000))
        
        for id, s_data in data.get("sessions", {}).items():
            manager.sessions[id] = Session.from_dict(s_data)
        
        return manager
    
    def save_to_file(self, filepath: str) -> None:
        """Save sessions to JSON file"""
        with open(filepath, 'w') as f:
            json.dump(self.to_dict(), f, indent=2, default=str)
    
    @classmethod
    def load_from_file(cls, filepath: str) -> "SessionManager":
        """Load sessions from JSON file"""
        with open(filepath, 'r') as f:
            data = json.load(f)
        return cls.from_dict(data)
