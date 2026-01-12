#!/usr/bin/env python3
"""
A2A Memory Layer - Demo Script
==============================

This demo shows how multiple AI agents can use the memory layer
to stay synchronized and share knowledge through the A2A protocol.

Scenario: A customer service system with three agents:
1. Concierge Agent - Routes requests to specialists
2. Order Agent - Handles product orders
3. Support Agent - Handles technical support

The demo shows:
- Session management with compaction
- Memory extraction and sharing
- Cross-agent memory synchronization
- Context assembly for responses
"""

import sys
import os

# Add the src directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from datetime import datetime
from src.models import (
    Memory, MemoryType, MemorySubtype, MemoryScope, CreationMechanism,
    Event, Session, SessionState, AgentProfile, RollingSummary
)
from src.memory_manager import MemoryManager, MemoryExtractor, MemoryConsolidator
from src.session_manager import (
    SessionManager, SlidingWindowCompaction, TokenBasedCompaction, SummarizationCompaction
)
from src.a2a_integration import (
    A2AMessage, A2ATask, A2AMemoryBridge, SharedMemoryService
)


def print_section(title: str):
    """Print a section header"""
    print(f"\n{'='*60}")
    print(f" {title}")
    print('='*60)


def print_subsection(title: str):
    """Print a subsection header"""
    print(f"\n--- {title} ---")


def demo_basic_memory_operations():
    """Demonstrate basic memory operations"""
    print_section("1. BASIC MEMORY OPERATIONS")

    # Create memory manager
    memory_mgr = MemoryManager()

    # Add explicit memory
    print_subsection("Adding Memories")

    mem1 = Memory(
        content="The customer prefers email communication over phone calls",
        memory_type=MemoryType.DECLARATIVE,
        subtype=MemorySubtype.ENTITY,
        source_agent_id="concierge-agent",
        confidence=0.95,
        tags=["customer_preference", "communication"]
    )
    memory_mgr.add_memory(mem1)
    print(f"Added: {mem1.content[:50]}...")

    mem2 = Memory(
        content="To process a refund: 1) verify order, 2) check eligibility, 3) initiate refund",
        memory_type=MemoryType.PROCEDURAL,
        subtype=MemorySubtype.WORKFLOW,
        source_agent_id="order-agent",
        confidence=0.9,
        tags=["refund", "workflow"]
    )
    memory_mgr.add_memory(mem2)
    print(f"Added: {mem2.content[:50]}...")

    mem3 = Memory(
        content="Customer John has order #12345 for a laptop, placed on Jan 5",
        memory_type=MemoryType.DECLARATIVE,
        subtype=MemorySubtype.EPISODIC,
        source_agent_id="order-agent",
        confidence=0.99,
        tags=["order", "customer_john"]
    )
    memory_mgr.add_memory(mem3)
    print(f"Added: {mem3.content[:50]}...")

    # Search memories
    print_subsection("Searching Memories")

    results = memory_mgr.search_memories("refund process", top_k=3)
    print(f"Search for 'refund process':")
    for memory, score in results:
        print(f"  - Score {score:.3f}: {memory.content[:60]}...")

    results = memory_mgr.search_memories("customer communication preference", top_k=3)
    print(f"\nSearch for 'customer communication preference':")
    for memory, score in results:
        print(f"  - Score {score:.3f}: {memory.content[:60]}...")

    return memory_mgr


def demo_session_management():
    """Demonstrate session management with compaction"""
    print_section("2. SESSION MANAGEMENT")

    # Create session manager with token-based compaction
    session_mgr = SessionManager(
        default_max_tokens=500,  # Low limit for demo
        compaction_strategy=TokenBasedCompaction(max_tokens=500),
        auto_compact=True
    )

    # Create a session
    print_subsection("Creating Session")
    session = session_mgr.create_session(
        agent_ids=["concierge-agent", "customer"],
        initial_state={"topic": "product inquiry"}
    )
    print(f"Created session: {session.id[:8]}...")

    # Add conversation events
    print_subsection("Adding Conversation Events")

    messages = [
        ("user", "Hi, I need help with my recent order"),
        ("agent", "Hello! I'd be happy to help. Could you provide your order number?"),
        ("user", "It's order #12345"),
        ("agent", "Thank you. I can see order #12345 for a laptop. What seems to be the issue?"),
        ("user", "The laptop arrived but the screen has a crack"),
        ("agent", "I'm sorry to hear that. Let me connect you with our support team for a replacement."),
    ]

    for role, content in messages:
        session_mgr.add_message(session.id, content, role,
                               agent_id="concierge-agent" if role == "agent" else "")
        print(f"  {role.capitalize()}: {content[:50]}...")

    # Check session state
    print_subsection("Session State")
    session = session_mgr.get_session(session.id)
    print(f"Total events: {len(session.events)}")
    print(f"Total tokens: {session.total_tokens}")
    print(f"Compaction count: {session.compaction_count}")

    # Get context for LLM
    print_subsection("Getting Context for LLM")
    context = session_mgr.get_context(session.id)
    print(f"Context includes {len(context['events'])} events")
    if context.get('summary'):
        print(f"Compacted summary: {context['summary'][:100]}...")

    # Get conversation history in OpenAI format
    print_subsection("Conversation History (OpenAI Format)")
    history = session_mgr.get_conversation_history(session.id, format="messages")
    for msg in history[-3:]:
        print(f"  {msg['role']}: {msg['content'][:40]}...")

    return session_mgr


