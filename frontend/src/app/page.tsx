import Link from 'next/link'
import { Bot, Brain, MessageSquare } from 'lucide-react'

export default function Home() {
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-blue-900 to-slate-900">
      <div className="container mx-auto px-4 py-16">
        <div className="text-center mb-16">
          <div className="flex items-center justify-center mb-6">
            <Brain className="h-16 w-16 text-blue-400 mr-4" />
            <h1 className="text-5xl font-bold text-white">A2A Memory Layer</h1>
          </div>
          <p className="text-xl text-blue-200 mb-8">
            Intelligent agent communication with memory systems powered by Ollama
          </p>
          <div className="flex justify-center gap-4">
            <Link
              href="/agents"
              className="bg-blue-600 hover:bg-blue-700 text-white px-8 py-3 rounded-lg font-semibold transition-colors flex items-center gap-2"
            >
              <MessageSquare className="h-5 w-5" />
              Chat with Agents
            </Link>
            <a
              href="/demo"
              className="border border-blue-500 text-blue-400 hover:bg-blue-500/10 px-8 py-3 rounded-lg font-semibold transition-colors flex items-center gap-2"
            >
              <Bot className="h-5 w-5" />
              View Demo
            </a>
          </div>
        </div>

        <div className="grid md:grid-cols-3 gap-8 max-w-6xl mx-auto">
          <div className="bg-slate-800/50 border border-slate-700 rounded-lg p-6">
            <Brain className="h-12 w-12 text-purple-400 mb-4" />
            <h3 className="text-xl font-semibold text-white mb-2">Memory-Enhanced</h3>
            <p className="text-slate-300">
              AI agents that remember conversations, preferences, and context across sessions
            </p>
          </div>

          <div className="bg-slate-800/50 border border-slate-700 rounded-lg p-6">
            <Bot className="h-12 w-12 text-green-400 mb-4" />
            <h3 className="text-xl font-semibold text-white mb-2">Ollama Powered</h3>
            <p className="text-slate-300">
              Local LLM integration with Phi-4 mini model and 128k context window
            </p>
          </div>

          <div className="bg-slate-800/50 border border-slate-700 rounded-lg p-6">
            <MessageSquare className="h-12 w-12 text-blue-400 mb-4" />
            <h3 className="text-xl font-semibold text-white mb-2">A2A Protocol</h3>
            <p className="text-slate-300">
              Agent-to-agent communication with cross-agent memory synchronization
            </p>
          </div>
        </div>

        <div className="text-center mt-16">
          <p className="text-slate-400 mb-4">
            Built on Google's Context Engineering: Sessions & Memory whitepaper
          </p>
          <div className="flex justify-center gap-8 text-sm text-slate-500">
            <span>• Declarative & Procedural Memory</span>
            <span>• Session Management</span>
            <span>• Semantic Search</span>
            <span>• Memory Compaction</span>
          </div>
        </div>
      </div>
    </div>
  )
}
