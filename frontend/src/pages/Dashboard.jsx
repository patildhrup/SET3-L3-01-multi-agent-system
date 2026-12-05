import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  CheckCircle2,
  Clock,
  FileText,
  Loader2,
  Play,
  Sparkles,
} from 'lucide-react';
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { reportsApi, researchApi } from '../api/client';

const STATUS_STYLE = {
  completed: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  running: 'bg-indigo-500/20 text-indigo-300 border-indigo-500/40',
  pending: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  failed: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
};

export default function Dashboard() {
  const navigate = useNavigate();
  const [query, setQuery] = useState('');
  const [maxIterations, setMaxIterations] = useState(2);
  const [maxSubtasks, setMaxSubtasks] = useState(4);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const [sessions, setSessions] = useState([]);
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    const fetchInitial = async () => {
      try {
        const [sessData, repData] = await Promise.all([
          researchApi.listSessions(25),
          reportsApi.listReports(25),
        ]);
        if (!active) return;
        setSessions(Array.isArray(sessData) ? sessData : []);
        setReports(Array.isArray(repData) ? repData : []);
      } catch {
        // Backend might be starting up or Supabase not configured yet
      } finally {
        if (active) setLoading(false);
      }
    };
    fetchInitial();
    const timer = setInterval(fetchInitial, 10000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);

  const handleStart = async (e) => {
    e.preventDefault();
    if (!query.trim() || query.trim().length < 3) {
      setError('Please enter a research topic (at least 3 characters).');
      return;
    }
    setError('');
    setSubmitting(true);
    try {
      const res = await researchApi.startResearch({
        query: query.trim(),
        max_iterations: Number(maxIterations),
        max_subtasks: Number(maxSubtasks),
      });
      navigate(`/research/${res.session_id}`);
    } catch (err) {
      setError(err?.response?.data?.detail || err.message || 'Failed to start research.');
    } finally {
      setSubmitting(false);
    }
  };

  const completedCount = sessions.filter((s) => s.status === 'completed').length;
  const runningCount = sessions.filter((s) => s.status === 'running' || s.status === 'pending').length;

  const chartData = [
    { name: 'Completed', count: completedCount },
    { name: 'Running', count: runningCount },
    { name: 'Failed', count: sessions.filter((s) => s.status === 'failed').length },
    { name: 'Reports', count: reports.length },
  ];

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-1">
        <h1 className="text-2xl font-bold text-white tracking-tight">Multi-Agent Research Dashboard</h1>
        <p className="text-sm text-slate-400">
          Launch autonomous multi-agent research with parallel Tavily search, ChromaDB retrieval, and claim verification.
        </p>
      </div>

      {/* Query Launch Card */}
      <form
        onSubmit={handleStart}
        className="rounded-2xl bg-slate-900 border border-slate-800 p-6 shadow-xl space-y-4"
      >
        <div className="flex items-center gap-2 text-sm font-semibold text-indigo-300">
          <Sparkles className="h-4 w-4" />
          New Research Investigation
        </div>

        <textarea
          rows={3}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="e.g., Compare enterprise adoption, latency, and cost trade-offs of LangGraph vs CrewAI in 2026..."
          className="w-full rounded-xl bg-slate-950 border border-slate-800 px-4 py-3 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500"
        />

        {error && (
          <div className="rounded-lg bg-rose-500/10 border border-rose-500/30 px-3.5 py-2 text-xs text-rose-300">
            {error}
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-4 text-xs text-slate-300">
            <label className="flex items-center gap-2">
              <span className="text-slate-400">Max Iterations</span>
              <select
                value={maxIterations}
                onChange={(e) => setMaxIterations(e.target.value)}
                className="rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-white"
              >
                {[1, 2, 3, 4].map((n) => (
                  <option key={n} value={n}>
                    {n}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex items-center gap-2">
              <span className="text-slate-400">Parallel Subtasks</span>
              <select
                value={maxSubtasks}
                onChange={(e) => setMaxSubtasks(e.target.value)}
                className="rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-white"
              >
                {[2, 3, 4, 5, 6].map((n) => (
                  <option key={n} value={n}>
                    {n}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 px-5 py-2.5 text-sm font-semibold text-white transition-colors cursor-pointer"
          >
            {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
            Start Research
          </button>
        </div>
      </form>

      {/* Stats + Chart */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="grid grid-cols-2 gap-4">
          <StatCard label="Total Sessions" value={sessions.length} icon={Activity} />
          <StatCard label="Completed" value={completedCount} icon={CheckCircle2} accent="text-emerald-400" />
          <StatCard label="Active / Running" value={runningCount} icon={Clock} accent="text-indigo-400" />
          <StatCard label="Saved Reports" value={reports.length} icon={FileText} accent="text-amber-400" />
        </div>

        <div className="lg:col-span-2 rounded-2xl bg-slate-900 border border-slate-800 p-5">
          <div className="text-sm font-semibold text-white mb-4">Research Activity Overview</div>
          <div className="h-44">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <XAxis dataKey="name" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={12} allowDecimals={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    borderColor: '#334155',
                    borderRadius: '0.5rem',
                    color: '#f8fafc',
                  }}
                />
                <Bar dataKey="count" fill="#6366f1" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Recent Sessions */}
      <div className="rounded-2xl bg-slate-900 border border-slate-800 p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-white">Recent Research Sessions</h2>
          <Link to="/history" className="text-xs text-indigo-400 hover:text-indigo-300 flex items-center gap-1">
            View all <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        {loading ? (
          <div className="text-sm text-slate-400 py-6 text-center">Loading research sessions...</div>
        ) : sessions.length === 0 ? (
          <div className="text-sm text-slate-400 py-6 text-center">
            No research sessions yet. Enter a query above to start your first investigation.
          </div>
        ) : (
          <div className="divide-y divide-slate-800">
            {sessions.slice(0, 6).map((s) => (
              <div key={s.id} className="py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="min-w-0">
                  <Link
                    to={`/research/${s.id}`}
                    className="text-sm font-medium text-white hover:text-indigo-300 line-clamp-1"
                  >
                    {s.query}
                  </Link>
                  <div className="text-xs text-slate-400 mt-0.5 flex items-center gap-3">
                    <span>Progress: {s.progress ?? 0}%</span>
                    {s.current_agent && <span>Agent: {s.current_agent}</span>}
                    {s.duration_ms != null && <span>{(s.duration_ms / 1000).toFixed(1)}s</span>}
                  </div>
                </div>
                <div className="flex items-center gap-2.5 shrink-0">
                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${
                      STATUS_STYLE[s.status] || STATUS_STYLE.pending
                    }`}
                  >
                    {s.status}
                  </span>
                  <Link
                    to={`/research/${s.id}`}
                    className="rounded-lg bg-slate-800 hover:bg-slate-700 px-3 py-1.5 text-xs font-medium text-slate-200"
                  >
                    Open
                  </Link>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function StatCard({ label, value, icon: Icon, accent = 'text-slate-200' }) {
  return (
    <div className="rounded-2xl bg-slate-900 border border-slate-800 p-4 flex flex-col justify-between">
      <div className="flex items-center justify-between text-xs text-slate-400">
        <span>{label}</span>
        <Icon className={`h-4 w-4 ${accent}`} />
      </div>
      <div className="text-2xl font-bold text-white mt-2">{value}</div>
    </div>
  );
}