def demo_a2a_integration():
    """Demonstrate A2A protocol integration"""
    print_section("3. A2A PROTOCOL INTEGRATION")

    # Create shared memory service
    shared_service = SharedMemoryService()

    # Set up three agents
    print_subsection("Setting Up Agents")

    agents = {}
    for agent_name in ["concierge-agent", "order-agent", "support-agent"]:
        memory_mgr = MemoryManager()
        session_mgr = SessionManager()
        bridge = shared_service.register_agent(agent_name, memory_mgr, session_mgr)
        agents[agent_name] = {
            "memory": memory_mgr,
            "session": session_mgr,
            "bridge": bridge
        }
        print(f"  Registered: {agent_name}")

    # Concierge learns customer preference
    print_subsection("Agent Learning (Concierge)")
    concierge = agents["concierge-agent"]

    # Simulate receiving a customer message
    task = A2ATask(
        client_agent_id="customer",
        remote_agent_id="concierge-agent"
    )

    # Customer message with preference hint
    msg = A2AMessage(role="user")
    msg.add_text_part("Hi, please remember I prefer email over phone. I need to return an item.")
    task.add_message(msg)

    # Handle the task
    session_id = concierge["bridge"].handle_task(task)
    print(f"Concierge handling task {task.id[:8]}...")

    # Process session to extract memories
    session = concierge["session"].get_session(session_id)
    extracted = concierge["memory"].process_session(session)
    print(f"Extracted {len(extracted)} memories from conversation")
    for mem in extracted:
        print(f"  - {mem.content}")

    # Share memory with other agents
    print_subsection("Cross-Agent Memory Sync")

    # Add a useful memory explicitly
    shared_memory = Memory(
        content="Customer prefers email communication",
        memory_type=MemoryType.DECLARATIVE,
        subtype=MemorySubtype.ENTITY,
        source_agent_id="concierge-agent",
        scope=MemoryScope.SHARED,
        confidence=0.95
    )
    concierge["memory"].add_memory(shared_memory)

    # Sync to order agent
    synced = shared_service.sync_memories_between_agents(
        "concierge-agent", "order-agent"
    )
    print(f"Synced {synced} memories from concierge to order agent")

    # Broadcast to all agents
    broadcast_mem = Memory(
        content="System maintenance scheduled for Sunday 2am",
        memory_type=MemoryType.DECLARATIVE,
        subtype=MemorySubtype.SEMANTIC,
        source_agent_id="system",
        scope=MemoryScope.GLOBAL,
        confidence=1.0
    )
    count = shared_service.broadcast_memory("concierge-agent", broadcast_mem)
    print(f"Broadcast memory to {count} agents")

    # Check order agent's memory
    print_subsection("Order Agent Memory Check")
    order_agent = agents["order-agent"]
    results = order_agent["memory"].search_memories("email communication", top_k=3)
    print("Order agent searching for 'email communication':")
    for mem, score in results:
        print(f"  - Score {score:.3f}: {mem.content}")

    # Get service status
    print_subsection("Service Status")
    status = shared_service.get_status()
    print(f"Registered agents: {status['registered_agents']}")
    print(f"Shared memories: {status['shared_memories_count']}")
    print(f"Memory counts: {status['agent_memory_counts']}")

    return shared_service


