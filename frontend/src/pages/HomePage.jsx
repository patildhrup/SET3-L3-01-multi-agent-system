import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  Bot,
  Cpu,
  Database,
  FileText,
  GitBranch,
  History,
  LayoutDashboard,
  Loader2,
  Play,
  Search,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { researchApi } from '../api/client';

const AGENTS = [
  {
    step: '01',
    name: 'Orchestrator Agent',
    icon: Sparkles,
    desc: 'Decomposes complex questions into parallelizable subtasks and manages conditional verification loops.',
  },
  {
    step: '02',
    name: 'Research Agent',
    icon: Search,
    desc: 'Executes concurrent Tavily web searches, deduplicates URLs, ranks credibility, and indexes into ChromaDB.',
  },
  {
    step: '03',
    name: 'Analysis Agent',
    icon: Cpu,
    desc: 'Synthesizes gathered evidence into trends, pros/cons, and research gaps without external web calls.',
  },
  {
    step: '04',
    name: 'Fact Checker Agent',
    icon: ShieldCheck,
    desc: 'Validates every claim against source evidence and vector context, triggering follow-up research when needed.',
  },
  {
    step: '05',
    name: 'Report Generator',
    icon: FileText,
    desc: 'Compiles an 11-section publication-grade report with citations and exports to Markdown & PDF.',
  },
];

const HIGHLIGHTS = [
  {
    icon: GitBranch,
    title: 'LangGraph StateGraph',
    desc: 'Typed shared state with conditional verification loops, retry limits, and timeout protection.',
  },
  {
    icon: Database,
    title: 'Supabase + ChromaDB',
    desc: 'Structured session tracking in PostgreSQL paired with local persistent Hugging Face vector retrieval.',
  },
  {
    icon: ShieldCheck,
    title: 'Evidence-First Verification',
    desc: 'Claims are never marked Verified without supporting evidence and preserved source URLs.',
  },
  {
    icon: Bot,
    title: 'Real-Time SSE Monitoring',
    desc: 'Live streaming of agent transitions, task progress, token usage, and execution timelines.',
  },
];

export default function HomePage() {
  const navigate = useNavigate();
  const [query, setQuery] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const handleQuickStart = async (e) => {
    e.preventDefault();
    if (!query.trim() || query.trim().length < 3) {
      setError('Enter a research topic (at least 3 characters) to begin.');
      return;
    }
    setError('');
    setSubmitting(true);
    try {
      const res = await researchApi.startResearch({
        query: query.trim(),
        max_iterations: 2,
        max_subtasks: 4,
      });
      navigate(`/research/${res.session_id}`);
    } catch (err) {
      setError(err?.response?.data?.detail || err.message || 'Failed to start research.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-10">
      {/* Hero Section */}
      <section className="rounded-3xl bg-gradient-to-br from-slate-900 via-slate-900 to-indigo-950/60 border border-slate-800 p-6 md:p-10 shadow-2xl space-y-6">
        <div className="inline-flex items-center gap-2 rounded-full bg-indigo-500/15 border border-indigo-500/30 px-3.5 py-1 text-xs font-medium text-indigo-300">
          <Sparkles className="h-3.5 w-3.5" />
          Production Multi-Agent AI Research System
        </div>

        <div className="space-y-3 max-w-3xl">
          <h1 className="text-3xl md:text-4xl font-bold text-white tracking-tight leading-tight">
            Autonomous Multi-Agent Research, Fact-Checking &amp; Report Generation
          </h1>
          <p className="text-sm md:text-base text-slate-300 leading-relaxed">
            Ask any complex question. Five specialized LangGraph agents plan subtasks, search the web in parallel via
            Tavily, index evidence in ChromaDB, verify every factual claim, and deliver a cited 11-section report.
          </p>
        </div>

        {/* Quick Start Input */}
        <form onSubmit={handleQuickStart} className="space-y-3 max-w-3xl">
          <div className="flex flex-col sm:flex-row gap-3">
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="What would you like to research? e.g., State of agentic AI frameworks in 2026..."
              className="flex-1 rounded-xl bg-slate-950/90 border border-slate-700 px-4 py-3 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500"
            />
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 px-5 py-3 text-sm font-semibold text-white transition-colors cursor-pointer shrink-0"
            >
              {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
              Start Research
            </button>
          </div>
          {error && (
            <div className="rounded-lg bg-rose-500/10 border border-rose-500/30 px-3.5 py-2 text-xs text-rose-300">
              {error}
            </div>
          )}
        </form>

        <div className="flex flex-wrap items-center gap-3 pt-1">
          <Link
            to="/dashboard"
            className="inline-flex items-center gap-2 rounded-xl bg-slate-800 hover:bg-slate-700 px-4 py-2 text-xs font-semibold text-white transition-colors"
          >
            <LayoutDashboard className="h-4 w-4 text-indigo-400" />
            Open Dashboard
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
          <Link
            to="/history"
            className="inline-flex items-center gap-2 rounded-xl bg-slate-900/80 border border-slate-700 hover:bg-slate-800 px-4 py-2 text-xs font-semibold text-slate-200 transition-colors"
          >
            <History className="h-4 w-4 text-slate-400" />
            Browse History &amp; Reports
          </Link>
        </div>
      </section>

      {/* 5-Agent Pipeline */}
      <section className="space-y-4">
        <div>
          <h2 className="text-lg font-bold text-white">Five Specialized Agents</h2>
          <p className="text-xs text-slate-400">Coordinated end-to-end by a cyclic LangGraph StateGraph</p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-5 gap-3.5">
          {AGENTS.map((agent) => {
            const Icon = agent.icon;
            return (
              <div
                key={agent.step}
                className="rounded-2xl bg-slate-900 border border-slate-800 p-4 space-y-2.5 hover:border-indigo-500/40 transition-colors"
              >
                <div className="flex items-center justify-between">
                  <div className="h-8 w-8 rounded-lg bg-indigo-500/15 border border-indigo-500/30 flex items-center justify-center text-indigo-400">
                    <Icon className="h-4 w-4" />
                  </div>
                  <span className="text-xs font-mono text-slate-500">{agent.step}</span>
                </div>
                <div className="text-sm font-semibold text-white">{agent.name}</div>
                <p className="text-xs text-slate-400 leading-relaxed">{agent.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Platform Highlights */}
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {HIGHLIGHTS.map((item) => {
          const Icon = item.icon;
          return (
            <div key={item.title} className="rounded-2xl bg-slate-900/70 border border-slate-800 p-5 space-y-2">
              <Icon className="h-5 w-5 text-indigo-400" />
              <div className="text-sm font-semibold text-white">{item.title}</div>
              <p className="text-xs text-slate-400 leading-relaxed">{item.desc}</p>
            </div>
          );
        })}
      </section>
    </div>
  );
}
