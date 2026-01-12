"""
A2A Memory Layer - Memory Manager
The core orchestrator for memory operations including extraction,
consolidation, and retrieval.

Based on the Context Engineering whitepaper's guidance on:
- LLM-driven memory extraction
- Conflict resolution and deduplication
- Memory consolidation workflows
"""

import re
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
import json

from models import (
    Memory, MemoryType, MemorySubtype, CreationMechanism, MemoryScope,
    Event, Session, AgentProfile, RollingSummary
)
from vector_store import SemanticMemoryStore, SimpleEmbedder


class MemoryExtractor:
    """
    Extracts memories from conversations and events.
    
    In production, this would use an LLM for intelligent extraction.
    This implementation uses rule-based extraction for simplicity.
    """
    
    # Patterns for explicit memory commands
    EXPLICIT_PATTERNS = [
        r"remember (?:that )?(.+)",
        r"don't forget (?:that )?(.+)",
        r"note (?:that )?(.+)",
        r"save (?:that )?(.+)",
        r"keep in mind (?:that )?(.+)",
    ]
    
    # Patterns for implicit facts
    FACT_PATTERNS = [
        r"(?:my|our|the) (\w+) is (.+)",
        r"i (?:prefer|like|want|need) (.+)",
        r"we (?:always|usually|typically) (.+)",
        r"the (?:correct|right|proper) way to (.+) is (.+)",
    ]
    
    def __init__(self, topic_filter: Optional[List[str]] = None):
        """
        Initialize extractor with optional topic filter.
        
        Args:
            topic_filter: List of topics to extract. If None, extracts all.
        """
        self.topic_filter = topic_filter
    
    def extract_from_text(
        self, 
        text: str, 
        source_agent_id: str = "",
        session_id: str = ""
    ) -> List[Memory]:
        """
        Extract memories from text content.
        
        Returns list of Memory objects extracted from the text.
        """
        memories = []
        text_lower = text.lower()
        
        # Check for explicit memory commands
        for pattern in self.EXPLICIT_PATTERNS:
            matches = re.findall(pattern, text_lower)
            for match in matches:
                memory = Memory(
                    content=match.strip() if isinstance(match, str) else " ".join(match),
                    memory_type=MemoryType.DECLARATIVE,
                    subtype=MemorySubtype.ENTITY,
                    mechanism=CreationMechanism.EXPLICIT,
                    source_agent_id=source_agent_id,
                    session_id=session_id,
                    confidence=0.95,  # High confidence for explicit
                )
                memories.append(memory)
        
        # Check for implicit facts (only if no explicit found)
        if not memories:
            for pattern in self.FACT_PATTERNS:
                matches = re.findall(pattern, text_lower)
                for match in matches:
                    content = match if isinstance(match, str) else " ".join(match)
                    memory = Memory(
                        content=content.strip(),
                        memory_type=MemoryType.DECLARATIVE,
                        subtype=MemorySubtype.SEMANTIC,
                        mechanism=CreationMechanism.IMPLICIT,
                        source_agent_id=source_agent_id,
                        session_id=session_id,
                        confidence=0.7,  # Lower confidence for implicit
                    )
                    memories.append(memory)
        
        return memories
    
    def extract_from_event(self, event: Event) -> List[Memory]:
        """Extract memories from a single event"""
        if event.event_type != "message" or not event.content:
            return []
        
        content = str(event.content) if not isinstance(event.content, str) else event.content
        return self.extract_from_text(
            content,
            source_agent_id=event.agent_id,
            session_id=""  # Will be set by caller
        )
    
    def extract_from_session(self, session: Session) -> List[Memory]:
        """Extract all memories from a session"""
        all_memories = []
        
        for event in session.events:
            memories = self.extract_from_event(event)
            for memory in memories:
                memory.session_id = session.id
            all_memories.extend(memories)
        
        return all_memories


