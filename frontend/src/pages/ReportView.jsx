import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Download, FileDown, ShieldCheck, Bookmark, ExternalLink, Calendar, Clock, Hash } from 'lucide-react';
import MarkdownRenderer from '../components/MarkdownRenderer';
import StatusBadge from '../components/common/StatusBadge';
import EmptyState from '../components/common/EmptyState';
import { Skeleton, SkeletonText } from '../components/common/Skeleton';
import { useToast } from '../components/common/Toast';
import { useSavedReports } from '../lib/savedReports';
import { reportsApi } from '../api/client';
import { formatDate, formatDuration } from '../lib/utils';

export default function ReportView() {
  const { reportId } = useParams();
  const toast = useToast();
  const { isSaved, toggleReport } = useSavedReports();
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let mounted = true;
    const load = async () => {
      setLoading(true);
      setError('');
      try {
        const data = await reportsApi.getReport(reportId);
        if (mounted) setReport(data);
      } catch (err) {
        if (mounted) setError(err?.response?.data?.detail || err.message || 'Failed to load report.');
      } finally {
        if (mounted) setLoading(false);
      }
    };
    load();
    return () => { mounted = false; };
  }, [reportId]);

  const handleDownloadMarkdown = () => {
    if (!report) return;
    const blob = new Blob([report.markdown_content || ''], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${(report.title || 'research-report').toLowerCase().replace(/[^a-z0-9]+/g, '-')}.md`;
    a.click();
    URL.revokeObjectURL(url);
    toast.success('Markdown file downloaded.');
  };

  const handleToggleSave = () => {
    if (!report) return;
    const wasSaved = isSaved(report.id);
    toggleReport(report);
    toast.success(wasSaved ? 'Removed from saved reports.' : 'Saved to your reports library.');
  };

  if (loading) {
    return (
      <div className="space-y-6 animate-fade-in">
        <Skeleton className="h-4 w-40" />
        <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-6 space-y-4">
          <Skeleton className="h-8 w-2/3" />
          <Skeleton className="h-4 w-1/2" />
          <Skeleton className="h-24 w-full rounded-xl" />
        </div>
        <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-8">
          <SkeletonText lines={10} />
        </div>
      </div>
    );
  }

  if (error || !report) {
    return (
      <div className="space-y-4">
        <Link to="/history" className="inline-flex items-center gap-2 text-sm text-[#8a96aa] hover:text-[#eef2f8]">
          <ArrowLeft className="h-4 w-4" /> Back to history
        </Link>
        <div className="rounded-2xl border border-rose-500/20 bg-rose-500/5 p-8 text-center">
          <p className="text-sm font-medium text-rose-200">{error || 'Report not found.'}</p>
          <p className="text-xs text-rose-200/70 mt-1">The report may have been removed or the link is invalid.</p>
        </div>
      </div>
    );
  }

  const saved = isSaved(report.id);

  return (
    <div className="space-y-6 pb-8">
      <div className="flex items-center justify-between gap-4 flex-wrap">
        <div className="flex items-center gap-2 text-sm text-[#7f8da3]">
          <Link to="/history" className="hover:text-[#eef2f8] transition-colors inline-flex items-center gap-1.5">
            <ArrowLeft className="h-4 w-4" />
            History
          </Link>
          {report.session_id && (
            <>
              <span className="text-[#3a4762]">/</span>
              <Link to={`/research/${report.session_id}`} className="hover:text-[#eef2f8] transition-colors">
                Session
              </Link>
            </>
          )}
          <span className="text-[#3a4762]">/</span>
          <span className="text-[#9aa7bc]">Report</span>
        </div>
      </div>

      <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5 sm:p-6">
        <div className="flex flex-col xl:flex-row xl:items-start justify-between gap-5">
          <div className="min-w-0 flex-1">
            <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[#7f8fb0] mb-2">Research report</p>
            <h1 className="text-2xl sm:text-3xl font-semibold text-[#f5f7fb] tracking-tight leading-snug">
              {report.title || 'Untitled report'}
            </h1>
            <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-[#7f8da3]">
              {report.created_at && (
                <span className="inline-flex items-center gap-1.5">
                  <Calendar className="h-3.5 w-3.5" />
                  {formatDate(report.created_at)}
                </span>
              )}
              {report.duration_ms != null && (
                <span className="inline-flex items-center gap-1.5">
                  <Clock className="h-3.5 w-3.5" />
                  {formatDuration(report.duration_ms)}
                </span>
              )}
              {typeof report.total_claims_count === 'number' && (
                <span className="inline-flex items-center gap-1.5 text-emerald-300">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  {report.verified_claims_count || 0}/{report.total_claims_count} claims verified
                </span>
              )}
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <button
              onClick={handleToggleSave}
              className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-sm font-medium transition-colors ${
                saved
                  ? 'bg-[#6d8cff]/12 border-[#6d8cff]/30 text-[#c7d6ff]'
                  : 'bg-[#151c2b] border-[#28344a] text-[#d7e1f3] hover:bg-[#1a2336]'
              }`}
            >
              <Bookmark className={`h-4 w-4 ${saved ? 'fill-current' : ''}`} />
              {saved ? 'Saved' : 'Save'}
            </button>
            <button
              onClick={handleDownloadMarkdown}
              className="inline-flex items-center gap-2 rounded-xl border border-[#28344a] bg-[#151c2b] hover:bg-[#1a2336] px-3.5 py-2 text-sm font-medium text-[#d7e1f3] transition-colors"
            >
              <FileDown className="h-4 w-4" />
              Markdown
            </button>
            <a
              href={reportsApi.getDownloadUrl(report.id)}
              className="inline-flex items-center gap-2 rounded-xl bg-[#6d8cff] hover:bg-[#7c98ff] px-4 py-2 text-sm font-semibold text-white transition-colors"
            >
              <Download className="h-4 w-4" />
              Download PDF
            </a>
          </div>
        </div>

        {report.executive_summary && (
          <div className="mt-6 rounded-xl border border-[#22304a] bg-[#0f1522] p-5">
            <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[#7f8fb0] mb-2">Executive summary</p>
            <p className="text-sm text-[#d2dced] leading-relaxed whitespace-pre-line">{report.executive_summary}</p>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_280px] gap-6 items-start">
        <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5 sm:p-8 min-w-0">
          {report.markdown_content ? (
            <MarkdownRenderer content={report.markdown_content} />
          ) : (
            <p className="text-sm text-[#8a96aa]">No report content available.</p>
          )}
        </div>

        <aside className="space-y-4 xl:sticky xl:top-6">
          <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5">
            <h3 className="text-sm font-semibold text-[#f0f4fa] mb-3">Report details</h3>
            <dl className="space-y-3 text-sm">
              <div className="flex items-start justify-between gap-3">
                <dt className="text-[#7f8da3]">Session</dt>
                <dd className="text-right">
                  {report.session_id ? (
                    <Link to={`/research/${report.session_id}`} className="text-[#a9bcff] hover:text-[#c7d6ff] hover:underline underline-offset-2 inline-flex items-center gap-1">
                      Open <ExternalLink className="h-3 w-3" />
                    </Link>
                  ) : <span className="text-[#6b7a91]">—</span>}
                </dd>
              </div>
              <div className="flex items-start justify-between gap-3">
                <dt className="text-[#7f8da3]">Claims verified</dt>
                <dd className="font-mono text-[#eaf0f8]">{report.verified_claims_count || 0}/{report.total_claims_count || 0}</dd>
              </div>
              <div className="flex items-start justify-between gap-3">
                <dt className="text-[#7f8da3]">Created</dt>
                <dd className="text-[#d7e1f3] text-right">{formatDate(report.created_at)}</dd>
              </div>
            </dl>
          </div>

          {Array.isArray(report.citations) && report.citations.length > 0 && (
            <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5">
              <h3 className="text-sm font-semibold text-[#f0f4fa] mb-3">Sources</h3>
              <ul className="space-y-2.5">
                {report.citations.slice(0, 8).map((c, i) => (
                  <li key={c.url || i} className="text-xs">
                    <a href={c.url} target="_blank" rel="noreferrer" className="text-[#a9bcff] hover:text-[#c7d6ff] hover:underline underline-offset-2 line-clamp-2 leading-relaxed">
                      {c.title || c.url}
                    </a>
                    <div className="text-[10px] text-[#6f7d92] mt-0.5 truncate">{c.domain || ''}</div>
                  </li>
                ))}
                {report.citations.length > 8 && (
                  <li className="text-[11px] text-[#6f7d92] pt-1">+{report.citations.length - 8} more in report</li>
                )}
              </ul>
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}
