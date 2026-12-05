import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { FileText, Search, Trash2 } from 'lucide-react';
import { reportsApi, researchApi } from '../api/client';

export default function HistoryPage() {
  const [sessions, setSessions] = useState([]);
  const [reportsBySession, setReportsBySession] = useState({});
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    const fetchHistory = async () => {
      try {
        const [sess, reps] = await Promise.all([
          researchApi.listSessions(100),
          reportsApi.listReports(100),
        ]);
        if (!active) return;
        setSessions(Array.isArray(sess) ? sess : []);
        const map = {};
        for (const r of reps || []) {
          map[r.session_id] = r;
        }
        setReportsBySession(map);
      } finally {
        if (active) setLoading(false);
      }
    };
    fetchHistory();
    return () => {
      active = false;
    };
  }, []);

  const handleDelete = async (sessionId) => {
    try {
      await researchApi.deleteSession(sessionId);
      setSessions((prev) => prev.filter((s) => s.id !== sessionId));
    } catch {
      // ignore
    }
  };

  const filtered = sessions.filter((s) => {
    const matchesSearch = !search.trim() || s.query.toLowerCase().includes(search.toLowerCase());
    const matchesStatus = statusFilter === 'all' || s.status === statusFilter;
    return matchesSearch && matchesStatus;
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Research History</h1>
        <p className="text-sm text-slate-400">Search past research sessions, inspect agent logs, and open saved reports.</p>
      </div>

      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="h-4 w-4 text-slate-500 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter by research query..."
            className="w-full rounded-xl bg-slate-900 border border-slate-800 pl-10 pr-4 py-2 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500"
          />
        </div>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-xl bg-slate-900 border border-slate-800 px-3.5 py-2 text-sm text-white"
        >
          <option value="all">All Statuses</option>
          <option value="completed">Completed</option>
          <option value="running">Running</option>
          <option value="pending">Pending</option>
          <option value="failed">Failed</option>
        </select>
      </div>

      <div className="rounded-2xl bg-slate-900 border border-slate-800 divide-y divide-slate-800">
        {loading ? (
          <div className="p-6 text-sm text-slate-400 text-center">Loading history...</div>
        ) : filtered.length === 0 ? (
          <div className="p-6 text-sm text-slate-400 text-center">No matching research sessions found.</div>
        ) : (
          filtered.map((s) => {
            const rep = reportsBySession[s.id];
            return (
              <div key={s.id} className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="min-w-0">
                  <Link to={`/research/${s.id}`} className="text-sm font-semibold text-white hover:text-indigo-300">
                    {s.query}
                  </Link>
                  <div className="text-xs text-slate-400 mt-1 flex flex-wrap gap-3">
                    <span className="capitalize">Status: {s.status}</span>
                    <span>Progress: {s.progress ?? 0}%</span>
                    <span>Tokens: {(s.total_tokens || 0).toLocaleString()}</span>
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  <Link
                    to={`/research/${s.id}`}
                    className="rounded-lg bg-slate-800 hover:bg-slate-700 px-3 py-1.5 text-xs font-medium text-slate-200"
                  >
                    Workspace
                  </Link>
                  {rep && (
                    <Link
                      to={`/reports/${rep.id}`}
                      className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 hover:bg-indigo-500 px-3 py-1.5 text-xs font-medium text-white"
                    >
                      <FileText className="h-3.5 w-3.5" />
                      Report
                    </Link>
                  )}
                  <button
                    onClick={() => handleDelete(s.id)}
                    title="Delete session"
                    className="rounded-lg bg-slate-800 hover:bg-rose-600/30 p-1.5 text-slate-400 hover:text-rose-300 cursor-pointer"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}