def demo_context_assembly():
    """Demonstrate full context assembly for an agent"""
    print_section("4. CONTEXT ASSEMBLY FOR LLM")

    # Set up agent
    memory_mgr = MemoryManager()
    session_mgr = SessionManager()
    bridge = A2AMemoryBridge(memory_mgr, session_mgr, "support-agent")

    # Add some memories
    memories = [
        Memory(
            content="Customer John prefers detailed technical explanations",
            memory_type=MemoryType.DECLARATIVE,
            subtype=MemorySubtype.ENTITY,
            confidence=0.9
        ),
        Memory(
            content="Previous issue with John: WiFi connectivity - resolved by router reset",
            memory_type=MemoryType.DECLARATIVE,
            subtype=MemorySubtype.EPISODIC,
            confidence=0.85
        ),
        Memory(
            content="For network issues: check cables, restart router, verify settings",
            memory_type=MemoryType.PROCEDURAL,
            subtype=MemorySubtype.WORKFLOW,
            confidence=0.95
        ),
    ]

    for mem in memories:
        memory_mgr.add_memory(mem)

    # Create a task
    task = A2ATask(
        client_agent_id="customer-john",
        remote_agent_id="support-agent"
    )

    msg = A2AMessage(role="user")
    msg.add_text_part("My laptop won't connect to WiFi again. Can you help?")
    task.add_message(msg)

    bridge.handle_task(task)

    # Get formatted context
    print_subsection("Formatted Context for LLM Prompt")
    context_str = bridge.format_context_for_prompt(
        task.id,
        system_prompt="You are a helpful technical support agent."
    )
    print(context_str)

    # Get raw context
    print_subsection("Raw Context Structure")
    context = bridge.get_context_for_task(task.id, query="wifi connection problem")
    print(f"Memories: {len(context.get('memories', []))}")
    for mem in context.get('memories', []):
        print(f"  - {mem['content'][:50]}...")

    return bridge


def demo_compaction_strategies():
    """Demonstrate different compaction strategies"""
    print_section("5. COMPACTION STRATEGIES COMPARISON")

    # Generate sample conversation
    sample_messages = [
        ("user", f"Message {i}: This is a test message with some content about topic {i % 3}")
        for i in range(20)
    ]

    strategies = [
        ("Sliding Window (10)", SlidingWindowCompaction(window_size=10)),
        ("Token-Based (200)", TokenBasedCompaction(max_tokens=200)),
        ("Summarization (5)", SummarizationCompaction(summary_threshold=5)),
    ]

    for strategy_name, strategy in strategies:
        print_subsection(strategy_name)

        session_mgr = SessionManager(
            default_max_tokens=1000,
            compaction_strategy=strategy,
            auto_compact=False
        )

        session = session_mgr.create_session(agent_ids=["test-agent"])

        # Add all messages
        for role, content in sample_messages:
            session_mgr.add_message(session.id, content, role)

        session = session_mgr.get_session(session.id)
        print(f"Before compaction: {len(session.events)} events, {session.total_tokens} tokens")

        # Compact
        session_mgr.compact_session(session.id)
        session = session_mgr.get_session(session.id)

        print(f"After compaction: {len(session.events)} events, {session.total_tokens} tokens")
        if session.compacted_summary:
            print(f"Summary: {session.compacted_summary[:80]}...")


def demo_persistence():
    """Demonstrate saving and loading state"""
    print_section("6. PERSISTENCE")

    import os
    import tempfile

    # Create and populate memory manager
    memory_mgr = MemoryManager()
    memory_mgr.add_memory(Memory(
        content="Test memory for persistence",
        memory_type=MemoryType.DECLARATIVE
    ))

    # Save to file
    print_subsection("Saving State")
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        filepath = f.name

    memory_mgr.save_to_file(filepath)
    print(f"Saved to: {filepath}")

    # Load from file
    print_subsection("Loading State")
    loaded_mgr = MemoryManager.load_from_file(filepath)
    print(f"Loaded {len(loaded_mgr.memories)} memories")

    # Verify
    for mem in loaded_mgr.memories.values():
        print(f"  - {mem.content}")

    # Cleanup
    os.unlink(filepath)
    print("Cleanup complete")


def main():
    """Run all demos"""
    print("\n" + "="*60)
    print(" A2A MEMORY LAYER - DEMONSTRATION")
    print(" Based on Google's Context Engineering Whitepaper")
    print("="*60)

    # Run demos
    demo_basic_memory_operations()
    demo_session_management()
    demo_a2a_integration()
    demo_context_assembly()
    demo_compaction_strategies()
    demo_persistence()

    print_section("DEMO COMPLETE")
    print("""
Key Concepts Demonstrated:
1. Memory Types: Declarative (facts) and Procedural (workflows)
2. Memory Organization: Collections with semantic search
3. Session Management: Short-term context with compaction
4. A2A Integration: Cross-agent memory sharing
5. Context Assembly: Combining memories + session for LLM prompts
6. Persistence: Save/load memory state

This memory layer enables A2A agents to:
- Remember facts across sessions
- Share knowledge with other agents
- Maintain conversation context efficiently
- Assemble relevant context for responses
""")


if __name__ == "__main__":
    main()