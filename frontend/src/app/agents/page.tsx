"use client"

import { useState, useEffect, useRef, useCallback } from 'react'
import { Send, Bot, User, Zap, Brain, MessageSquare, Settings, Database, Activity, Users, Play, GripVertical } from 'lucide-react'
import Link from 'next/link'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Badge } from "@/components/ui/badge"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Separator } from "@/components/ui/separator"

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:5001'

interface Message {
  id: string
  role: 'user' | 'agent'
  content: string
  timestamp: Date
}

interface Memory {
  id: string
  content: string
  type: string
  confidence: number
  created_at: string
}

interface AgentStatus {
  ollama_connected: boolean
  current_model: string
  max_context_tokens: number
  available_models: string[]
}

const agents = [
  {
    id: 'concierge',
    name: 'Alex',
    role: 'Concierge Agent',
    description: 'Helpful customer service and general assistance',
    color: 'blue',
    icon: MessageSquare
  },
  {
    id: 'order',
    name: 'Sam',
    role: 'Order Management Agent',
    description: 'Handle orders, inventory, shipping, and returns',
    color: 'green',
    icon: Database
  },
  {
    id: 'support',
    name: 'Jordan',
    role: 'Technical Support Agent',
    description: 'Technical troubleshooting and system diagnostics',
    color: 'purple',
    icon: Settings
  }
]

