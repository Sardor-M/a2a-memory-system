#!/usr/bin/env python3
"""
A2A Memory Layer - REST API Server
==================================

Flask server providing REST API endpoints for the A2A Memory Layer.
This enables the frontend to interact with the memory system.
"""

import sys
import os

# Add the src directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from flask import Flask, request, jsonify
from flask_cors import CORS
from datetime import datetime
import uuid
import time

from src.models import (
    Memory, MemoryType, MemorySubtype, MemoryScope, CreationMechanism
)
from src.memory_manager import MemoryManager, MemoryExtractor
from src.session_manager import SessionManager, TokenBasedCompaction
from src.a2a_integration import A2AMessage, A2ATask, SharedMemoryService
from src.llm_service import LLMService, IntelligentAgent

# Initialize Flask app
app = Flask(__name__)
CORS(app)  # Enable CORS for frontend access

# Global services (in production, use proper dependency injection)
shared_service = SharedMemoryService()
extractors = {}  # agent_id -> MemoryExtractor
llm_service = LLMService(model_name="phi4-mini", max_context_tokens=128000)  # Use available phi4-mini model
intelligent_agents = {}  # agent_id -> IntelligentAgent


def get_or_create_agent(agent_id: str):
    """Get or create an agent bridge with LLM integration"""
    if agent_id not in shared_service.bridges:
        memory_mgr = MemoryManager(max_memories=100)
        session_mgr = SessionManager(
            default_max_tokens=8000,  # Increased for 128k context
            compaction_strategy=TokenBasedCompaction(max_tokens=8000)
        )
        bridge = shared_service.register_agent(agent_id, memory_mgr, session_mgr)
        extractors[agent_id] = MemoryExtractor()

        # Create intelligent agent with LLM integration
        intelligent_agents[agent_id] = IntelligentAgent(
            agent_id=agent_id,
            llm_service=llm_service,
            memory_manager=memory_mgr,
            session_manager=session_mgr
        )
        return bridge
    return shared_service.get_bridge(agent_id)


@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat(),
        'version': '1.0.0'
    })


@app.route('/api/agents', methods=['GET'])
def list_agents():
    """List all registered agents"""
    status = shared_service.get_status()
    return jsonify({
        'agents': status['registered_agents'],
        'memory_counts': status['agent_memory_counts']
    })


@app.route('/api/agents/<agent_id>/memories', methods=['GET'])
def get_agent_memories(agent_id):
    """Get memories for a specific agent"""
    bridge = get_or_create_agent(agent_id)

    memories = []
    for memory_id, memory in bridge.memory_manager.memories.items():
        memories.append({
            'id': memory.id,
            'content': memory.content,
            'type': memory.memory_type.value,
            'subtype': memory.subtype.value,
            'scope': memory.scope.value,
            'confidence': memory.confidence,
            'created_at': memory.created_at.isoformat(),
            'tags': memory.tags,
            'source_agent_id': memory.source_agent_id
        })

    return jsonify({'memories': memories})


@app.route('/api/agents/<agent_id>/sessions', methods=['GET'])
def get_agent_sessions(agent_id):
    """Get session history for a specific agent"""
    bridge = get_or_create_agent(agent_id)

    sessions = []
    for session_id, session in bridge.session_manager.sessions.items():
        if agent_id in session.agent_ids:
            sessions.append({
                'id': session.id,
                'status': session.status,
                'created_at': session.created_at.isoformat(),
                'updated_at': session.updated_at.isoformat(),
                'agent_ids': session.agent_ids,
                'events_count': len(session.events),
                'total_tokens': session.total_tokens,
                'compaction_count': session.compaction_count
            })

    return jsonify({'sessions': sessions})


@app.route('/api/agents/<agent_id>/sessions/<session_id>/events', methods=['GET'])
def get_session_events(agent_id, session_id):
    """Get events for a specific session"""
    bridge = get_or_create_agent(agent_id)
    session = bridge.session_manager.get_session(session_id)

    if not session:
        return jsonify({'error': 'Session not found'}), 404

    events = []
    for event in session.events:
        events.append({
            'id': event.id,
            'timestamp': event.timestamp.isoformat(),
            'type': event.event_type,
            'role': event.role,
            'content': event.content,
            'agent_id': event.agent_id
        })

    return jsonify({
        'session_id': session_id,
        'events': events,
        'compacted_summary': session.compacted_summary
    })


