import { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  Sparkles,
  Zap,
  Layers,
  Microscope,
  X,
  Loader2,
  Clock,
  ChevronRight,
  FileText,
  Search,
} from 'lucide-react';
import { researchApi } from '../api/client';
import { useToast } from '../components/common/Toast';
import { formatRelative, formatDate, truncate } from '../lib/utils';
import StatusBadge from '../components/common/StatusBadge';

const SUGGESTIONS = [
  { label: 'Future of AI agents', query: 'Analyze the future of AI agents and autonomous multi-agent systems in enterprise software.' },
  { label: 'Cloud provider comparison', query: 'Compare leading cloud computing providers (AWS, Azure, GCP) on pricing, AI services, and enterprise readiness.' },
  { label: 'EV market outlook', query: 'Analyze the global electric vehicle market, key players, battery trends, and growth outlook through 2030.' },
  { label: 'Generative AI in healthcare', query: 'Explore recent developments in generative AI applications for healthcare, diagnostics, and drug discovery.' },
];

const DEPTH_OPTIONS = [
  { value: 'quick', label: 'Quick', desc: 'Fast overview', icon: Zap, iterations: 1, subtasks: 2 },
  { value: 'standard', label: 'Standard', desc: 'Balanced depth', icon: Layers, iterations: 2, subtasks: 4 },
  { value: 'comprehensive', label: 'Comprehensive', desc: 'Deep analysis', icon: Microscope, iterations: 3, subtasks: 6 },
];

