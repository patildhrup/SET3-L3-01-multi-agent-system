import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Calendar, Clock, FileText, Search, Trash2, ArrowUpRight, AlertCircle, Filter } from 'lucide-react';
import { reportsApi, researchApi } from '../api/client';
import { useEffect } from 'react';
import StatusBadge from '../components/common/StatusBadge';
import EmptyState from '../components/common/EmptyState';
import ConfirmDialog from '../components/common/ConfirmDialog';
import { CardSkeleton } from '../components/common/Skeleton';
import { useToast } from '../components/common/Toast';
import { formatDate, formatDuration, formatRelative, truncate } from '../lib/utils';

export default function HistoryPage() {
  const toast = useToast();
  const [sessions, setSessions] = useState([]);
  const [reportsBySession, setReportsBySession] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [query, setQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [sort, setSort] = useState('newest');
  const [pendingDelete, setPendingDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const load = async () => {
    setLoading(true);
    setError('');
    try {
      const [sess, reps] = await Promise.all([
        researchApi.listSessions(100),
        reportsApi.listReports(100),
      ]);
      setSessions(Array.isArray(sess) ? sess : []);
      const map = {};
      for (const r of (Array.isArray(reps) ? reps : [])) {
        if (r.session_id) map[r.session_id] = r;
      }
      setReportsBySession(map);
    } catch (err) {
      setError(err?.response?.data?.detail || err.message || 'Failed to load research history.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const filtered = useMemo(() => {
    let list = [...sessions];
    if (query.trim()) {
      const q = query.toLowerCase();
      list = list.filter((s) => (s.query || '').toLowerCase().includes(q));
    }
    if (statusFilter !== 'all') {
      list = list.filter((s) => s.status === statusFilter);
    }
    list.sort((a, b) => {
      const da = new Date(a.created_at || a.updated_at || 0).getTime();
      const db = new Date(b.created_at || b.updated_at || 0).getTime();
      return sort === 'oldest' ? da - db : db - da;
    });
    return list;
  }, [sessions, query, statusFilter, sort]);

  const handleDelete = async () => {
    if (!pendingDelete) return;
    setDeleting(true);
    try {
      await researchApi.deleteSession(pendingDelete.id);
      setSessions((prev) => prev.filter((s) => s.id !== pendingDelete.id));
      toast.success('The research session was deleted.');
      setPendingDelete(null);
    } catch (err) {
      toast.error(err?.response?.data?.detail || err.message || 'Failed to delete session.');
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-xs font-semibold tracking-[0.16em] uppercase text-[#7f8fb0] mb-2">Archive</p>
          <h1 className="text-2xl sm:text-3xl font-semibold text-[#f5f7fb] tracking-tight">Research history</h1>
          <p className="text-sm text-[#8a96aa] mt-1.5">Browse, search, and reopen your previous research sessions.</p>
        </div>
        <div className="text-xs text-[#6f7d92]">
          {sessions.length} session{sessions.length === 1 ? '' : 's'}
        </div>
      </div>

      <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-4">
        <div className="flex flex-col lg:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-[#6b7a91]" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search by research question..."
              className="w-full rounded-xl bg-[#0d1422] border border-[#24324a] pl-10 pr-4 py-2.5 text-sm text-[#eef2f8] placeholder-[#5f6f87]"
            />
          </div>
          <div className="flex flex-col sm:flex-row gap-3">
            <label className="flex items-center gap-2">
              <span className="text-xs text-[#7f8da3] sr-only sm:not-sr-only">Status</span>
              <div className="relative">
                <Filter className="absolute left-3 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-[#6b7a91] pointer-events-none" />
                <select
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                  className="appearance-none rounded-xl bg-[#0d1422] border border-[#24324a] pl-9 pr-9 py-2.5 text-sm text-[#eef2f8] min-w-[160px]"
                >
                  <option value="all">All statuses</option>
                  <option value="completed">Completed</option>
                  <option value="running">Running</option>
                  <option value="pending">Pending</option>
                  <option value="failed">Failed</option>
                </select>
              </div>
            </label>
            <label className="flex items-center gap-2">
              <span className="text-xs text-[#7f8da3] sr-only sm:not-sr-only">Sort</span>
              <select
                value={sort}
                onChange={(e) => setSort(e.target.value)}
                className="appearance-none rounded-xl bg-[#0d1422] border border-[#24324a] px-4 py-2.5 text-sm text-[#eef2f8] min-w-[150px]"
              >
                <option value="newest">Newest first</option>
                <option value="oldest">Oldest first</option>
              </select>
            </label>
          </div>
        </div>
      </div>

      {loading ? (
        <div className="space-y-3">
          {[1, 2, 3, 4].map((i) => <CardSkeleton key={i} />)}
        </div>
      ) : error ? (
        <div className="rounded-2xl border border-rose-500/20 bg-rose-500/5 p-5 flex items-start gap-3">
          <AlertCircle className="h-5 w-5 text-rose-400 mt-0.5 shrink-0" />
          <div>
            <p className="text-sm font-medium text-rose-200">Could not load history</p>
            <p className="text-sm text-rose-200/70 mt-1">{error}</p>
            <button onClick={load} className="mt-3 text-sm text-rose-100 underline underline-offset-2">Try again</button>
          </div>
        </div>
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={Clock}
          title={sessions.length === 0 ? 'No research history yet' : 'No matching sessions'}
          description={sessions.length === 0 ? 'When you run research sessions, they will be listed here for easy access.' : 'Try adjusting your search or filters.'}
          action={sessions.length === 0 ? (
            <Link to="/dashboard" className="inline-flex items-center gap-2 rounded-xl bg-[#6d8cff] hover:bg-[#7c98ff] px-4 py-2 text-sm font-semibold text-white">
              Start research
            </Link>
          ) : null}
        />
      ) : (
        <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] overflow-hidden">
          <div className="hidden md:grid grid-cols-[minmax(0,1fr)_140px_140px_180px_120px] gap-4 px-5 py-3 border-b border-[#1c2740] text-[11px] font-semibold uppercase tracking-[0.12em] text-[#6b7a91]">
            <span>Research</span>
            <span>Status</span>
            <span>Duration</span>
            <span>Created</span>
            <span className="text-right">Actions</span>
          </div>
          <ul className="divide-y divide-[#1a2438]">
            {filtered.map((s) => {
              const report = reportsBySession[s.id];
              return (
                <li key={s.id} className="px-5 py-4 hover:bg-[#151d2e] transition-colors">
                  <div className="grid grid-cols-1 md:grid-cols-[minmax(0,1fr)_140px_140px_180px_120px] gap-3 md:gap-4 md:items-center">
                    <div className="min-w-0">
                      <Link to={`/research/${s.id}`} className="text-sm font-medium text-[#eef2f8] hover:text-white line-clamp-2 leading-snug">
                        {s.query || 'Untitled research'}
                      </Link>
                      <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-[#6f7d92] md:hidden">
                        <span>{formatRelative(s.created_at || s.updated_at)}</span>
                        {s.duration_ms != null && <span>{formatDuration(s.duration_ms)}</span>}
                      </div>
                      {report && (
                        <div className="mt-2">
                          <Link to={`/reports/${report.id}`} className="inline-flex items-center gap-1.5 text-[11px] text-[#8da2ff] hover:text-[#b7c7ff]">
                            <FileText className="h-3 w-3" />
                            Report available
                          </Link>
                        </div>
                      )}
                    </div>

                    <div className="flex md:block">
                      <StatusBadge status={s.status} />
                    </div>

                    <div className="hidden md:block text-sm text-[#9aa7bc]">
                      {s.duration_ms != null ? formatDuration(s.duration_ms) : <span className="text-[#5f6f87]">—</span>}
                    </div>

                    <div className="hidden md:block">
                      <div className="text-sm text-[#c7d2e3]">{formatDate(s.created_at)}</div>
                      <div className="text-[11px] text-[#6f7d92] mt-0.5">{formatRelative(s.created_at)}</div>
                    </div>

                    <div className="flex items-center gap-2 md:justify-end">
                      <Link
                        to={`/research/${s.id}`}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-[#28344a] bg-[#151c2b] hover:bg-[#1c2638] px-3 py-1.5 text-xs font-medium text-[#d7e1f3] transition-colors"
                      >
                        Open
                        <ArrowUpRight className="h-3.5 w-3.5" />
                      </Link>
                      <button
                        onClick={() => setPendingDelete(s)}
                        className="inline-flex items-center justify-center h-8 w-8 rounded-lg text-[#6f7d92] hover:text-rose-300 hover:bg-rose-500/10 transition-colors"
                        aria-label="Delete session"
                        title="Delete session"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                </li>
              );
            })}
          </ul>
        </div>
      )}

      <ConfirmDialog
        open={!!pendingDelete}
        title="Delete research session?"
        description={pendingDelete ? `This will permanently delete "${truncate(pendingDelete.query, 90)}" and its associated data. This action cannot be undone.` : ''}
        confirmLabel="Delete session"
        tone="danger"
        busy={deleting}
        onCancel={() => { if (!deleting) setPendingDelete(null); }}
        onConfirm={handleDelete}
      />
    </div>
  );
}