class MemoryConsolidator:
    """
    Handles memory consolidation: conflict resolution, deduplication,
    and merging related memories.
    """
    
    def __init__(self, similarity_threshold: float = 0.85):
        self.similarity_threshold = similarity_threshold
        self.embedder = SimpleEmbedder()
    
    def deduplicate(self, memories: List[Memory]) -> List[Memory]:
        """
        Remove duplicate memories based on content hash and similarity.
        
        Uses timestamp precedence - newer memories take priority.
        """
        seen_hashes = {}
        unique_memories = []
        
        # Sort by timestamp (newest first)
        sorted_memories = sorted(memories, key=lambda m: m.updated_at, reverse=True)
        
        for memory in sorted_memories:
            content_hash = memory.content_hash()
            
            if content_hash not in seen_hashes:
                seen_hashes[content_hash] = memory
                unique_memories.append(memory)
            else:
                # Keep the one with higher confidence
                existing = seen_hashes[content_hash]
                if memory.confidence > existing.confidence:
                    unique_memories.remove(existing)
                    seen_hashes[content_hash] = memory
                    unique_memories.append(memory)
        
        return unique_memories
    
    def resolve_conflicts(
        self, 
        existing: Memory, 
        new: Memory
    ) -> Memory:
        """
        Resolve conflict between existing and new memory.
        
        Strategy: Timestamp precedence with confidence scoring.
        """
        # If same content, prefer higher confidence
        if existing.content_hash() == new.content_hash():
            return existing if existing.confidence >= new.confidence else new
        
        # Different content - prefer newer unless confidence difference is large
        confidence_diff = abs(existing.confidence - new.confidence)
        
        if confidence_diff > 0.2:
            # Significant confidence difference - use confidence
            return existing if existing.confidence > new.confidence else new
        else:
            # Similar confidence - use timestamp
            return new if new.updated_at > existing.updated_at else existing
    
    def merge_related(self, memories: List[Memory]) -> List[Memory]:
        """
        Merge memories that are about the same topic.
        
        This is a simplified version - production would use LLM for smart merging.
        """
        if len(memories) <= 1:
            return memories
        
        # Group by tags
        tag_groups: Dict[str, List[Memory]] = {}
        ungrouped = []
        
        for memory in memories:
            if memory.tags:
                for tag in memory.tags:
                    if tag not in tag_groups:
                        tag_groups[tag] = []
                    tag_groups[tag].append(memory)
            else:
                ungrouped.append(memory)
        
        # Merge within groups (keep highest confidence)
        merged = []
        for group_memories in tag_groups.values():
            if len(group_memories) == 1:
                merged.append(group_memories[0])
            else:
                # Keep memory with highest confidence
                best = max(group_memories, key=lambda m: m.confidence)
                # Add references to others
                best.related_memories = [m.id for m in group_memories if m.id != best.id]
                merged.append(best)
        
        merged.extend(ungrouped)
        return merged