export default function AgentsPage() {
  const [selectedAgent, setSelectedAgent] = useState(agents[0])
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [memories, setMemories] = useState<Memory[]>([])
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [agentStatus, setAgentStatus] = useState<AgentStatus | null>(null)
  const [isDemoMode, setIsDemoMode] = useState(false)
  const [demoStatus, setDemoStatus] = useState('')
  const [leftPanelWidth, setLeftPanelWidth] = useState(320) // Default 320px
  const [isResizing, setIsResizing] = useState(false)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const scrollAreaRef = useRef<HTMLDivElement>(null)
  const containerRef = useRef<HTMLDivElement>(null)

  const scrollToBottom = () => {
    setTimeout(() => {
      if (messagesEndRef.current) {
        messagesEndRef.current.scrollIntoView({ behavior: "smooth", block: "nearest" })
      }
    }, 100)
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages])

  useEffect(() => {
    fetchLLMStatus()
    fetchMemories()
  }, [selectedAgent])

  const fetchLLMStatus = async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/api/llm/status`)
      const data = await response.json()
      setAgentStatus(data)
    } catch (error) {
      console.error('Failed to fetch LLM status:', error)
    }
  }

  const fetchMemories = async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/api/agents/${selectedAgent.id}/memories`)
      const data = await response.json()
      setMemories(data.memories || [])
    } catch (error) {
      console.error('Failed to fetch memories:', error)
    }
  }

  const sendMessage = async () => {
    if (!input.trim() || isLoading) return

    const userMessage: Message = {
      id: Date.now().toString(),
      role: 'user',
      content: input.trim(),
      timestamp: new Date()
    }

    setMessages(prev => [...prev, userMessage])
    setInput('')
    setIsLoading(true)

    try {
      const response = await fetch(`${API_BASE_URL}/api/agents/${selectedAgent.id}/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          message: userMessage.content,
          session_id: sessionId,
          user_id: 'user'
        }),
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.error || 'Failed to send message')
      }

      const agentMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: 'agent',
        content: data.response,
        timestamp: new Date()
      }

      setMessages(prev => [...prev, agentMessage])

      if (data.session_id && !sessionId) {
        setSessionId(data.session_id)
      }

      // Refresh memories if new ones were stored
      if (data.memories_stored && data.memories_stored.length > 0) {
        fetchMemories()
      }

    } catch (error) {
      console.error('Error sending message:', error)
      const errorMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: 'agent',
        content: `Error: ${error instanceof Error ? error.message : 'Failed to process message'}`,
        timestamp: new Date()
      }
      setMessages(prev => [...prev, errorMessage])
    } finally {
      setIsLoading(false)
    }
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage()
    }
  }

  // Resizable panel functionality
  const handleMouseDown = useCallback((e: React.MouseEvent) => {
    e.preventDefault()
    setIsResizing(true)
  }, [])

  const handleMouseMove = useCallback((e: MouseEvent) => {
    if (!isResizing || !containerRef.current) return

    const containerRect = containerRef.current.getBoundingClientRect()
    const newWidth = e.clientX - containerRect.left
    const minWidth = 250
    const maxWidth = Math.min(600, containerRect.width * 0.5)

    setLeftPanelWidth(Math.min(maxWidth, Math.max(minWidth, newWidth)))
  }, [isResizing])

  const handleMouseUp = useCallback(() => {
    setIsResizing(false)
  }, [])

  useEffect(() => {
    if (isResizing) {
      document.addEventListener('mousemove', handleMouseMove)
      document.addEventListener('mouseup', handleMouseUp)
      document.body.style.cursor = 'col-resize'
      document.body.style.userSelect = 'none'
    } else {
      document.removeEventListener('mousemove', handleMouseMove)
      document.removeEventListener('mouseup', handleMouseUp)
      document.body.style.cursor = ''
      document.body.style.userSelect = ''
    }

    return () => {
      document.removeEventListener('mousemove', handleMouseMove)
      document.removeEventListener('mouseup', handleMouseUp)
      document.body.style.cursor = ''
      document.body.style.userSelect = ''
    }
  }, [isResizing, handleMouseMove, handleMouseUp])

  const demoScenarios = [
    {
      title: "Customer Order Issue",
      task: "A customer is reporting that their recent order hasn't arrived and they're asking for a refund. They previously mentioned preferring email communication and are a premium member."
    },
    {
      title: "Technical Support Case",
      task: "A customer's account login is failing after a password reset. They need help accessing their order history and have upcoming deliveries scheduled."
    },
    {
      title: "Product Return & Exchange",
      task: "A customer wants to return a defective product and exchange it for a different model. They've had previous quality issues and mentioned being environmentally conscious."
    },
    {
      title: "Service Escalation",
      task: "A VIP customer is escalating a complaint about delayed shipping and poor customer service experience. They're threatening to cancel their premium subscription."
    }
  ]

  const runCollaborationDemo = async (task: string) => {
    setIsDemoMode(true)
    setDemoStatus('Starting multi-agent collaboration...')

    try {
      const response = await fetch(`${API_BASE_URL}/api/agents/collaborate`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ task }),
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.error || 'Failed to start collaboration')
      }

      setDemoStatus(`Collaboration completed! Session: ${data.session_id}`)

      // Add demo results as messages
      const demoMessages: Message[] = [
        {
          id: Date.now().toString(),
          role: 'agent',
          content: `🤖 **Multi-Agent Collaboration Results**\n\n**Task:** ${task}\n\n**Alex (Coordinator):** ${data.responses.alex_coordination}\n\n**Sam (Order Management):** ${data.responses.sam_analysis}\n\n**Jordan (Technical Support):** ${data.responses.jordan_technical}\n\n**Final Coordinated Response:** ${data.responses.final_response}\n\n*${data.memories_shared} memories shared • ${data.logs_generated} log entries created*`,
          timestamp: new Date()
        }
      ]

      setMessages(prev => [...prev, ...demoMessages])
      fetchMemories() // Refresh memories after collaboration

    } catch (error) {
      console.error('Demo collaboration failed:', error)
      setDemoStatus(`Demo failed: ${error instanceof Error ? error.message : 'Unknown error'}`)
    } finally {
      setTimeout(() => {
        setIsDemoMode(false)
        setDemoStatus('')
      }, 3000)
    }
  }

  const getAgentColorClass = (color: string) => {
    const colorMap = {
      blue: 'border-blue-500 bg-blue-500/10',
      green: 'border-green-500 bg-green-500/10',
      purple: 'border-purple-500 bg-purple-500/10'
    }
    return colorMap[color as keyof typeof colorMap] || 'border-blue-500 bg-blue-500/10'
  }

  const getIconColorClass = (color: string) => {
    const colorMap = {
      blue: 'text-blue-400',
      green: 'text-green-400',
      purple: 'text-purple-400'
    }
    return colorMap[color as keyof typeof colorMap] || 'text-blue-400'
  }

  return (
    <div className="h-screen bg-gradient-to-br from-slate-900 via-blue-900 to-slate-900 overflow-hidden">
      <div className="h-full flex flex-col">
        {/* Header */}
        <div className="flex-shrink-0 px-4 py-4 border-b border-slate-700/50">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-bold text-white mb-2">A2A Intelligent Agents</h1>
              <p className="text-blue-200 text-sm">Chat with AI agents powered by Ollama and enhanced with memory</p>
            </div>
            <Link href="/logs">
              <Button variant="outline" className="border-slate-600 hover:bg-slate-700 text-white">
                <Activity className="h-4 w-4 mr-2" />
                View Logs
              </Button>
            </Link>
          </div>
        </div>

        {/* Mobile Agent Selector */}
        <div className="lg:hidden p-4 border-b border-slate-700/50">
          <Card className="bg-slate-800/50 border-slate-700">
            <CardContent className="p-3">
              <div className="flex items-center gap-2">
                <selectedAgent.icon className={`h-4 w-4 ${getIconColorClass(selectedAgent.color)}`} />
                <span className="text-white text-sm font-medium">{selectedAgent.name}</span>
                <span className="text-slate-400 text-xs">({selectedAgent.role})</span>
              </div>
            </CardContent>
          </Card>
        </div>

        <div
          ref={containerRef}
          className="flex-1 flex flex-col lg:flex-row gap-0 p-4 min-h-0 overflow-hidden"
        >
          {/* Agent Selection & Status - Resizable Left Panel */}
          <div
            className="h-full min-h-0 flex-shrink-0 lg:block hidden"
            style={{ width: `${leftPanelWidth}px` }}
          >
            <ScrollArea className="h-full w-full">
              <div className="flex flex-col gap-3 pr-2 pb-4 w-full max-w-full">
            {/* Agent Selection */}
            <Card className="bg-slate-800/50 border-slate-700 flex-shrink-0 w-full min-w-0 max-w-full overflow-hidden">
              <CardHeader className="pb-3">
                <CardTitle className="text-white flex items-center gap-2 text-sm font-medium">
                  <Bot className="h-4 w-4 text-blue-400" />
                  Select Agent
                </CardTitle>
              </CardHeader>
              <CardContent className="pt-0 space-y-2">
                {agents.map((agent) => {
                  const IconComponent = agent.icon
                  return (
                    <Card
                      key={agent.id}
                      className={`cursor-pointer transition-all duration-200 ${
                        selectedAgent.id === agent.id
                          ? getAgentColorClass(agent.color)
                          : 'bg-slate-700/30 border-slate-600 hover:bg-slate-700/50'
                      }`}
                      onClick={() => setSelectedAgent(agent)}
                    >
                      <CardContent className="p-3">
                        <div className="flex items-center gap-2 mb-2">
                          <IconComponent className={`h-4 w-4 ${getIconColorClass(agent.color)} flex-shrink-0`} />
                          <div className="min-w-0 flex-1">
                            <h3 className="text-white font-medium text-sm leading-tight">{agent.name}</h3>
                            <p className="text-xs text-slate-300 leading-tight">{agent.role}</p>
                          </div>
                        </div>
                        <p className="text-xs text-slate-400 leading-relaxed">{agent.description}</p>
                      </CardContent>
                    </Card>
                  )
                })}
              </CardContent>
            </Card>

            {/* Demo Scenarios */}
            <Card className="bg-slate-800/50 border-slate-700 flex-shrink-0 w-full max-w-full overflow-hidden">
              <CardHeader className="pb-3">
                <CardTitle className="text-white flex items-center gap-2 text-sm font-medium">
                  <Users className="h-4 w-4 text-green-400" />
                  Multi-Agent Demo
                </CardTitle>
                <CardDescription className="text-slate-400 text-xs">
                  Real-world collaboration scenarios
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-2">
                {demoScenarios.map((scenario, index) => (
                  <Button
                    key={index}
                    onClick={() => runCollaborationDemo(scenario.task)}
                    disabled={isDemoMode || isLoading}
                    variant="outline"
                    className="w-full max-w-full text-left p-2 h-auto border-slate-600 hover:bg-slate-700/50 text-white overflow-hidden"
                  >
                    <div className="flex items-center gap-2 w-full min-w-0">
                      <Play className="h-3 w-3 text-green-400 flex-shrink-0" />
                      <div className="text-xs min-w-0 flex-1">
                        <div className="font-medium truncate">{scenario.title}</div>
                        <div className="text-slate-400 text-xs mt-1 line-clamp-2">
                          {scenario.task.slice(0, 50)}...
                        </div>
                      </div>
                    </div>
                  </Button>
                ))}
                {isDemoMode && (
                  <div className="text-center p-3 bg-green-500/10 rounded-lg border border-green-500/30">
                    <div className="animate-spin h-4 w-4 border-2 border-green-400 border-t-transparent rounded-full mx-auto mb-2"></div>
                    <p className="text-green-300 text-xs">{demoStatus}</p>
                  </div>
                )}
              </CardContent>
            </Card>

            {/* LLM Status */}
            <Card className="bg-slate-800/50 border-slate-700 flex-shrink-0 w-full max-w-full overflow-hidden">
              <CardHeader className="pb-3">
                <CardTitle className="text-white flex items-center gap-2 text-sm font-medium">
                  <Brain className="h-4 w-4 text-purple-400" />
                  LLM Status
                </CardTitle>
              </CardHeader>
              <CardContent className="pt-0">
                {agentStatus ? (
                  <div className="space-y-2 text-sm">
                    <div className="flex items-center justify-between">
                      <span className="text-slate-300">Connection:</span>
                      <Badge className={agentStatus.ollama_connected ? 'bg-green-500 text-white border-green-600 text-xs px-2 py-1' : 'bg-red-500 text-white border-red-600 text-xs px-2 py-1'} variant="outline">
                        {agentStatus.ollama_connected ? 'Connected' : 'Disconnected'}
                      </Badge>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-slate-300">Model:</span>
                      <span className="text-white text-sm">{agentStatus.current_model}</span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-slate-300">Context:</span>
                      <span className="text-white text-sm">{agentStatus.max_context_tokens?.toLocaleString()}</span>
                    </div>
                  </div>
                ) : (
                  <p className="text-slate-400 text-xs">Loading...</p>
                )}
              </CardContent>
            </Card>

            {/* Recent Memories */}
            <Card className="bg-slate-800/50 border-slate-700 flex-shrink-0 w-full max-w-full overflow-hidden">
              <CardHeader className="pb-2 flex-shrink-0">
                <CardTitle className="text-white flex items-center gap-2 text-sm font-medium">
                  <Zap className="h-4 w-4 text-yellow-400" />
                  Recent Memories
                </CardTitle>
                <CardDescription className="text-slate-400 text-xs">
                  Latest extracted memories
                </CardDescription>
              </CardHeader>
              <CardContent className="pt-0">
                <div className="max-h-48 overflow-y-auto">
                  <div className="space-y-1.5">
                    {memories.slice(0, 8).map((memory) => (
                      <div key={memory.id} className="bg-slate-700/30 rounded-lg p-2 border border-slate-600/30">
                        <p className="text-white text-xs mb-1.5 leading-tight line-clamp-2">{memory.content}</p>
                        <div className="flex items-center justify-between">
                          <Badge variant="outline" className="text-xs text-white py-0 px-1 bg-slate-600/20 border-slate-500 h-4">
                            {memory.type}
                          </Badge>
                          <span className="text-xs text-slate-400 font-medium">
                            {(memory.confidence * 100).toFixed(0)}%
                          </span>
                        </div>
                      </div>
                    ))}
                    {memories.length === 0 && (
                      <div className="text-center py-8">
                        <p className="text-slate-400 text-xs">No memories yet</p>
                        <p className="text-slate-500 text-xs mt-1">Start chatting to build memory</p>
                      </div>
                    )}
                  </div>
                </div>
              </CardContent>
            </Card>
              </div>
            </ScrollArea>
          </div>

          {/* Resizable Divider - Desktop Only */}
          <div
            className="hidden lg:block w-1 bg-slate-600/50 hover:bg-blue-500/50 cursor-col-resize transition-colors duration-200 group relative mx-2"
            onMouseDown={handleMouseDown}
          >
            <div className="absolute inset-y-0 -left-1 -right-1 flex items-center justify-center">
              <GripVertical className="h-4 w-4 text-slate-400 group-hover:text-blue-400 transition-colors" />
            </div>
          </div>

          {/* Chat Interface */}
          <div className="flex-1 flex flex-col min-h-0 min-w-0 max-w-full overflow-hidden">
            <Card className="bg-slate-800/50 border-slate-700 flex-1 flex flex-col min-h-0 overflow-hidden">
              <CardHeader className="pb-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <div className={`h-8 w-8 rounded-full flex items-center justify-center ${getAgentColorClass(selectedAgent.color)}`}>
                      <selectedAgent.icon className={`h-4 w-4 ${getIconColorClass(selectedAgent.color)}`} />
                    </div>
                    <div>
                      <CardTitle className="text-white text-sm font-medium">{selectedAgent.name}</CardTitle>
                      <CardDescription className="text-slate-400 text-xs">{selectedAgent.role}</CardDescription>
                    </div>
                  </div>
                  {sessionId && (
                    <Badge className='bg-slate-700 text-white border-slate-600 text-xs px-2 py-1' variant="outline">
                      Session: <span className="font-mono">{sessionId.slice(0, 8)}...</span>
                    </Badge>
                  )}
                </div>
              </CardHeader>

              <Separator className="bg-slate-700" />

              {/* Messages */}
              <CardContent className="flex-1 p-0 min-h-0">
                <ScrollArea ref={scrollAreaRef} className="h-full p-4">
                  <div className="space-y-4">
                    {messages.length === 0 && (
                      <div className="text-center text-slate-400 py-8">
                        <Bot className="h-8 w-8 mx-auto mb-3 opacity-50" />
                        <p className="text-sm">Start a conversation with {selectedAgent.name}</p>
                        <p className="text-xs mt-2 opacity-75">Try: "Remember that I prefer email updates"</p>
                      </div>
                    )}

                    {messages.map((message) => (
                      <div
                        key={message.id}
                        className={`flex items-start gap-3 ${
                          message.role === 'user' ? 'flex-row-reverse' : 'flex-row'
                        }`}
                      >
                        <div className={`h-8 w-8 rounded-full flex items-center justify-center flex-shrink-0 ${
                          message.role === 'user'
                            ? 'bg-blue-500'
                            : getAgentColorClass(selectedAgent.color)
                        }`}>
                          {message.role === 'user' ? (
                            <User className="h-4 w-4 text-white" />
                          ) : (
                            <selectedAgent.icon className={`h-4 w-4 ${getIconColorClass(selectedAgent.color)}`} />
                          )}
                        </div>

                        <div className={`flex flex-col gap-1 max-w-[80%] ${
                          message.role === 'user' ? 'items-end' : 'items-start'
                        }`}>
                          <div className={`rounded-lg px-4 py-2 ${
                            message.role === 'user'
                              ? 'bg-blue-600 text-white'
                              : 'bg-slate-700 text-white'
                          }`}>
                            <p className="whitespace-pre-wrap text-sm leading-relaxed">{message.content}</p>
                          </div>
                          <span className="text-xs text-slate-400">
                            {message.timestamp.toLocaleTimeString()}
                          </span>
                        </div>
                      </div>
                    ))}

                    {isLoading && (
                      <div className="flex items-start gap-3">
                        <div className={`h-8 w-8 rounded-full flex items-center justify-center ${getAgentColorClass(selectedAgent.color)}`}>
                          <selectedAgent.icon className={`h-4 w-4 ${getIconColorClass(selectedAgent.color)}`} />
                        </div>
                        <div className="bg-slate-700 text-white rounded-lg px-4 py-2">
                          <div className="flex items-center gap-2">
                            <div className="animate-pulse text-sm">Thinking...</div>
                            <div className="flex gap-1">
                              <div className="w-2 h-2 bg-white rounded-full animate-bounce" style={{ animationDelay: '0ms' }}></div>
                              <div className="w-2 h-2 bg-white rounded-full animate-bounce" style={{ animationDelay: '150ms' }}></div>
                              <div className="w-2 h-2 bg-white rounded-full animate-bounce" style={{ animationDelay: '300ms' }}></div>
                            </div>
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                  <div ref={messagesEndRef} />
                </ScrollArea>
              </CardContent>

              <Separator className="bg-slate-700" />

              {/* Input */}
              <CardContent className="p-4 flex-shrink-0">
                <div className="flex gap-2">
                  <Input
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    onKeyDown={handleKeyDown}
                    placeholder={`Message ${selectedAgent.name}...`}
                    disabled={isLoading}
                    className="flex-1 bg-slate-700/50 border-slate-600 text-white placeholder:text-slate-400 focus:border-blue-500 h-10 text-sm"
                  />
                  <Button
                    onClick={sendMessage}
                    disabled={!input.trim() || isLoading}
                    className="bg-blue-600 hover:bg-blue-700 text-white h-10 px-3"
                  >
                    <Send className="h-4 w-4" />
                  </Button>
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      </div>
    </div>
  )
}