export default function HomePage() {
  const navigate = useNavigate();
  const location = useLocation();
  const toast = useToast();
  const [query, setQuery] = useState('');
  const [depth, setDepth] = useState('standard');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [recent, setRecent] = useState([]);
  const [recentLoading, setRecentLoading] = useState(true);

  // Load recent sessions
  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        const data = await researchApi.listSessions(5);
        if (mounted) setRecent(Array.isArray(data) ? data : []);
      } catch {
        // ignore - backend may be offline
      } finally {
        if (mounted) setRecentLoading(false);
      }
    })();
    return () => { mounted = false; };
  }, []);

  const depthConfig = DEPTH_OPTIONS.find((d) => d.value === depth) || DEPTH_OPTIONS[1];

  const handleSubmit = async (e) => {
    e?.preventDefault();
    const trimmed = query.trim();
    if (trimmed.length < 3) {
      setError('Please enter a research question (at least 3 characters).');
      return;
    }
    setError('');
    setSubmitting(true);
    try {
      const res = await researchApi.startResearch({
        query: trimmed,
        max_iterations: depthConfig.iterations,
        max_subtasks: depthConfig.subtasks,
      });
      toast.success('Your multi-agent research session has started.', 'Research started');
      navigate(`/research/${res.session_id}`);
    } catch (err) {
      const msg = err?.response?.data?.detail || err.message || 'Failed to start research.';
      setError(msg);
      toast.error(msg);
    } finally {
      setSubmitting(false);
    }
  };

  const handleSuggestion = (text) => {
    setQuery(text);
    setError('');
  };

  return (
    <div className="space-y-8 pb-8">
      {/* Hero / Input */}
      <section className="relative overflow-hidden rounded-3xl border border-[#1f2a3d] bg-[#111827]">
        {/* Background decoration */}
        <div className="absolute inset-0 pointer-events-none" aria-hidden="true">
          <div className="absolute -top-24 -right-24 h-72 w-72 rounded-full bg-[#6d8cff]/10 blur-3xl" />
          <div className="absolute -bottom-32 -left-16 h-72 w-72 rounded-full bg-[#8b7cff]/10 blur-3xl" />
          <div className="absolute top-0 left-0 right-0 h-px bg-gradient-to-r from-transparent via-[#6d8cff]/40 to-transparent" />
        </div>

        <div className="relative px-6 py-10 sm:px-10 sm:py-14 lg:px-14 lg:py-16">
          <div className="max-w-3xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-[#2a3a55] bg-[#0f1522]/80 px-3 py-1 text-[11px] font-medium text-[#a9b9d4] mb-6">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
              Multi-agent research, grounded in real sources
            </div>

            <h1 className="font-display text-4xl sm:text-5xl lg:text-[56px] font-semibold tracking-tight leading-[1.08] text-[#f5f7fb]">
              Research smarter.
              <span className="block text-gradient">Discover deeper.</span>
            </h1>
            <p className="mt-5 text-base sm:text-lg text-[#9aa7bc] max-w-2xl leading-relaxed">
              Ask a complex question. A team of specialized AI agents will plan the work, gather sources, analyze findings, verify claims, and deliver a structured research report.
            </p>
          </div>

          {/* Research input */}
          <form onSubmit={handleSubmit} className="mt-10 max-w-4xl">
            <div className="rounded-2xl border border-[#28344a] bg-[#0c121d]/80 backdrop-blur-sm shadow-2xl shadow-black/20 overflow-hidden focus-within:border-[#6d8cff]/60 focus-within:shadow-[0_0_0_1px_rgba(109,140,255,0.25),0_20px_50px_rgba(0,0,0,0.35)] transition-all duration-200">
              <div className="relative">
                <textarea
                  value={query}
                  onChange={(e) => { setQuery(e.target.value); if (error) setError(''); }}
                  placeholder="What would you like to research today?"
                  rows={3}
                  className="w-full bg-transparent px-5 pt-5 pb-3 text-[15px] text-[#eef2f8] placeholder-[#5f6f87] resize-none focus:outline-none leading-relaxed"
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) handleSubmit(e);
                  }}
                />
                {query && (
                  <button
                    type="button"
                    onClick={() => { setQuery(''); setError(''); }}
                    className="absolute top-4 right-4 p-1.5 rounded-md text-[#6b7a91] hover:text-[#eef2f8] hover:bg-[#1a2336] transition-colors"
                    aria-label="Clear input"
                  >
                    <X className="h-4 w-4" />
                  </button>
                )}
              </div>

              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 px-4 py-3 border-t border-[#1e293b] bg-[#0a101a]/50">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-[11px] text-[#6b7a91] font-medium mr-1 hidden sm:inline">Depth</span>
                  <div className="inline-flex items-center gap-1 p-1 rounded-lg bg-[#141c2b] border border-[#202a3d]">
                    {DEPTH_OPTIONS.map((opt) => {
                      const Icon = opt.icon;
                      const active = depth === opt.value;
                      return (
                        <button
                          key={opt.value}
                          type="button"
                          onClick={() => setDepth(opt.value)}
                          className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition-all ${
                            active
                              ? 'bg-[#24314a] text-[#eef2f8] shadow-sm'
                              : 'text-[#7f8da3] hover:text-[#d7e1f3]'
                          }`}
                          title={opt.desc}
                          aria-pressed={active}
                        >
                          <Icon className={`h-3.5 w-3.5 ${active ? 'text-[#8da2ff]' : ''}`} />
                          <span>{opt.label}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div className="flex items-center gap-3">
                  <span className="text-[11px] text-[#5f6f87] hidden md:inline">
                    <kbd className="font-sans px-1.5 py-0.5 rounded bg-[#182235] border border-[#26324a] text-[#8a96aa]">Ctrl</kbd>
                    <span className="mx-1">+</span>
                    <kbd className="font-sans px-1.5 py-0.5 rounded bg-[#182235] border border-[#26324a] text-[#8a96aa]">Enter</kbd>
                  </span>
                  <button
                    type="submit"
                    disabled={submitting || query.trim().length < 3}
                    className="inline-flex items-center gap-2 rounded-xl bg-[#6d8cff] hover:bg-[#7c98ff] disabled:bg-[#2a3550] disabled:text-[#6b7a91] text-white px-5 py-2.5 text-sm font-semibold transition-all duration-150 shadow-lg shadow-[#6d8cff]/20 disabled:shadow-none min-w-[140px] justify-center"
                  >
                    {submitting ? (
                      <>
                        <Loader2 className="h-4 w-4 animate-spin" />
                        Starting...
                      </>
                    ) : (
                      <>
                        <Sparkles className="h-4 w-4" />
                        Start Research
                      </>
                    )}
                  </button>
                </div>
              </div>
            </div>

            {error && (
              <div className="mt-3 rounded-xl bg-rose-500/10 border border-rose-500/20 px-4 py-3 text-sm text-rose-300 flex items-start gap-2">
                <span className="mt-0.5 h-1.5 w-1.5 rounded-full bg-rose-400 shrink-0" />
                <span>{error}</span>
              </div>
            )}
          </form>

          {/* Suggestions */}
          <div className="mt-6 flex flex-wrap items-center gap-2">
            <span className="text-xs text-[#6b7a91] mr-1">Try:</span>
            {SUGGESTIONS.map((s) => (
              <button
                key={s.label}
                type="button"
                onClick={() => handleSuggestion(s.query)}
                className="inline-flex items-center gap-1.5 rounded-full border border-[#24324a] bg-[#121a2a]/80 hover:bg-[#182338] hover:border-[#344764] px-3 py-1.5 text-xs text-[#aab7cc] hover:text-[#eef2f8] transition-colors"
              >
                <Search className="h-3 w-3 text-[#6b7a91]" />
                {s.label}
              </button>
            ))}
          </div>
        </div>
      </section>

      {/* How it works / Agent pipeline teaser */}
      <section className="grid grid-cols-1 md:grid-cols-5 gap-3">
        {[
          { icon: Sparkles, name: 'Plan', desc: 'Breaks your question into focused research tasks', color: '#a78bfa' },
          { icon: Search, name: 'Research', desc: 'Gathers evidence from across the web', color: '#60a5fa' },
          { icon: Layers, name: 'Analyze', desc: 'Synthesizes findings and key insights', color: '#22d3ee' },
          { icon: FileText, name: 'Verify', desc: 'Checks claims against collected sources', color: '#34d399' },
          { icon: ArrowRight, name: 'Report', desc: 'Delivers a structured, citable report', color: '#f59e0b' },
        ].map((step, i) => {
          const Icon = step.icon;
          return (
            <div key={step.name} className="relative rounded-2xl border border-[#1c2740] bg-[#111827]/70 px-4 py-4">
              <div className="flex items-center gap-3 mb-2">
                <div
                  className="h-8 w-8 rounded-lg flex items-center justify-center"
                  style={{ backgroundColor: `${step.color}14`, color: step.color }}
                >
                  <Icon className="h-4 w-4" />
                </div>
                <span className="text-[10px] font-mono text-[#5f6f87]">0{i + 1}</span>
              </div>
              <div className="text-sm font-medium text-[#eef2f8]">{step.name}</div>
              <p className="text-[11px] text-[#7f8da3] mt-1 leading-relaxed">{step.desc}</p>
            </div>
          );
        })}
      </section>

      {/* Recent sessions */}
      <section className="space-y-4">
        <div className="flex items-center justify-between gap-4">
          <div>
            <h2 className="text-lg font-semibold text-[#f3f6fb] tracking-tight">Recent research</h2>
            <p className="text-sm text-[#7f8da3] mt-0.5">Pick up where you left off.</p>
          </div>
          <button
            onClick={() => navigate('/history')}
            className="inline-flex items-center gap-1.5 text-sm text-[#9aa7bc] hover:text-[#eef2f8] transition-colors"
          >
            View all
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>

        {recentLoading ? (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {[1, 2, 3].map((i) => (
              <div key={i} className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5 space-y-3">
                <div className="skeleton h-4 w-3/4" />
                <div className="skeleton h-3 w-full" />
                <div className="skeleton h-3 w-1/2" />
              </div>
            ))}
          </div>
        ) : recent.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-[#26324a] bg-[#0f1522]/40 px-6 py-10 text-center">
            <div className="mx-auto h-11 w-11 rounded-xl bg-[#182235] border border-[#24324a] flex items-center justify-center text-[#6b7a91] mb-3">
              <Clock className="h-5 w-5" />
            </div>
            <p className="text-sm font-medium text-[#dce4f2]">No research sessions yet</p>
            <p className="text-xs text-[#7f8da3] mt-1">Your recent research will appear here once you start your first session.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {recent.map((s) => (
              <button
                key={s.id}
                onClick={() => navigate(`/research/${s.id}`)}
                className="group text-left rounded-2xl border border-[#1f2a3d] bg-[#121826] hover:bg-[#151d2e] hover:border-[#2a3852] p-5 transition-all duration-150"
              >
                <div className="flex items-start justify-between gap-3 mb-3">
                  <StatusBadge status={s.status} />
                  <span className="text-[11px] text-[#6b7a91] whitespace-nowrap">{formatRelative(s.created_at || s.updated_at)}</span>
                </div>
                <h3 className="text-sm font-medium text-[#eef2f8] leading-snug line-clamp-2 group-hover:text-white">
                  {s.query || 'Untitled research'}
                </h3>
                <div className="mt-4 flex items-center justify-between text-[11px] text-[#6f7d92]">
                  <span className="inline-flex items-center gap-1.5">
                    <Clock className="h-3 w-3" />
                    {formatDate(s.created_at)}
                  </span>
                  <span className="inline-flex items-center gap-1 text-[#8a96aa] group-hover:text-[#a9bcff] transition-colors">
                    Open
                    <ArrowRight className="h-3 w-3" />
                  </span>
                </div>
              </button>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
