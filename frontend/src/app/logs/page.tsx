"use client"

import { useState, useEffect, useRef } from 'react'
import { Activity, Zap, MessageSquare, Share2, Database, Clock, Users, ArrowRight, Cpu, MemoryStick, Filter, Play, Pause, RotateCcw, ArrowLeft } from 'lucide-react'
import Link from 'next/link'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Separator } from "@/components/ui/separator"

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:5001'

// Time component to prevent hydration errors
const TimeDisplay = ({ date, isMounted }: { date: Date | string; isMounted: boolean }) => {
  if (!isMounted) {
    return <span>--:--:--</span>
  }

  try {
    const d = typeof date === 'string' ? new Date(date) : date

    // Validate that we have a valid date
    if (!d || isNaN(d.getTime())) {
      return <span>--:--:--</span>
    }

    return <span>{d.toLocaleTimeString('en-US', {
      hour12: true,
      hour: 'numeric',
      minute: '2-digit',
      second: '2-digit'
    })}</span>
  } catch (error) {
    console.error('Error formatting time:', error)
    return <span>--:--:--</span>
  }
}

interface LogEntry {
  id: string
  timestamp: Date
  type: 'agent_communication' | 'memory_sharing' | 'session_update' | 'system_event'
  source_agent: string
  target_agent?: string
  message: string
  data?: any
  session_id?: string
  memory_id?: string
  priority: 'low' | 'medium' | 'high' | 'critical'
}

interface SessionInfo {
  id: string
  agents: string[]
  status: 'active' | 'paused' | 'completed'
  started_at: string
  message_count: number
  memory_count: number
}

interface AgentStats {
  id: string
  name: string
  messages_sent: number
  messages_received: number
  memories_created: number
  memories_shared: number
  status: 'active' | 'idle' | 'busy'
  last_activity: string
}

const mockLogs: LogEntry[] = [
  {
    id: '1',
    timestamp: new Date(),
    type: 'agent_communication',
    source_agent: 'Alex',
    target_agent: 'Sam',
    message: 'Requesting user preference data for order processing',
    session_id: 'ses_abc123',
    priority: 'medium'
  },
  {
    id: '2',
    timestamp: new Date(Date.now() - 30000),
    type: 'memory_sharing',
    source_agent: 'Alex',
    target_agent: 'Jordan',
    message: 'Shared customer communication preference: email updates',
    memory_id: 'mem_xyz789',
    session_id: 'ses_abc123',
    priority: 'high'
  },
  {
    id: '3',
    timestamp: new Date(Date.now() - 60000),
    type: 'session_update',
    source_agent: 'System',
    message: 'New multi-agent session initialized',
    session_id: 'ses_abc123',
    priority: 'low'
  }
]

const mockSessions: SessionInfo[] = [
  {
    id: 'ses_abc123',
    agents: ['Alex', 'Sam', 'Jordan'],
    status: 'active',
    started_at: new Date(Date.now() - 300000).toISOString(),
    message_count: 15,
    memory_count: 8
  }
]

const mockAgentStats: AgentStats[] = [
  {
    id: 'concierge',
    name: 'Alex',
    messages_sent: 12,
    messages_received: 8,
    memories_created: 5,
    memories_shared: 3,
    status: 'active',
    last_activity: new Date(Date.now() - 15000).toISOString()
  },
  {
    id: 'order',
    name: 'Sam',
    messages_sent: 6,
    messages_received: 9,
    memories_created: 3,
    memories_shared: 4,
    status: 'busy',
    last_activity: new Date(Date.now() - 5000).toISOString()
  },
  {
    id: 'support',
    name: 'Jordan',
    messages_sent: 4,
    messages_received: 7,
    memories_created: 2,
    memories_shared: 2,
    status: 'idle',
    last_activity: new Date(Date.now() - 120000).toISOString()
  }
]