class MemoryManager:
    """
    The main memory management system orchestrating all memory operations.
    
    Implements the three organization patterns:
    1. Collections - Multiple independent memories
    2. Structured Profiles - Agent profiles with core facts
    3. Rolling Summary - Single evolving document
    """
    
    def __init__(
        self,
        max_memories: int = 1000,
        auto_consolidate: bool = True
    ):
        # Storage
        self.memories: Dict[str, Memory] = {}
        self.semantic_store = SemanticMemoryStore()
        self.profiles: Dict[str, AgentProfile] = {}
        self.rolling_summaries: Dict[str, RollingSummary] = {}
        
        # Components
        self.extractor = MemoryExtractor()
        self.consolidator = MemoryConsolidator()
        
        # Configuration
        self.max_memories = max_memories
        self.auto_consolidate = auto_consolidate
    
    # === Core Memory Operations ===
    
    def add_memory(self, memory: Memory) -> str:
        """
        Add a memory to the system.
        
        Handles deduplication and optionally triggers consolidation.
        """
        # Check for duplicates
        if memory.content_hash() in [m.content_hash() for m in self.memories.values()]:
            # Find existing and resolve conflict
            for existing_id, existing in self.memories.items():
                if existing.content_hash() == memory.content_hash():
                    resolved = self.consolidator.resolve_conflicts(existing, memory)
                    if resolved.id != existing_id:
                        del self.memories[existing_id]
                        self.semantic_store.remove_memory(existing_id)
                        self.memories[resolved.id] = resolved
                        self._index_memory(resolved)
                    return resolved.id
        
        # Add new memory
        self.memories[memory.id] = memory
        self._index_memory(memory)
        
        # Auto-consolidate if needed
        if self.auto_consolidate and len(self.memories) > self.max_memories:
            self._consolidate_memories()
        
        return memory.id
    
    def get_memory(self, memory_id: str) -> Optional[Memory]:
        """Get a specific memory by ID"""
        return self.memories.get(memory_id)
    
    def remove_memory(self, memory_id: str) -> bool:
        """Remove a memory from the system"""
        if memory_id in self.memories:
            del self.memories[memory_id]
            self.semantic_store.remove_memory(memory_id)
            return True
        return False
    
    def search_memories(
        self,
        query: str,
        top_k: int = 5,
        memory_type: Optional[MemoryType] = None,
        scope: Optional[MemoryScope] = None,
        agent_id: Optional[str] = None
    ) -> List[Tuple[Memory, float]]:
        """
        Search memories using semantic similarity.
        
        Returns list of (Memory, similarity_score) tuples.
        """
        # Build filter
        filter_metadata = {}
        if memory_type:
            filter_metadata["memory_type"] = memory_type.value
        if scope:
            filter_metadata["scope"] = scope.value
        if agent_id:
            filter_metadata["source_agent_id"] = agent_id
        
        # Search
        results = self.semantic_store.search(
            query, 
            top_k=top_k,
            filter_metadata=filter_metadata if filter_metadata else None
        )
        
        # Convert to Memory objects
        return [
            (self.memories[memory_id], score) 
            for memory_id, score, _ in results
            if memory_id in self.memories
        ]
    
    def _index_memory(self, memory: Memory) -> None:
        """Index a memory in the semantic store"""
        metadata = {
            "memory_type": memory.memory_type.value,
            "subtype": memory.subtype.value,
            "scope": memory.scope.value,
            "source_agent_id": memory.source_agent_id,
            "confidence": memory.confidence,
            "tags": memory.tags,
        }
        self.semantic_store.add_memory(memory.id, memory.content, metadata)
    
    def _consolidate_memories(self) -> None:
        """Consolidate memories to reduce count"""
        # Get all memories sorted by confidence and age
        all_memories = list(self.memories.values())
        
        # Deduplicate
        unique = self.consolidator.deduplicate(all_memories)
        
        # Merge related
        merged = self.consolidator.merge_related(unique)
        
        # Keep only top memories if still over limit
        if len(merged) > self.max_memories:
            # Sort by importance (confidence * recency)
            now = datetime.utcnow()
            def importance(m: Memory) -> float:
                age_days = (now - m.updated_at).days + 1
                recency = 1 / age_days
                return m.confidence * recency
            
            merged.sort(key=importance, reverse=True)
            merged = merged[:self.max_memories]
        
        # Rebuild storage
        self.memories = {m.id: m for m in merged}
        self.semantic_store = SemanticMemoryStore()
        for memory in merged:
            self._index_memory(memory)
    
    # === Agent Profile Operations ===
    
    def get_or_create_profile(self, agent_id: str, **kwargs) -> AgentProfile:
        """Get or create an agent profile"""
        if agent_id not in self.profiles:
            self.profiles[agent_id] = AgentProfile(agent_id=agent_id, **kwargs)
        return self.profiles[agent_id]
    
    def update_profile(self, agent_id: str, updates: Dict[str, Any]) -> AgentProfile:
        """Update an agent profile"""
        profile = self.get_or_create_profile(agent_id)
        
        for key, value in updates.items():
            if hasattr(profile, key):
                setattr(profile, key, value)
            else:
                profile.preferences[key] = value
        
        return profile
    
    def record_interaction(self, agent_id: str) -> None:
        """Record an interaction with an agent"""
        profile = self.get_or_create_profile(agent_id)
        profile.total_interactions += 1
        profile.last_interaction = datetime.utcnow()
    
    # === Rolling Summary Operations ===
    
    def get_or_create_summary(
        self, 
        agent_ids: List[str],
        summary_id: Optional[str] = None
    ) -> RollingSummary:
        """Get or create a rolling summary for a set of agents"""
        # Generate ID from agent IDs if not provided
        if not summary_id:
            summary_id = "_".join(sorted(agent_ids))
        
        if summary_id not in self.rolling_summaries:
            self.rolling_summaries[summary_id] = RollingSummary(
                id=summary_id,
                agent_ids=agent_ids
            )
        
        return self.rolling_summaries[summary_id]
    
    def update_summary(
        self, 
        summary_id: str, 
        new_content: str,
        session_id: Optional[str] = None
    ) -> RollingSummary:
        """
        Update a rolling summary with new content.
        
        In production, this would use an LLM to intelligently merge
        the new content with the existing summary.
        """
        if summary_id not in self.rolling_summaries:
            raise ValueError(f"Summary {summary_id} not found")
        
        summary = self.rolling_summaries[summary_id]
        
        # Simple append for now - production would use LLM merging
        if summary.content:
            summary.content = f"{summary.content}\n\nUpdate ({datetime.utcnow().isoformat()}):\n{new_content}"
        else:
            summary.content = new_content
        
        summary.version += 1
        summary.updated_at = datetime.utcnow()
        
        if session_id:
            summary.sessions_summarized.append(session_id)
        
        return summary
    
    # === Session Integration ===
    
    def process_session(self, session: Session) -> List[Memory]:
        """
        Process a session to extract and store memories.
        
        This is the main integration point between sessions and long-term memory.
        """
        # Extract memories
        extracted = self.extractor.extract_from_session(session)
        
        # Add each memory
        for memory in extracted:
            self.add_memory(memory)
        
        # Update agent profiles
        for agent_id in session.agent_ids:
            self.record_interaction(agent_id)
        
        # Update rolling summary if exists
        if len(session.agent_ids) > 1:
            summary = self.get_or_create_summary(session.agent_ids)
            if extracted:
                summary_text = "\n".join([m.content for m in extracted])
                self.update_summary(summary.id, summary_text, session.id)
        
        return extracted
    
    # === Context Assembly ===
    
    def get_context_for_agent(
        self,
        agent_id: str,
        query: Optional[str] = None,
        max_memories: int = 10,
        include_profile: bool = True,
        include_summary: bool = True
    ) -> Dict[str, Any]:
        """
        Assemble context for an agent based on current query and history.
        
        This is the main retrieval method for context engineering.
        """
        context = {
            "memories": [],
            "profile": None,
            "summary": None,
        }
        
        # Get relevant memories
        if query:
            results = self.search_memories(
                query,
                top_k=max_memories,
                scope=MemoryScope.SHARED
            )
            context["memories"] = [
                {"content": m.content, "confidence": m.confidence, "score": score}
                for m, score in results
            ]
        else:
            # Get recent memories
            recent = sorted(
                [m for m in self.memories.values() if m.scope != MemoryScope.PRIVATE],
                key=lambda m: m.updated_at,
                reverse=True
            )[:max_memories]
            context["memories"] = [
                {"content": m.content, "confidence": m.confidence}
                for m in recent
            ]
        
        # Get agent profile
        if include_profile and agent_id in self.profiles:
            context["profile"] = self.profiles[agent_id].to_dict()
        
        # Get relevant summary
        if include_summary:
            for summary in self.rolling_summaries.values():
                if agent_id in summary.agent_ids:
                    context["summary"] = summary.content
                    break
        
        return context
    
    # === Persistence ===
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize entire memory system"""
        return {
            "memories": {id: m.to_dict() for id, m in self.memories.items()},
            "profiles": {id: p.to_dict() for id, p in self.profiles.items()},
            "rolling_summaries": {id: s.to_dict() for id, s in self.rolling_summaries.items()},
            "semantic_store": self.semantic_store.to_dict(),
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MemoryManager":
        """Deserialize memory system"""
        manager = cls()
        
        # Load memories
        for id, m_data in data.get("memories", {}).items():
            manager.memories[id] = Memory.from_dict(m_data)
        
        # Load profiles
        for id, p_data in data.get("profiles", {}).items():
            manager.profiles[id] = AgentProfile.from_dict(p_data)
        
        # Load summaries
        for id, s_data in data.get("rolling_summaries", {}).items():
            manager.rolling_summaries[id] = RollingSummary.from_dict(s_data)
        
        # Load semantic store
        if "semantic_store" in data:
            manager.semantic_store = SemanticMemoryStore.from_dict(data["semantic_store"])
        
        # Re-index memories
        for memory in manager.memories.values():
            manager._index_memory(memory)
        
        return manager
    
    def save_to_file(self, filepath: str) -> None:
        """Save memory system to JSON file"""
        with open(filepath, 'w') as f:
            json.dump(self.to_dict(), f, indent=2, default=str)
    
    @classmethod
    def load_from_file(cls, filepath: str) -> "MemoryManager":
        """Load memory system from JSON file"""
        with open(filepath, 'r') as f:
            data = json.load(f)
        return cls.from_dict(data)