@app.route('/api/agents/<agent_id>/messages', methods=['POST'])
def send_message(agent_id):
    """Send a message to an agent and process it with LLM"""
    data = request.get_json()

    if not data or 'content' not in data:
        return jsonify({'error': 'Message content required'}), 400

    bridge = get_or_create_agent(agent_id)
    intelligent_agent = intelligent_agents.get(agent_id)

    if not intelligent_agent:
        return jsonify({'error': 'Intelligent agent not available'}), 500

    try:
        # Process message with LLM integration (async function)
        import asyncio
        result = asyncio.run(intelligent_agent.process_message(
            message=data['content'],
            session_id=data.get('session_id'),
            user_id=data.get('user_id', 'user')
        ))

        return jsonify({
            'response': result['response'],
            'session_id': result['session_id'],
            'memories_stored': result['memories_stored'],
            'context_used': result['context_used']
        })

    except Exception as e:
        print(f"LLM processing error: {e}")
        # Fallback to simple processing
        extractor = extractors.get(agent_id, MemoryExtractor())

        # Create a simple task for the message
        task = A2ATask(
            client_agent_id="user",
            remote_agent_id=agent_id
        )

        # Create message
        msg = A2AMessage(role="user")
        msg.add_text_part(data['content'])
        task.add_message(msg)

        # Handle task (creates session)
        session_id = bridge.handle_task(task)

        # Extract memories from the message
        extracted_memories = extractor.extract_from_text(
            data['content'],
            source_agent_id=agent_id,
            session_id=session_id
        )

        # Add extracted memories
        memory_results = []
        for memory in extracted_memories:
            memory_id = bridge.memory_manager.add_memory(memory)
            memory_results.append({
                'id': memory_id,
                'content': memory.content,
                'type': memory.memory_type.value,
                'confidence': memory.confidence,
                'mechanism': memory.mechanism.value
            })

        # Generate response
        response_content = "I understand."
        if extracted_memories:
            response_content = f"Got it! I've noted: {extracted_memories[0].content[:50]}..."

        # Add response to session
        bridge.session_manager.add_message(
            session_id,
            response_content,
            role="agent",
            agent_id=agent_id
        )

        return jsonify({
            'response': response_content,
            'session_id': session_id,
            'task_id': task.id,
            'extracted_memories': memory_results,
            'fallback_mode': True
        })


@app.route('/api/agents/<agent_id>/memories/search', methods=['POST'])
def search_memories(agent_id):
    """Search memories for an agent"""
    data = request.get_json()

    if not data or 'query' not in data:
        return jsonify({'error': 'Search query required'}), 400

    bridge = get_or_create_agent(agent_id)

    results = bridge.memory_manager.search_memories(
        data['query'],
        top_k=data.get('top_k', 5)
    )

    search_results = []
    for memory, score in results:
        search_results.append({
            'memory': {
                'id': memory.id,
                'content': memory.content,
                'type': memory.memory_type.value,
                'confidence': memory.confidence,
                'tags': memory.tags
            },
            'score': score
        })

    return jsonify({
        'query': data['query'],
        'results': search_results
    })


@app.route('/api/memory/sync', methods=['POST'])
def sync_memories():
    """Sync memories between agents"""
    data = request.get_json()

    if not data or 'source_agent' not in data or 'target_agent' not in data:
        return jsonify({'error': 'Source and target agents required'}), 400

    source_agent = data['source_agent']
    target_agent = data['target_agent']

    # Ensure both agents exist
    get_or_create_agent(source_agent)
    get_or_create_agent(target_agent)

    # Sync memories
    synced_count = shared_service.sync_memories_between_agents(
        source_agent,
        target_agent
    )

    return jsonify({
        'source_agent': source_agent,
        'target_agent': target_agent,
        'synced_count': synced_count
    })


