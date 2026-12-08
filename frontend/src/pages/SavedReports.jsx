import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bookmark, Calendar, ExternalLink, FileText, Search, Trash2, ArrowUpRight } from 'lucide-react';
import EmptyState from '../components/common/EmptyState';
import ConfirmDialog from '../components/common/ConfirmDialog';
import { useSavedReports } from '../lib/savedReports';
import { useToast } from '../components/common/Toast';
import { formatDate, formatRelative, truncate } from '../lib/utils';

export default function SavedReportsPage() {
  const { saved, removeReport } = useSavedReports();
  const toast = useToast();
  const [query, setQuery] = useState('');
  const [pendingRemove, setPendingRemove] = useState(null);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return saved;
    return saved.filter((r) =>
      (r.title || '').toLowerCase().includes(q) ||
      (r.executive_summary || '').toLowerCase().includes(q)
    );
  }, [saved, query]);

  const handleRemove = () => {
    if (!pendingRemove) return;
    removeReport(pendingRemove.id);
    toast.success('Removed from saved reports.');
    setPendingRemove(null);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-xs font-semibold tracking-[0.16em] uppercase text-[#7f8fb0] mb-2">Library</p>
          <h1 className="text-2xl sm:text-3xl font-semibold text-[#f5f7fb] tracking-tight">Saved reports</h1>
          <p className="text-sm text-[#8a96aa] mt-1.5">Reports you’ve bookmarked for quick access.</p>
        </div>
        <div className="text-xs text-[#6f7d92]">
          {saved.length} saved
        </div>
      </div>

      <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-4">
        <div className="relative">
          <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-[#6b7a91]" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search saved reports..."
            className="w-full rounded-xl bg-[#0d1422] border border-[#24324a] pl-10 pr-4 py-2.5 text-sm text-[#eef2f8] placeholder-[#5f6f87]"
          />
        </div>
      </div>

      {filtered.length === 0 ? (
        <EmptyState
          icon={Bookmark}
          title={saved.length === 0 ? 'No saved reports yet' : 'No matching saved reports'}
          description={saved.length === 0 ? 'Open a completed report and click “Save report” to keep it here for later.' : 'Try a different search term.'}
          action={saved.length === 0 ? (
            <Link to="/history" className="inline-flex items-center gap-2 rounded-xl bg-[#6d8cff] hover:bg-[#7c98ff] px-4 py-2 text-sm font-semibold text-white">
              Browse history
            </Link>
          ) : null}
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {filtered.map((r) => (
            <article key={r.id} className="group rounded-2xl border border-[#1f2a3d] bg-[#121826] hover:bg-[#151d2e] hover:border-[#2a3852] p-5 transition-all flex flex-col">
              <div className="flex items-start justify-between gap-3 mb-3">
                <div className="h-9 w-9 rounded-xl bg-amber-400/10 border border-amber-400/20 flex items-center justify-center text-amber-300 shrink-0">
                  <FileText className="h-4 w-4" />
                </div>
                <button
                  onClick={() => setPendingRemove(r)}
                  className="inline-flex items-center justify-center h-8 w-8 rounded-lg text-[#6f7d92] hover:text-rose-300 hover:bg-rose-500/10 transition-colors"
                  aria-label="Remove from saved"
                  title="Remove from saved"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>

              <h3 className="text-sm font-semibold text-[#eef2f8] leading-snug line-clamp-2">
                {r.title || 'Untitled report'}
              </h3>
              {r.executive_summary && (
                <p className="mt-2 text-xs text-[#8a96aa] leading-relaxed line-clamp-3">
                  {truncate(r.executive_summary, 180)}
                </p>
              )}

              <div className="mt-4 pt-4 border-t border-[#1c2740] flex items-center justify-between gap-3 text-[11px] text-[#6f7d92]">
                <span className="inline-flex items-center gap-1.5">
                  <Calendar className="h-3 w-3" />
                  Saved {formatRelative(r.savedAt)}
                </span>
                {typeof r.total_claims_count === 'number' && r.total_claims_count > 0 && (
                  <span className="font-mono text-[#8ea0bb]">{r.verified_claims_count || 0}/{r.total_claims_count} verified</span>
                )}
              </div>

              <div className="mt-4 flex items-center gap-2">
                <Link
                  to={`/reports/${r.id}`}
                  className="flex-1 inline-flex items-center justify-center gap-2 rounded-xl bg-[#6d8cff] hover:bg-[#7c98ff] px-4 py-2 text-sm font-semibold text-white transition-colors"
                >
                  View report
                  <ArrowUpRight className="h-4 w-4" />
                </Link>
                {r.session_id && (
                  <Link
                    to={`/research/${r.session_id}`}
                    className="inline-flex items-center justify-center h-9 w-9 rounded-xl border border-[#28344a] bg-[#151c2b] hover:bg-[#1c2638] text-[#9aa7bc] hover:text-[#eef2f8] transition-colors"
                    title="Open session"
                    aria-label="Open session"
                  >
                    <ExternalLink className="h-4 w-4" />
                  </Link>
                )}
              </div>
            </article>
          ))}
        </div>
      )}

      <ConfirmDialog
        open={!!pendingRemove}
        title="Remove saved report?"
        description={pendingRemove ? `"${truncate(pendingRemove.title, 90)}" will be removed from your saved list. The original report will still be available in history.` : ''}
        confirmLabel="Remove"
        tone="danger"
        onCancel={() => setPendingRemove(null)}
        onConfirm={handleRemove}
      />
    </div>
  );
}
