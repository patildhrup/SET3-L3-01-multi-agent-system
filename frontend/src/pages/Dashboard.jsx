import { useEffect, useMemo, useState, useRef } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Clock,
  FileText,
  Loader2,
  Plus,
  Search,
  Sparkles,
  Zap,
  Layers,
  Microscope,
  X,
  AlertCircle,
  TrendingUp,
} from 'lucide-react';
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis, CartesianGrid } from 'recharts';
import { reportsApi, researchApi } from '../api/client';
import StatusBadge from '../components/common/StatusBadge';
import EmptyState from '../components/common/EmptyState';
import { CardSkeleton } from '../components/common/Skeleton';
import { useToast } from '../components/common/Toast';
import { formatRelative, formatDuration, truncate } from '../lib/utils';

const DEPTH_OPTIONS = [
  { value: 'quick', label: 'Quick', desc: '1 iteration · 2 subtasks', icon: Zap, iterations: 1, subtasks: 2 },
  { value: 'standard', label: 'Standard', desc: '2 iterations · 4 subtasks', icon: Layers, iterations: 2, subtasks: 4 },
  { value: 'comprehensive', label: 'Comprehensive', desc: '3 iterations · 6 subtasks', icon: Microscope, iterations: 3, subtasks: 6 },
];

export default function Dashboard() {
  const navigate = useNavigate();
  const location = useLocation();
  const toast = useToast();
  const textareaRef = useRef(null);

  const [query, setQuery] = useState('');
  const [depth, setDepth] = useState('standard');
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState('');

  const [sessions, setSessions] = useState([]);
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');

  const depthConfig = useMemo(() => DEPTH_OPTIONS.find((d) => d.value === depth) || DEPTH_OPTIONS[1], [depth]);

  const loadData = async () => {
    setLoadError('');
    try {
      const [sessData, repData] = await Promise.all([
        researchApi.listSessions(30),
        reportsApi.listReports(30),
      ]);
      setSessions(Array.isArray(sessData) ? sessData : []);
      setReports(Array.isArray(repData) ? repData : []);
    } catch (err) {
      setLoadError(err?.response?.data?.detail || err.message || 'Could not load dashboard data.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    const timer = setInterval(loadData, 15000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    if (location.state?.focusNew) {
      textareaRef.current?.focus();
      // clear state so it doesn't refocus on every render
      window.history.replaceState({}, document.title);
    }
  }, [location.state]);

  const handleStart = async (e) => {
    e.preventDefault();
    const trimmed = query.trim();
    if (trimmed.length < 3) {
      setFormError('Please enter a research topic (at least 3 characters).');
      return;
    }
    setFormError('');
    setSubmitting(true);
    try {
      const res = await researchApi.startResearch({
        query: trimmed,
        max_iterations: depthConfig.iterations,
        max_subtasks: depthConfig.subtasks,
      });
      toast.success('Your agents are getting to work.', 'Research started');
      navigate(`/research/${res.session_id}`);
    } catch (err) {
      const msg = err?.response?.data?.detail || err.message || 'Failed to start research.';
      setFormError(msg);
      toast.error(msg);
    } finally {
      setSubmitting(false);
    }
  };

  const stats = useMemo(() => {
    const completed = sessions.filter((s) => s.status === 'completed').length;
    const active = sessions.filter((s) => s.status === 'running' || s.status === 'pending').length;
    const failed = sessions.filter((s) => s.status === 'failed').length;
    return { total: sessions.length, completed, active, failed, reports: reports.length };
  }, [sessions, reports]);

  const chartData = useMemo(() => ([
    { name: 'Completed', value: stats.completed, fill: '#34d399' },
    { name: 'Active', value: stats.active, fill: '#6d8cff' },
    { name: 'Failed', value: stats.failed, fill: '#f87171' },
    { name: 'Reports', value: stats.reports, fill: '#fbbf24' },
  ]), [stats]);

  const recent = sessions.slice(0, 6);

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-xs font-semibold tracking-[0.16em] uppercase text-[#7f8fb0] mb-2">Workspace</p>
          <h1 className="text-2xl sm:text-3xl font-semibold text-[#f5f7fb] tracking-tight">Research Dashboard</h1>
          <p className="text-sm text-[#8a96aa] mt-1.5 max-w-2xl">
            Launch a new multi-agent investigation or pick up an existing session.
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs text-[#6f7d92]">
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#121a2a] border border-[#1f2a3d]">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
            Live data
          </span>
        </div>
      </div>

      {/* New Research */}
      <section className="rounded-2xl border border-[#1f2a3d] bg-[#121826] overflow-hidden">
        <div className="px-5 sm:px-6 py-4 border-b border-[#1c2740] flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-xl bg-[#6d8cff]/12 border border-[#6d8cff]/20 flex items-center justify-center text-[#8da2ff]">
              <Plus className="h-4.5 w-4.5" />
            </div>
            <div>
              <h2 className="text-sm font-semibold text-[#f0f4fa]">New research</h2>
              <p className="text-xs text-[#7f8da3]">Describe your question and choose a research depth.</p>
            </div>
          </div>
        </div>

        <form onSubmit={handleStart} className="p-5 sm:p-6 space-y-5">
          <div>
            <label htmlFor="research-query" className="block text-xs font-medium text-[#aab7cc] mb-2">
              Research question
            </label>
            <div className="relative">
              <textarea
                id="research-query"
                ref={textareaRef}
                rows={4}
                value={query}
                onChange={(e) => { setQuery(e.target.value); if (formError) setFormError(''); }}
                placeholder="e.g., Compare the leading vector databases for production RAG systems in 2026, including performance, pricing, and operational trade-offs."
                className="w-full rounded-xl bg-[#0d1422] border border-[#24324a] px-4 py-3.5 text-sm text-[#eef2f8] placeholder-[#5f6f87] resize-none leading-relaxed transition-colors"
              />
              {query && (
                <button
                  type="button"
                  onClick={() => { setQuery(''); setFormError(''); }}
                  className="absolute top-3 right-3 p-1.5 rounded-md text-[#6b7a91] hover:text-[#eef2f8] hover:bg-[#1a2336] transition-colors"
                  aria-label="Clear input"
                >
                  <X className="h-4 w-4" />
                </button>
              )}
            </div>
            <div className="mt-2 flex items-center justify-between text-[11px] text-[#6b7a91]">
              <span>Be specific for better results.</span>
              <span className={query.length > 1800 ? 'text-amber-400' : ''}>{query.length} / 2000</span>
            </div>
          </div>

          <div>
            <span className="block text-xs font-medium text-[#aab7cc] mb-2">Research depth</span>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              {DEPTH_OPTIONS.map((opt) => {
                const Icon = opt.icon;
                const active = depth === opt.value;
                return (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => setDepth(opt.value)}
                    className={`text-left rounded-xl border px-4 py-3 transition-all ${
                      active
                        ? 'bg-[#6d8cff]/10 border-[#6d8cff]/40 ring-1 ring-[#6d8cff]/20'
                        : 'bg-[#0f1522] border-[#22304a] hover:border-[#344764] hover:bg-[#131b2b]'
                    }`}
                    aria-pressed={active}
                  >
                    <div className="flex items-center gap-2.5">
                      <Icon className={`h-4 w-4 ${active ? 'text-[#8da2ff]' : 'text-[#7f8da3]'}`} />
                      <span className={`text-sm font-medium ${active ? 'text-[#eef2f8]' : 'text-[#c7d2e3]'}`}>{opt.label}</span>
                    </div>
                    <p className="text-[11px] text-[#7f8da3] mt-1.5 pl-6">{opt.desc}</p>
                  </button>
                );
              })}
            </div>
          </div>

          {formError && (
            <div className="rounded-xl bg-rose-500/10 border border-rose-500/20 px-4 py-3 text-sm text-rose-300 flex items-start gap-2">
              <AlertCircle className="h-4 w-4 mt-0.5 shrink-0" />
              <span>{formError}</span>
            </div>
          )}

          <div className="flex flex-col-reverse sm:flex-row sm:items-center justify-between gap-4 pt-1">
            <p className="text-[11px] text-[#6b7a91]">
              Uses the existing backend workflow. You’ll be redirected to the live workspace.
            </p>
            <button
              type="submit"
              disabled={submitting || query.trim().length < 3}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#6d8cff] hover:bg-[#7c98ff] disabled:bg-[#2a3550] disabled:text-[#6b7a91] text-white px-6 py-2.5 text-sm font-semibold transition-all shadow-lg shadow-[#6d8cff]/20 disabled:shadow-none min-w-[160px]"
            >
              {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              {submitting ? 'Starting...' : 'Start research'}
            </button>
          </div>
        </form>
      </section>

      {/* Stats */}
      <section className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard icon={Activity} label="Total sessions" value={stats.total} color="#8da2ff" loading={loading} />
        <StatCard icon={CheckCircle2} label="Completed" value={stats.completed} color="#34d399" loading={loading} />
        <StatCard icon={Clock} label="Active now" value={stats.active} color="#fbbf24" loading={loading} />
        <StatCard icon={FileText} label="Reports generated" value={stats.reports} color="#c4b5fd" loading={loading} />
      </section>

      {/* Chart + Recent */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <div className="xl:col-span-1 rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5">
          <div className="flex items-center justify-between mb-5">
            <div>
              <h3 className="text-sm font-semibold text-[#f0f4fa]">Activity overview</h3>
              <p className="text-xs text-[#7f8da3] mt-0.5">Session outcomes at a glance</p>
            </div>
            <div className="h-8 w-8 rounded-lg bg-[#182235] flex items-center justify-center text-[#7f8da3]">
              <BarChart3 className="h-4 w-4" />
            </div>
          </div>
          {loading ? (
            <div className="h-52 flex items-end gap-4 px-4">
              {[40, 65, 30, 50].map((h, i) => <div key={i} className="skeleton flex-1 rounded-t-md" style={{ height: `${h}%` }} />)}
            </div>
          ) : stats.total === 0 && stats.reports === 0 ? (
            <div className="h-52 flex flex-col items-center justify-center text-center px-4">
              <TrendingUp className="h-8 w-8 text-[#3a4762] mb-3" />
              <p className="text-sm text-[#8a96aa]">No activity yet</p>
              <p className="text-xs text-[#6b7a91] mt-1">Charts will appear after your first research run.</p>
            </div>
          ) : (
            <div className="h-52">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} barSize={36}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e2a3e" vertical={false} />
                  <XAxis dataKey="name" stroke="#6b7a91" fontSize={11} tickLine={false} axisLine={false} />
                  <YAxis stroke="#6b7a91" fontSize={11} tickLine={false} axisLine={false} allowDecimals={false} width={28} />
                  <Tooltip
                    cursor={{ fill: '#182235' }}
                    contentStyle={{ backgroundColor: '#141b2a', border: '1px solid #24324a', borderRadius: '10px', color: '#eef2f8', fontSize: '12px' }}
                    labelStyle={{ color: '#9aa7bc' }}
                  />
                  <Bar dataKey="value" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="xl:col-span-2 rounded-2xl border border-[#1f2a3d] bg-[#121826] overflow-hidden">
          <div className="px-5 py-4 border-b border-[#1c2740] flex items-center justify-between gap-4">
            <div>
              <h3 className="text-sm font-semibold text-[#f0f4fa]">Recent sessions</h3>
              <p className="text-xs text-[#7f8da3] mt-0.5">Your latest research activity</p>
            </div>
            <Link to="/history" className="inline-flex items-center gap-1.5 text-xs font-medium text-[#9aa7bc] hover:text-[#eef2f8] transition-colors">
              View all
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          {loading ? (
            <div className="p-5 space-y-3">
              {[1, 2, 3].map((i) => <div key={i} className="skeleton h-16 w-full rounded-xl" />)}
            </div>
          ) : loadError ? (
            <div className="p-5">
              <div className="rounded-xl border border-rose-500/20 bg-rose-500/5 p-4 flex items-start gap-3">
                <AlertCircle className="h-4 w-4 text-rose-400 mt-0.5 shrink-0" />
                <div>
                  <p className="text-sm text-rose-200">Could not load sessions</p>
                  <p className="text-xs text-rose-300/70 mt-0.5">{loadError}</p>
                  <button onClick={loadData} className="mt-2 text-xs text-rose-200 underline underline-offset-2">Retry</button>
                </div>
              </div>
            </div>
          ) : recent.length === 0 ? (
            <div className="p-6">
              <EmptyState
                icon={Search}
                title="No research sessions yet"
                description="Start your first investigation above. Your sessions will show up here with live status."
              />
            </div>
          ) : (
            <ul className="divide-y divide-[#1a2438]">
              {recent.map((s) => (
                <li key={s.id}>
                  <Link
                    to={`/research/${s.id}`}
                    className="flex flex-col sm:flex-row sm:items-center gap-3 px-5 py-4 hover:bg-[#151d2e] transition-colors group"
                  >
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-1.5">
                        <StatusBadge status={s.status} />
                        {s.current_agent && s.status === 'running' && (
                          <span className="text-[10px] text-[#7f8da3] capitalize">{s.current_agent.replace('_', ' ')}</span>
                        )}
                      </div>
                      <p className="text-sm text-[#e8edf6] font-medium truncate group-hover:text-white">
                        {s.query || 'Untitled research'}
                      </p>
                      <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-[#6f7d92]">
                        <span>{formatRelative(s.created_at || s.updated_at)}</span>
                        <span className="text-[#3a4762]">•</span>
                        <span>{s.progress ?? 0}% complete</span>
                        {s.duration_ms != null && (
                          <>
                            <span className="text-[#3a4762]">•</span>
                            <span>{formatDuration(s.duration_ms)}</span>
                          </>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center gap-3 sm:pl-4">
                      <div className="hidden sm:block w-24">
                        <div className="h-1.5 rounded-full bg-[#1a2438] overflow-hidden">
                          <div
                            className={`h-full rounded-full transition-all ${s.status === 'failed' ? 'bg-rose-400' : s.status === 'completed' ? 'bg-emerald-400' : 'bg-[#6d8cff]'}`}
                            style={{ width: `${Math.min(100, Math.max(0, s.progress ?? 0))}%` }}
                          />
                        </div>
                      </div>
                      <span className="inline-flex items-center gap-1 text-xs text-[#7f8da3] group-hover:text-[#a9bcff] transition-colors">
                        Open
                        <ArrowRight className="h-3.5 w-3.5" />
                      </span>
                    </div>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}

function StatCard({ icon: Icon, label, value, color, loading }) {
  return (
    <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5">
      <div className="flex items-center justify-between gap-3">
        <span className="text-xs font-medium text-[#8a96aa]">{label}</span>
        <div className="h-8 w-8 rounded-lg flex items-center justify-center" style={{ backgroundColor: `${color}12`, color }}>
          <Icon className="h-4 w-4" />
        </div>
      </div>
      <div className="mt-4 flex items-end gap-2">
        {loading ? (
          <div className="skeleton h-8 w-16" />
        ) : (
          <span className="text-3xl font-semibold text-[#f5f7fb] tracking-tight">{value}</span>
        )}
      </div>
    </div>
  );
}