@app.route('/api/memory/broadcast', methods=['POST'])
def broadcast_memory():
    """Broadcast a memory to all agents"""
    data = request.get_json()

    if not data or 'content' not in data or 'source_agent' not in data:
        return jsonify({'error': 'Content and source agent required'}), 400

    source_agent = data['source_agent']
    get_or_create_agent(source_agent)

    # Create memory
    memory = Memory(
        content=data['content'],
        memory_type=MemoryType.DECLARATIVE,
        subtype=MemorySubtype.SEMANTIC,
        source_agent_id=source_agent,
        scope=MemoryScope.GLOBAL,
        confidence=data.get('confidence', 0.8)
    )

    # Broadcast
    broadcast_count = shared_service.broadcast_memory(source_agent, memory)

    return jsonify({
        'memory_id': memory.id,
        'broadcast_count': broadcast_count
    })


@app.route('/api/agents/<agent_id>/sessions/<session_id>/compact', methods=['POST'])
def compact_session(agent_id, session_id):
    """Compact a session"""
    bridge = get_or_create_agent(agent_id)

    # Get session before compaction
    session_before = bridge.session_manager.get_session(session_id)
    if not session_before:
        return jsonify({'error': 'Session not found'}), 404

    events_before = len(session_before.events)
    tokens_before = session_before.total_tokens

    # Compact
    compacted_session = bridge.session_manager.compact_session(session_id)
    if not compacted_session:
        return jsonify({'error': 'Compaction failed'}), 500

    return jsonify({
        'session_id': session_id,
        'before': {
            'events': events_before,
            'tokens': tokens_before
        },
        'after': {
            'events': len(compacted_session.events),
            'tokens': compacted_session.total_tokens,
            'compaction_count': compacted_session.compaction_count,
            'summary': compacted_session.compacted_summary
        }
    })


@app.route('/api/agents/<agent_id>/chat', methods=['POST'])
def agent_chat(agent_id):
    """Chat endpoint for intelligent agents"""
    data = request.get_json()

    if not data or 'message' not in data:
        return jsonify({'error': 'Message required'}), 400

    bridge = get_or_create_agent(agent_id)
    intelligent_agent = intelligent_agents.get(agent_id)

    if not intelligent_agent:
        return jsonify({'error': 'Intelligent agent not available'}), 500

    try:
        # Check Ollama connection
        if not llm_service.check_ollama_connection():
            return jsonify({
                'error': 'Ollama is not running or model not available',
                'available_models': llm_service.get_available_models()
            }), 503

        # Process message with full intelligence
        import asyncio
        result = asyncio.run(intelligent_agent.process_message(
            message=data['message'],
            session_id=data.get('session_id'),
            user_id=data.get('user_id', 'user')
        ))

        return jsonify(result)

    except Exception as e:
        return jsonify({'error': f'Chat processing failed: {str(e)}'}), 500


@app.route('/api/llm/status', methods=['GET'])
def llm_status():
    """Check LLM service status"""
    try:
        connection_ok = llm_service.check_ollama_connection()
        available_models = llm_service.get_available_models()

        return jsonify({
            'ollama_connected': connection_ok,
            'current_model': llm_service.model_name,
            'max_context_tokens': llm_service.max_context_tokens,
            'available_models': available_models
        })
    except Exception as e:
        return jsonify({
            'ollama_connected': False,
            'error': str(e)
        })


@app.route('/api/status', methods=['GET'])
def get_system_status():
    """Get overall system status"""
    status = shared_service.get_status()

    # Add more detailed stats
    total_memories = sum(status['agent_memory_counts'].values())
    total_sessions = 0

    for agent_id in status['registered_agents']:
        bridge = shared_service.get_bridge(agent_id)
        if bridge:
            total_sessions += len(bridge.session_manager.sessions)

    # Add LLM status
    llm_status_info = {}
    try:
        llm_status_info = {
            'ollama_connected': llm_service.check_ollama_connection(),
            'model': llm_service.model_name,
            'available_models': llm_service.get_available_models()
        }
    except Exception as e:
        llm_status_info = {'error': str(e)}

    return jsonify({
        'registered_agents': status['registered_agents'],
        'shared_memories_count': status['shared_memories_count'],
        'agent_memory_counts': status['agent_memory_counts'],
        'total_memories': total_memories,
        'total_sessions': total_sessions,
        'llm_service': llm_status_info,
        'timestamp': datetime.utcnow().isoformat()
    })


