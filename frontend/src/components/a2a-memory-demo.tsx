"use client"

import React, { useState, useEffect } from 'react'
import { MessageSquare, Brain, Share2, Database, ArrowRight, Users, Zap, RefreshCw, Loader2 } from 'lucide-react'
import { Button } from '@/components/ui/button'

// API configuration
const API_BASE_URL = 'http://localhost:5001/api'

// Types
interface Memory {
  id: string
  content: string
  type: string
  subtype: string
  confidence: number
  created_at: string
  tags: string[]
  source_agent_id: string
  synced?: boolean
}

interface SessionEvent {
  id: string
  timestamp: string
  type: string
  role: string
  content: string
  agent_id: string
}

interface Agent {
  id: string
  name: string
  color: string
  memories: Memory[]
  sessions: SessionEvent[]
  compactedSummary?: string
}

interface LogEntry {
  message: string
  type: string
  time: string
}

// API functions
const api = {
  async sendMessage(agentId: string, content: string) {
    const response = await fetch(`${API_BASE_URL}/agents/${agentId}/messages`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ content }),
    })
    return response.json()
  },

  async getAgentMemories(agentId: string): Promise<{ memories: Memory[] }> {
    const response = await fetch(`${API_BASE_URL}/agents/${agentId}/memories`)
    return response.json()
  },

  async getSessionEvents(agentId: string, sessionId: string) {
    const response = await fetch(`${API_BASE_URL}/agents/${agentId}/sessions/${sessionId}/events`)
    return response.json()
  },

  async syncMemories(sourceAgent: string, targetAgent: string) {
    const response = await fetch(`${API_BASE_URL}/memory/sync`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        source_agent: sourceAgent,
        target_agent: targetAgent,
      }),
    })
    return response.json()
  },

  async compactSession(agentId: string, sessionId: string) {
    const response = await fetch(`${API_BASE_URL}/agents/${agentId}/sessions/${sessionId}/compact`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
    })
    return response.json()
  },

  async getSystemStatus() {
    const response = await fetch(`${API_BASE_URL}/status`)
    return response.json()
  },
}