export default function LogsPage() {
  const [logs, setLogs] = useState<LogEntry[]>([])
  const [sessions, setSessions] = useState<SessionInfo[]>([])
  const [agentStats, setAgentStats] = useState<AgentStats[]>(mockAgentStats)
  const [isLiveMode, setIsLiveMode] = useState(true)
  const [filter, setFilter] = useState<'all' | 'agent_communication' | 'memory_sharing' | 'session_update' | 'system_event'>('all')
  const [isMounted, setIsMounted] = useState(false)
  const logsEndRef = useRef<HTMLDivElement>(null)

  const scrollToBottom = () => {
    logsEndRef.current?.scrollIntoView({ behavior: "smooth" })
  }

  useEffect(() => {
    setIsMounted(true)
  }, [])

  useEffect(() => {
    scrollToBottom()
  }, [logs])

  useEffect(() => {
    fetchLogs()
    fetchSessions()
  }, [])

  useEffect(() => {
    if (!isLiveMode) return

    // Fetch real data every 3 seconds when in live mode
    const interval = setInterval(() => {
      fetchLogs()
      fetchSessions()
    }, 3000)

    return () => clearInterval(interval)
  }, [isLiveMode])

  const fetchLogs = async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/api/logs?limit=100&type=${filter === 'all' ? '' : filter}`)
      const data = await response.json()

      if (response.ok) {
        const formattedLogs = data.logs.map((log: any) => ({
          ...log,
          timestamp: new Date(log.timestamp)
        }))
        setLogs(formattedLogs)
      }
    } catch (error) {
      console.error('Failed to fetch logs:', error)
    }
  }

  const fetchSessions = async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/api/sessions`)
      const data = await response.json()

      if (response.ok) {
        setSessions(data.sessions || [])
      }
    } catch (error) {
      console.error('Failed to fetch sessions:', error)
    }
  }

  // Refetch logs when filter changes
  useEffect(() => {
    fetchLogs()
  }, [filter])

  const getLogIcon = (type: LogEntry['type']) => {
    switch (type) {
      case 'agent_communication': return <MessageSquare className="h-4 w-4" />
      case 'memory_sharing': return <Share2 className="h-4 w-4" />
      case 'session_update': return <Users className="h-4 w-4" />
      case 'system_event': return <Cpu className="h-4 w-4" />
    }
  }

  const getLogColor = (type: LogEntry['type']) => {
    switch (type) {
      case 'agent_communication': return 'text-blue-400'
      case 'memory_sharing': return 'text-green-400'
      case 'session_update': return 'text-purple-400'
      case 'system_event': return 'text-orange-400'
    }
  }

  const getPriorityColor = (priority: LogEntry['priority']) => {
    switch (priority) {
      case 'low': return 'bg-gray-500/20 text-gray-300 border-gray-500'
      case 'medium': return 'bg-blue-500/20 text-blue-300 border-blue-500'
      case 'high': return 'bg-yellow-500/20 text-yellow-300 border-yellow-500'
      case 'critical': return 'bg-red-500/20 text-red-300 border-red-500'
    }
  }

  const getAgentStatusColor = (status: AgentStats['status']) => {
    switch (status) {
      case 'active': return 'bg-green-500/20 text-green-300 border-green-500'
      case 'busy': return 'bg-yellow-500/20 text-yellow-300 border-yellow-500'
      case 'idle': return 'bg-gray-500/20 text-gray-300 border-gray-500'
    }
  }

  const filteredLogs = filter === 'all' ? logs : logs.filter(log => log.type === filter)

  return (
    <div className="h-screen bg-gradient-to-br from-slate-900 via-indigo-900 to-slate-900 overflow-hidden">
      <div className="h-full flex flex-col">
        {/* Header */}
        <div className="flex-shrink-0 px-6 py-4 border-b border-slate-700/50">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-4">
              <Link href="/agents">
                <Button variant="outline" className="border-slate-600 hover:bg-slate-700 text-white">
                  <ArrowLeft className="h-4 w-4 mr-2" />
                  Back to Agents
                </Button>
              </Link>
              <div>
                <h1 className="text-2xl font-bold text-white mb-2">Agent Communication Logs</h1>
                <p className="text-indigo-200 text-sm">Real-time monitoring of agent interactions, memory sharing, and session management</p>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <Button
                onClick={() => setIsLiveMode(!isLiveMode)}
                variant={isLiveMode ? "default" : "outline"}
                className={`${isLiveMode ? 'bg-green-600 hover:bg-green-700' : 'border-slate-600 hover:bg-slate-700'} text-white`}
              >
                {isLiveMode ? <Pause className="h-4 w-4 mr-2" /> : <Play className="h-4 w-4 mr-2" />}
                {isLiveMode ? 'Live' : 'Paused'}
              </Button>
              <Button
                onClick={() => setLogs([])}
                variant="outline"
                className="border-slate-600 hover:bg-slate-700 text-white"
              >
                <RotateCcw className="h-4 w-4 mr-2" />
                Clear
              </Button>
            </div>
          </div>
        </div>

        <div className="flex-1 grid grid-cols-1 lg:grid-cols-4 gap-6 p-6 min-h-0">
          {/* Left Sidebar - Stats & Controls */}
          <div className="lg:col-span-1 min-h-0">
            <ScrollArea className="h-full">
              <div className="flex flex-col gap-4 pr-2">
                {/* Live Sessions */}
                <Card className="bg-slate-800/50 border-slate-700">
                  <CardHeader className="pb-3">
                    <CardTitle className="text-white flex items-center gap-2 text-sm font-medium">
                      <Activity className="h-4 w-4 text-green-400" />
                      Active Sessions
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    {sessions.map((session) => (
                      <div key={session.id} className="bg-slate-700/30 rounded-lg p-3 border border-slate-600/30">
                        <div className="flex items-center justify-between mb-2">
                          <Badge className={session.status === 'active' ? 'bg-green-500/20 text-green-300 border-green-500' : 'bg-gray-500/20 text-gray-300 border-gray-500'}>
                            {session.status}
                          </Badge>
                          <span className="text-xs text-slate-400 font-mono">{session.id.slice(0, 8)}...</span>
                        </div>
                        <div className="flex items-center gap-2 text-xs text-slate-300 mb-2">
                          <Users className="h-3 w-3" />
                          <span>{session.agents.join(', ')}</span>
                        </div>
                        <div className="grid grid-cols-2 gap-2 text-xs">
                          <div className="text-slate-400">
                            <MessageSquare className="h-3 w-3 inline mr-1" />
                            {session.message_count}
                          </div>
                          <div className="text-slate-400">
                            <MemoryStick className="h-3 w-3 inline mr-1" />
                            {session.memory_count}
                          </div>
                        </div>
                      </div>
                    ))}
                  </CardContent>
                </Card>

                {/* Agent Statistics */}
                <Card className="bg-slate-800/50 border-slate-700">
                  <CardHeader className="pb-3">
                    <CardTitle className="text-white flex items-center gap-2 text-sm font-medium">
                      <Database className="h-4 w-4 text-blue-400" />
                      Agent Statistics
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    {agentStats.map((agent) => (
                      <div key={agent.id} className="bg-slate-700/30 rounded-lg p-3 border border-slate-600/30">
                        <div className="flex items-center justify-between mb-2">
                          <span className="text-white text-sm font-medium">{agent.name}</span>
                          <Badge className={getAgentStatusColor(agent.status)}>
                            {agent.status}
                          </Badge>
                        </div>
                        <div className="grid grid-cols-2 gap-2 text-xs text-slate-400">
                          <div>Sent: {agent.messages_sent}</div>
                          <div>Received: {agent.messages_received}</div>
                          <div>Created: {agent.memories_created}</div>
                          <div>Shared: {agent.memories_shared}</div>
                        </div>
                        <div className="text-xs text-slate-500 mt-2">
                          Last: <TimeDisplay date={agent.last_activity} isMounted={isMounted} />
                        </div>
                      </div>
                    ))}
                  </CardContent>
                </Card>

                {/* Log Filters */}
                <Card className="bg-slate-800/50 border-slate-700">
                  <CardHeader className="pb-3">
                    <CardTitle className="text-white flex items-center gap-2 text-sm font-medium">
                      <Filter className="h-4 w-4 text-purple-400" />
                      Log Filters
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2">
                    {[
                      { key: 'all', label: 'All Events', icon: Activity },
                      { key: 'agent_communication', label: 'Communications', icon: MessageSquare },
                      { key: 'memory_sharing', label: 'Memory Sharing', icon: Share2 },
                      { key: 'session_update', label: 'Sessions', icon: Users },
                      { key: 'system_event', label: 'System Events', icon: Cpu }
                    ].map((filterOption) => (
                      <Button
                        key={filterOption.key}
                        onClick={() => setFilter(filterOption.key as any)}
                        variant={filter === filterOption.key ? "default" : "ghost"}
                        className={`w-full justify-start text-xs ${
                          filter === filterOption.key
                            ? 'bg-indigo-600 hover:bg-indigo-700'
                            : 'text-slate-300 hover:bg-slate-700'
                        }`}
                      >
                        <filterOption.icon className="h-3 w-3 mr-2" />
                        {filterOption.label}
                      </Button>
                    ))}
                  </CardContent>
                </Card>
              </div>
            </ScrollArea>
          </div>

          {/* Main Logs Area */}
          <div className="lg:col-span-3 flex flex-col min-h-0">
            <Card className="bg-slate-800/50 border-slate-700 flex-1 flex flex-col min-h-0">
              <CardHeader className="pb-3 flex-shrink-0">
                <div className="flex items-center justify-between">
                  <CardTitle className="text-white text-sm font-medium">
                    Event Stream
                    {isLiveMode && (
                      <Badge className="ml-2 bg-green-500/20 text-green-300 border-green-500 animate-pulse">
                        LIVE
                      </Badge>
                    )}
                  </CardTitle>
                  <div className="text-xs text-slate-400">
                    {filteredLogs.length} events
                  </div>
                </div>
              </CardHeader>

              <Separator className="bg-slate-700" />

              <CardContent className="flex-1 p-0 min-h-0">
                <ScrollArea className="h-full">
                  <div className="p-4 space-y-3">
                    {filteredLogs.map((log) => (
                      <div key={log.id} className="bg-slate-700/20 rounded-lg p-4 border border-slate-600/20 hover:bg-slate-700/30 transition-colors">
                        <div className="flex items-start gap-3">
                          <div className={`p-2 rounded-full bg-slate-600/30 ${getLogColor(log.type)} flex-shrink-0`}>
                            {getLogIcon(log.type)}
                          </div>

                          <div className="flex-1 min-w-0">
                            <div className="flex items-center gap-2 mb-2">
                              <span className="text-white text-sm font-medium">{log.source_agent}</span>
                              {log.target_agent && (
                                <>
                                  <ArrowRight className="h-3 w-3 text-slate-400" />
                                  <span className="text-slate-300 text-sm">{log.target_agent}</span>
                                </>
                              )}
                              <Badge className={getPriorityColor(log.priority)}>
                                {log.priority}
                              </Badge>
                            </div>

                            <p className="text-slate-200 text-sm leading-relaxed mb-3">{log.message}</p>

                            <div className="flex items-center gap-4 text-xs text-slate-400">
                              <div className="flex items-center gap-1">
                                <Clock className="h-3 w-3" />
                                <TimeDisplay date={log.timestamp} isMounted={isMounted} />
                              </div>
                              {log.session_id && (
                                <div className="flex items-center gap-1">
                                  <Users className="h-3 w-3" />
                                  {log.session_id.slice(0, 8)}...
                                </div>
                              )}
                              {log.memory_id && (
                                <div className="flex items-center gap-1">
                                  <MemoryStick className="h-3 w-3" />
                                  {log.memory_id.slice(0, 8)}...
                                </div>
                              )}
                            </div>
                          </div>
                        </div>
                      </div>
                    ))}
                    <div ref={logsEndRef} />
                  </div>
                </ScrollArea>
              </CardContent>
            </Card>
          </div>
        </div>
      </div>
    </div>
  )
}