# Global logs storage for real-time agent communication tracking
agent_logs = []

@app.route('/api/agents/collaborate', methods=['POST'])
def agent_collaboration():
    """Trigger agents to work together on a task"""
    data = request.get_json()

    if not data or 'task' not in data:
        return jsonify({'error': 'Task description required'}), 400

    task = data['task']
    session_id = f"session_{int(time.time())}"

    # Log session start
    log_entry = {
        'id': f"log_{len(agent_logs)}",
        'timestamp': datetime.utcnow().isoformat(),
        'type': 'session_update',
        'source_agent': 'System',
        'message': f'Multi-agent collaboration session started for task: {task}',
        'session_id': session_id,
        'priority': 'medium',
        'data': {'task': task, 'agents': ['concierge', 'order', 'support']}
    }
    agent_logs.append(log_entry)

    # Simulate agent coordination
    alex_bridge = get_or_create_agent('concierge')
    sam_bridge = get_or_create_agent('order')
    jordan_bridge = get_or_create_agent('support')

    # Get intelligent agents
    alex_agent = intelligent_agents.get('concierge')
    sam_agent = intelligent_agents.get('order')
    jordan_agent = intelligent_agents.get('support')

    responses = {}

    try:
        # Generate demo responses for quick testing
        responses['alex_coordination'] = f"I'll coordinate our team to handle this customer issue: {task[:50]}... I'm analyzing the situation and will gather relevant context from our shared memories to ensure we provide comprehensive assistance."

        # Log Alex's coordination
        log_entry = {
            'id': f"log_{len(agent_logs)}",
            'timestamp': datetime.utcnow().isoformat(),
            'type': 'agent_communication',
            'source_agent': 'Alex',
            'target_agent': 'Sam, Jordan',
            'message': 'Analyzing task and coordinating team response',
            'session_id': session_id,
            'priority': 'high',
            'data': {'response_preview': responses['alex_coordination'][:100] + '...'}
        }
        agent_logs.append(log_entry)

        # Share relevant memories between agents
        sync_result = shared_service.sync_memories_between_agents('concierge', 'order')
        if sync_result > 0:
            log_entry = {
                'id': f"log_{len(agent_logs)}",
                'timestamp': datetime.utcnow().isoformat(),
                'type': 'memory_sharing',
                'source_agent': 'Alex',
                'target_agent': 'Sam',
                'message': f'Shared {sync_result} relevant memories for task coordination',
                'session_id': session_id,
                'memory_id': f"mem_sync_{int(time.time())}",
                'priority': 'high'
            }
            agent_logs.append(log_entry)

        # Sam's order management analysis
        if 'order' in task.lower() or 'shipping' in task.lower() or 'refund' in task.lower():
            responses['sam_analysis'] = f"Based on our shared customer memories, I can see this is related to order management. I'll check the customer's order history, shipping status, and process any necessary refunds or exchanges according to our policies."
        else:
            responses['sam_analysis'] = f"From an order management perspective, I'll review the customer's purchase history and account status to provide context for resolving this issue effectively."

        log_entry = {
            'id': f"log_{len(agent_logs)}",
            'timestamp': datetime.utcnow().isoformat(),
            'type': 'agent_communication',
            'source_agent': 'Sam',
            'target_agent': 'Alex',
            'message': 'Processing task with shared context from Alex',
            'session_id': session_id,
            'priority': 'medium',
            'data': {'response_preview': responses['sam_analysis'][:100] + '...'}
        }
        agent_logs.append(log_entry)

        # Jordan's technical support analysis
        if 'login' in task.lower() or 'account' in task.lower() or 'technical' in task.lower():
            responses['jordan_technical'] = f"From a technical support standpoint, I'll diagnose any account access issues, check system logs, and provide troubleshooting steps. I can also verify the customer's account security and help with password resets if needed."
        else:
            responses['jordan_technical'] = f"I'll provide technical support by checking our systems for any related issues and ensuring all customer-facing services are functioning properly for this resolution."

        log_entry = {
            'id': f"log_{len(agent_logs)}",
            'timestamp': datetime.utcnow().isoformat(),
            'type': 'agent_communication',
            'source_agent': 'Jordan',
            'target_agent': 'Alex, Sam',
            'message': 'Providing technical support analysis for collaborative task',
            'session_id': session_id,
            'priority': 'medium',
            'data': {'response_preview': responses['jordan_technical'][:100] + '...'}
        }
        agent_logs.append(log_entry)

        # Final coordinated response
        responses['final_response'] = f"Thank you for contacting us. Our team has collaborated to provide you with comprehensive assistance. Based on our analysis: {responses['sam_analysis'][:60]}... Additionally, {responses['jordan_technical'][:60]}... We're committed to resolving this issue promptly and ensuring your satisfaction with our service."

        log_entry = {
            'id': f"log_{len(agent_logs)}",
            'timestamp': datetime.utcnow().isoformat(),
            'type': 'session_update',
            'source_agent': 'Alex',
            'message': 'Multi-agent collaboration completed with coordinated response',
            'session_id': session_id,
            'priority': 'high',
            'data': {'final_response': responses['final_response'][:200] + '...'}
        }
        agent_logs.append(log_entry)

    except Exception as e:
        error_log = {
            'id': f"log_{len(agent_logs)}",
            'timestamp': datetime.utcnow().isoformat(),
            'type': 'system_event',
            'source_agent': 'System',
            'message': f'Error during collaboration: {str(e)}',
            'session_id': session_id,
            'priority': 'critical'
        }
        agent_logs.append(error_log)

    return jsonify({
        'session_id': session_id,
        'task': task,
        'agents_involved': ['Alex', 'Sam', 'Jordan'],
        'responses': responses,
        'memories_shared': sync_result if 'sync_result' in locals() else 0,
        'logs_generated': len([log for log in agent_logs if log.get('session_id') == session_id])
    })