export default function A2AMemoryDemo() {
  const [agents, setAgents] = useState<Record<string, Agent>>({
    concierge: { id: 'concierge', name: 'Concierge Agent', color: '#3B82F6', memories: [], sessions: [] },
    order: { id: 'order', name: 'Order Agent', color: '#10B981', memories: [], sessions: [] },
    support: { id: 'support', name: 'Support Agent', color: '#8B5CF6', memories: [], sessions: [] },
  })

  const [selectedAgent, setSelectedAgent] = useState('concierge')
  const [inputMessage, setInputMessage] = useState('')
  const [isProcessing, setIsProcessing] = useState(false)
  const [logs, setLogs] = useState<LogEntry[]>([])
  const [currentSessionId, setCurrentSessionId] = useState<string | null>(null)

  const addLog = (message: string, type: string = 'info') => {
    setLogs(prev => [...prev.slice(-9), {
      message,
      type,
      time: new Date().toLocaleTimeString()
    }])
  }

  const loadAgentData = async (agentId: string) => {
    try {
      const memoriesResponse = await api.getAgentMemories(agentId)
      setAgents(prev => ({
        ...prev,
        [agentId]: {
          ...prev[agentId],
          memories: memoriesResponse.memories || []
        }
      }))
    } catch (error) {
      addLog(`❌ Error loading data for ${agentId}`, 'error')
    }
  }

  const loadSessionEvents = async (agentId: string, sessionId: string) => {
    try {
      const response = await api.getSessionEvents(agentId, sessionId)
      const events = response.events || []

      setAgents(prev => ({
        ...prev,
        [agentId]: {
          ...prev[agentId],
          sessions: events,
          compactedSummary: response.compacted_summary
        }
      }))
    } catch (error) {
      addLog(`❌ Error loading session events`, 'error')
    }
  }

  const handleSendMessage = async () => {
    if (!inputMessage.trim() || isProcessing) return

    setIsProcessing(true)
    const agentId = selectedAgent
    const message = inputMessage
    setInputMessage('')

    try {
      addLog(`📨 Sending message to ${agents[agentId].name}`, 'receive')

      const response = await api.sendMessage(agentId, message)

      if (response.error) {
        addLog(`❌ Error: ${response.error}`, 'error')
        return
      }

      setCurrentSessionId(response.session_id)

      addLog(`📝 Message processed, session: ${response.session_id.slice(0, 8)}...`, 'session')

      if (response.extracted_memories && response.extracted_memories.length > 0) {
        addLog(`🧠 Extracted ${response.extracted_memories.length} memories`, 'memory')
        response.extracted_memories.forEach((mem: any) => {
          addLog(`💾 Memory: "${mem.content.slice(0, 30)}..." (${(mem.confidence * 100).toFixed(0)}%)`, 'store')
        })
      }

      addLog(`💬 Response: ${response.response.slice(0, 50)}...`, 'response')

      // Reload agent data
      await loadAgentData(agentId)
      if (response.session_id) {
        await loadSessionEvents(agentId, response.session_id)
      }

    } catch (error) {
      addLog(`❌ Network error: ${error}`, 'error')
    } finally {
      setIsProcessing(false)
    }
  }

  const handleSyncMemories = async () => {
    if (isProcessing) return

    setIsProcessing(true)
    const sourceAgent = selectedAgent

    try {
      addLog(`🔄 Starting memory sync from ${agents[sourceAgent].name}...`, 'sync')

      const otherAgents = Object.keys(agents).filter(a => a !== sourceAgent)

      for (const targetAgent of otherAgents) {
        const response = await api.syncMemories(sourceAgent, targetAgent)

        if (response.error) {
          addLog(`❌ Sync error: ${response.error}`, 'error')
          continue
        }

        addLog(`✅ Synced ${response.synced_count} memories to ${agents[targetAgent].name}`, 'sync')

        // Reload target agent data
        await loadAgentData(targetAgent)
      }

      addLog(`🌐 Memory sync completed`, 'global')

    } catch (error) {
      addLog(`❌ Sync error: ${error}`, 'error')
    } finally {
      setIsProcessing(false)
    }
  }

  const handleCompactSession = async () => {
    if (!currentSessionId || isProcessing) return

    setIsProcessing(true)
    const agentId = selectedAgent

    try {
      addLog(`📦 Compacting session...`, 'compact')

      const response = await api.compactSession(agentId, currentSessionId)

      if (response.error) {
        addLog(`❌ Compaction error: ${response.error}`, 'error')
        return
      }

      addLog(`✂️ Compacted: ${response.before.events} → ${response.after.events} events`, 'compact')

      // Reload session events
      await loadSessionEvents(agentId, currentSessionId)

    } catch (error) {
      addLog(`❌ Compaction error: ${error}`, 'error')
    } finally {
      setIsProcessing(false)
    }
  }

  const handleReset = () => {
    setAgents({
      concierge: { id: 'concierge', name: 'Concierge Agent', color: '#3B82F6', memories: [], sessions: [] },
      order: { id: 'order', name: 'Order Agent', color: '#10B981', memories: [], sessions: [] },
      support: { id: 'support', name: 'Support Agent', color: '#8B5CF6', memories: [], sessions: [] },
    })
    setLogs([])
    setCurrentSessionId(null)
    addLog('🔄 System reset', 'info')
  }

  // Load initial data
  useEffect(() => {
    Object.keys(agents).forEach(agentId => {
      loadAgentData(agentId)
    })
    addLog('🚀 A2A Memory Demo initialized', 'info')
  }, [])

  const currentAgent = agents[selectedAgent]

  return (
    <div className="min-h-screen bg-gray-900 text-white p-4">
      <div className="max-w-6xl mx-auto">
        {/* Header */}
        <div className="text-center mb-6">
          <h1 className="text-3xl font-bold mb-2 flex items-center justify-center gap-2">
            <Brain className="w-8 h-8 text-blue-400" />
            A2A Memory Layer Demo
          </h1>
          <p className="text-gray-400">
            Real-time demonstration with Python backend integration
          </p>
          <p className="text-sm text-gray-500">
            Based on Google's Context Engineering: Sessions & Memory
          </p>
        </div>

        {/* Agent Selector */}
        <div className="flex justify-center gap-4 mb-6">
          {Object.entries(agents).map(([id, agent]) => (
            <Button
              key={id}
              onClick={() => setSelectedAgent(id)}
              variant={selectedAgent === id ? "default" : "outline"}
              className="flex items-center gap-2"
              style={{
                backgroundColor: selectedAgent === id ? agent.color : 'transparent',
                borderColor: agent.color,
                color: selectedAgent === id ? 'white' : agent.color,
              }}
            >
              <Users className="w-4 h-4" />
              {agent.name}
              <span className="text-xs bg-black bg-opacity-30 px-2 py-0.5 rounded">
                {agent.memories.length} mem
              </span>
            </Button>
          ))}
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          {/* Left: Session & Input */}
          <div className="lg:col-span-2 space-y-4">
            {/* Session View */}
            <div className="bg-gray-800 rounded-lg p-4">
              <div className="flex items-center justify-between mb-3">
                <h2 className="font-semibold flex items-center gap-2">
                  <MessageSquare className="w-5 h-5" style={{ color: currentAgent.color }} />
                  Session ({currentAgent.sessions.length} events)
                </h2>
                <Button
                  onClick={handleCompactSession}
                  disabled={isProcessing || !currentSessionId}
                  variant="outline"
                  size="sm"
                >
                  {isProcessing ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />}
                  Compact
                </Button>
              </div>

              {currentAgent.compactedSummary && (
                <div className="text-xs bg-yellow-900 bg-opacity-30 text-yellow-300 p-2 rounded mb-2">
                  {currentAgent.compactedSummary}
                </div>
              )}

              <div className="space-y-2 max-h-48 overflow-y-auto mb-3">
                {currentAgent.sessions.length === 0 ? (
                  <p className="text-gray-500 text-sm text-center py-4">No messages yet</p>
                ) : (
                  currentAgent.sessions.map((event, i) => (
                    <div
                      key={event.id}
                      className={`p-2 rounded text-sm ${
                        event.role === 'user'
                          ? 'bg-blue-900 bg-opacity-30 ml-8'
                          : 'bg-gray-700 mr-8'
                      }`}
                    >
                      <span className="text-xs text-gray-400">{event.role}:</span> {event.content}
                    </div>
                  ))
                )}
              </div>

              {/* Input */}
              <div className="flex gap-2">
                <input
                  type="text"
                  value={inputMessage}
                  onChange={(e) => setInputMessage(e.target.value)}
                  onKeyPress={(e) => e.key === 'Enter' && handleSendMessage()}
                  placeholder="Try: 'Remember that I prefer email' or 'I always use dark mode'"
                  className="flex-1 bg-gray-700 rounded px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                  disabled={isProcessing}
                />
                <Button
                  onClick={handleSendMessage}
                  disabled={isProcessing || !inputMessage.trim()}
                >
                  {isProcessing ? <Loader2 className="w-4 h-4 animate-spin" /> : 'Send'}
                </Button>
              </div>
            </div>

            {/* Memory View */}
            <div className="bg-gray-800 rounded-lg p-4">
              <div className="flex items-center justify-between mb-3">
                <h2 className="font-semibold flex items-center gap-2">
                  <Brain className="w-5 h-5" style={{ color: currentAgent.color }} />
                  Memories ({currentAgent.memories.length})
                </h2>
                <Button
                  onClick={handleSyncMemories}
                  disabled={isProcessing || currentAgent.memories.length === 0}
                  variant="outline"
                  size="sm"
                >
                  {isProcessing ? <Loader2 className="w-4 h-4 animate-spin" /> : <Share2 className="w-4 h-4" />}
                  Sync to Others
                </Button>
              </div>

              <div className="space-y-2 max-h-40 overflow-y-auto">
                {currentAgent.memories.length === 0 ? (
                  <p className="text-gray-500 text-sm text-center py-4">No memories stored</p>
                ) : (
                  currentAgent.memories.map((mem) => (
                    <div key={mem.id} className="bg-gray-700 p-2 rounded text-sm flex items-start gap-2">
                      <Database className="w-4 h-4 mt-0.5 text-gray-400 flex-shrink-0" />
                      <div className="flex-1">
                        <p>{mem.content}</p>
                        <div className="flex gap-2 mt-1 text-xs text-gray-400">
                          <span className={`px-1.5 py-0.5 rounded ${
                            mem.type === 'EXPLICIT' ? 'bg-green-900 text-green-300' : 'bg-blue-900 text-blue-300'
                          }`}>
                            {mem.type}
                          </span>
                          <span>conf: {(mem.confidence * 100).toFixed(0)}%</span>
                          {mem.synced && <span className="text-yellow-400">synced</span>}
                        </div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>

          {/* Right: Logs & Status */}
          <div className="space-y-4">
            {/* Activity Log */}
            <div className="bg-gray-800 rounded-lg p-4">
              <div className="flex items-center justify-between mb-3">
                <h2 className="font-semibold flex items-center gap-2">
                  <Zap className="w-5 h-5 text-yellow-400" />
                  Activity Log
                </h2>
                <Button
                  onClick={handleReset}
                  variant="destructive"
                  size="sm"
                >
                  Reset
                </Button>
              </div>
              <div className="space-y-1 max-h-48 overflow-y-auto font-mono text-xs">
                {logs.length === 0 ? (
                  <p className="text-gray-500 text-center py-4">Send a message to see activity</p>
                ) : (
                  logs.map((log, i) => (
                    <div key={i} className="flex gap-2">
                      <span className="text-gray-500">{log.time}</span>
                      <span>{log.message}</span>
                    </div>
                  ))
                )}
              </div>
            </div>

            {/* Agent Memory Summary */}
            <div className="bg-gray-800 rounded-lg p-4">
              <h2 className="font-semibold mb-3">Agent Memory Counts</h2>
              <div className="space-y-2">
                {Object.entries(agents).map(([id, agent]) => (
                  <div key={id} className="flex items-center gap-2">
                    <div
                      className="w-3 h-3 rounded-full"
                      style={{ backgroundColor: agent.color }}
                    />
                    <span className="text-sm flex-1">{agent.name}</span>
                    <span className="text-sm font-mono bg-gray-700 px-2 py-0.5 rounded">
                      {agent.memories.length}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            {/* Instructions */}
            <div className="bg-gray-800 rounded-lg p-4">
              <h2 className="font-semibold mb-2">How to Use:</h2>
              <ol className="list-decimal list-inside space-y-1 text-sm text-gray-400">
                <li>Select an agent (Concierge, Order, or Support)</li>
                <li>Send messages with memory hints like "Remember that I prefer email"</li>
                <li>Watch the activity log to see real memory extraction</li>
                <li>Click "Sync to Others" to share memories between agents</li>
                <li>Switch agents to see synced memories appear</li>
                <li>Use "Compact" to simulate session compaction</li>
              </ol>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}