@app.route('/api/logs', methods=['GET'])
def get_agent_logs():
    """Get real-time agent communication logs"""
    limit = request.args.get('limit', 50, type=int)
    log_type = request.args.get('type', None)

    filtered_logs = agent_logs
    if log_type and log_type != 'all':
        filtered_logs = [log for log in agent_logs if log['type'] == log_type]

    # Sort by timestamp (newest first) and limit
    sorted_logs = sorted(filtered_logs, key=lambda x: x['timestamp'], reverse=True)[:limit]

    return jsonify({
        'logs': sorted_logs,
        'total_count': len(agent_logs),
        'filtered_count': len(filtered_logs)
    })

@app.route('/api/sessions', methods=['GET'])
def get_active_sessions():
    """Get information about active agent sessions"""
    # Extract unique sessions from logs
    sessions = {}
    for log in agent_logs:
        if 'session_id' in log and log['session_id']:
            session_id = log['session_id']
            if session_id not in sessions:
                sessions[session_id] = {
                    'id': session_id,
                    'started_at': log['timestamp'],
                    'agents': set(),
                    'message_count': 0,
                    'memory_count': 0,
                    'last_activity': log['timestamp'],
                    'status': 'completed'  # For demo purposes
                }

            sessions[session_id]['last_activity'] = max(sessions[session_id]['last_activity'], log['timestamp'])
            sessions[session_id]['message_count'] += 1

            if log['type'] == 'memory_sharing':
                sessions[session_id]['memory_count'] += 1

            if log['source_agent'] and log['source_agent'] != 'System':
                sessions[session_id]['agents'].add(log['source_agent'])
            if log.get('target_agent'):
                for agent in log['target_agent'].split(', '):
                    if agent.strip():
                        sessions[session_id]['agents'].add(agent.strip())

    # Convert sets to lists for JSON serialization
    for session in sessions.values():
        session['agents'] = list(session['agents'])

    return jsonify({
        'sessions': list(sessions.values())
    })

@app.route('/api/memory/ingest', methods=['POST'])
def ingest_shared_memory():
    """Ingest shared memories for multi-agent scenarios"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400

        memory_type = data.get('type', 'declarative')
        content = data.get('content')
        metadata = data.get('metadata', {})
        scope = data.get('scope', 'shared')
        confidence = data.get('confidence', 0.95)

        if not content:
            return jsonify({'error': 'Memory content is required'}), 400

        # Create memory object
        memory_id = f"{memory_type}_{int(time.time())}"
        new_memory = {
            'id': memory_id,
            'type': memory_type,
            'content': content,
            'confidence': confidence,
            'scope': scope,
            'metadata': metadata,
            'created_at': datetime.utcnow().isoformat(),
            'source': 'manual_ingestion'
        }

        # Store in all relevant agents' memory
        all_agents = ['alex', 'sam', 'jordan', 'concierge', 'order', 'support']

        for agent_id in all_agents:
            # Get or create agent bridge
            bridge = get_or_create_agent(agent_id)

            # Create memory object
            memory = Memory(
                content=content,
                memory_type=MemoryType.PROCEDURAL if memory_type.lower() == 'procedural' else MemoryType.DECLARATIVE,
                scope=MemoryScope.SHARED,
                confidence=confidence,
                mechanism=CreationMechanism.SYSTEM
            )

            # Add to agent's memory
            bridge.memory_manager.add_memory(memory)

        # Log the ingestion
        log_entry = {
            'id': f"log_{len(agent_logs)}",
            'timestamp': datetime.utcnow().isoformat(),
            'type': 'memory_ingestion',
            'source_agent': 'System',
            'target_agent': 'All Agents',
            'message': f'Shared memory ingested: {memory_type} - {content[:100]}...',
            'session_id': f"ingestion_{int(time.time())}",
            'priority': 'medium',
            'data': {'memory_id': memory_id, 'type': memory_type, 'scope': scope}
        }
        agent_logs.append(log_entry)

        return jsonify({
            'success': True,
            'memory_id': memory_id,
            'message': f'Memory ingested successfully across {len(all_agents)} agents',
            'agents_updated': all_agents
        })

    except Exception as e:
        return jsonify({'error': f'Failed to ingest memory: {str(e)}'}), 500

@app.route('/api/memory/demo/prepare', methods=['POST'])
def prepare_demo_memories():
    """Prepare shared memories for the customer order demo scenario"""
    try:
        demo_memories = [
            {
                'type': 'entity',
                'content': 'Premium customer CUST001: Email communication preference, expedited service eligibility, active account status, previous quality concerns',
                'confidence': 0.95,
                'scope': 'shared',
                'metadata': {
                    'customer_id': 'CUST001',
                    'tier': 'premium',
                    'contact_pref': 'email',
                    'account_status': 'active',
                    'concerns': ['quality', 'shipping_delays']
                }
            },
            {
                'type': 'procedural',
                'content': 'Premium customer order refund workflow: 1) Verify order status and tracking 2) Check premium refund eligibility 3) Process expedited refund within 48h 4) Send email confirmation 5) Follow up within 24h',
                'confidence': 0.98,
                'scope': 'shared',
                'metadata': {
                    'workflow_id': 'premium_refund_process',
                    'steps': 5,
                    'sla': '48h_refund_24h_followup',
                    'required_communication': 'email'
                }
            },
            {
                'type': 'declarative',
                'content': 'Company refund policy: Premium members eligible for expedited refunds within 48 hours. All premium customer interactions require email notifications. No phone calls unless specifically requested.',
                'confidence': 0.99,
                'scope': 'shared',
                'metadata': {
                    'policy_type': 'refund_policy',
                    'applies_to': 'premium_members',
                    'response_time': '48h',
                    'communication_rule': 'email_mandatory'
                }
            },
            {
                'type': 'episodic',
                'content': 'Previous customer interaction: CUST001 experienced shipping delay 3 months ago, resolved with expedited replacement and satisfaction survey score of 4/5. Customer appreciated email-only communication.',
                'confidence': 0.87,
                'scope': 'shared',
                'metadata': {
                    'interaction_date': '3_months_ago',
                    'issue_type': 'shipping_delay',
                    'resolution': 'expedited_replacement',
                    'satisfaction_score': 4,
                    'communication_success': 'email_preferred'
                }
            },
            {
                'type': 'skill',
                'content': 'Customer service escalation protocol: For premium customers experiencing multiple issues, coordinate between order management and technical support teams. Always confirm resolution via customer preferred communication channel.',
                'confidence': 0.92,
                'scope': 'shared',
                'metadata': {
                    'skill_category': 'escalation_management',
                    'applies_to': 'premium_customers',
                    'coordination_required': True,
                    'follow_communication_pref': True
                }
            }
        ]

        ingested_memories = []
        all_agents = ['alex', 'sam', 'jordan', 'concierge', 'order', 'support']

        for memory_data in demo_memories:
            memory_id = f"{memory_data['type']}_demo_{int(time.time())}_{len(ingested_memories)}"

            # Store in all agents' memory
            for agent_id in all_agents:
                # Get or create agent bridge
                bridge = get_or_create_agent(agent_id)

                # Create memory object
                memory = Memory(
                    content=memory_data['content'],
                    memory_type=MemoryType.PROCEDURAL if memory_data['type'].lower() == 'procedural' else MemoryType.DECLARATIVE,
                    scope=MemoryScope.SHARED,
                    confidence=memory_data['confidence'],
                    mechanism=CreationMechanism.SYSTEM
                )

                # Add to agent's memory
                bridge.memory_manager.add_memory(memory)

            ingested_memories.append({
                'id': memory_id,
                'type': memory_data['type'],
                'content': memory_data['content'][:100] + '...'
            })

        # Log the demo preparation
        log_entry = {
            'id': f"log_{len(agent_logs)}",
            'timestamp': datetime.utcnow().isoformat(),
            'type': 'demo_preparation',
            'source_agent': 'System',
            'target_agent': 'All Agents',
            'message': f'Customer order demo memories prepared: {len(demo_memories)} shared memories ingested',
            'session_id': f"demo_prep_{int(time.time())}",
            'priority': 'high',
            'data': {'memories_count': len(demo_memories), 'scenario': 'customer_order_refund'}
        }
        agent_logs.append(log_entry)

        return jsonify({
            'success': True,
            'message': 'Demo memories prepared successfully',
            'memories_ingested': len(demo_memories),
            'agents_updated': all_agents,
            'memories': ingested_memories
        })

    except Exception as e:
        return jsonify({'error': f'Failed to prepare demo memories: {str(e)}'}), 500

# Error handlers
@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Not found'}), 404


@app.errorhandler(500)
def internal_error(error):
    return jsonify({'error': 'Internal server error'}), 500


if __name__ == '__main__':
    print("Starting A2A Memory Layer API Server...")
    print("Available endpoints:")
    print("- GET  /api/health")
    print("- GET  /api/agents")
    print("- GET  /api/agents/{agent_id}/memories")
    print("- GET  /api/agents/{agent_id}/sessions")
    print("- POST /api/agents/{agent_id}/messages")
    print("- POST /api/agents/{agent_id}/chat (LLM-powered)")
    print("- POST /api/agents/{agent_id}/memories/search")
    print("- POST /api/memory/sync")
    print("- POST /api/memory/broadcast")
    print("- GET  /api/llm/status")
    print("- GET  /api/status")
    print("- POST /api/agents/collaborate (Real-world demo)")
    print("- GET  /api/logs (Agent communication logs)")
    print("- GET  /api/sessions (Active sessions)")
    print("- POST /api/memory/ingest (Manual memory ingestion)")
    print("- POST /api/memory/demo/prepare (Demo memory preparation)")
    print("\nServer starting on http://localhost:5001")

    app.run(host='0.0.0.0', port=5001, debug=True)