import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Download, FileDown, ShieldCheck } from 'lucide-react';
import MarkdownRenderer from '../components/MarkdownRenderer';
import { reportsApi } from '../api/client';

export default function ReportView() {
  const { reportId } = useParams();
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const load = async () => {
      try {
        const data = await reportsApi.getReport(reportId);
        setReport(data);
      } catch (err) {
        setError(err?.response?.data?.detail || 'Failed to load report.');
      } finally {
        setLoading(false);
      }
    };
    load();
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
  };

  if (loading) {
    return <div className="text-sm text-slate-400 py-10 text-center">Loading report...</div>;
  }

  if (error || !report) {
    return (
      <div className="rounded-2xl bg-rose-950/30 border border-rose-500/30 p-6 text-rose-200">
        {error || 'Report not found.'}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <Link to={`/research/${report.session_id}`} className="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-white">
          <ArrowLeft className="h-4 w-4" />
          Back to Research Workspace
        </Link>

        <div className="flex items-center gap-2.5">
          <button
            onClick={handleDownloadMarkdown}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 px-3.5 py-2 text-xs font-medium text-slate-200 cursor-pointer"
          >
            <FileDown className="h-4 w-4" />
            Export Markdown
          </button>
          <a
            href={reportsApi.getDownloadUrl(report.id)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 px-4 py-2 text-xs font-semibold text-white"
          >
            <Download className="h-4 w-4" />
            Export PDF
          </a>
        </div>
      </div>

      <div className="rounded-2xl bg-slate-900 border border-slate-800 p-6 space-y-4">
        <div className="flex flex-wrap items-center gap-3 text-xs text-slate-400">
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 text-emerald-300 px-2.5 py-0.5">
            <ShieldCheck className="h-3.5 w-3.5" />
            {report.verified_claims_count}/{report.total_claims_count} Claims Verified
          </span>
          {report.duration_ms != null && <span>Generated in {(report.duration_ms / 1000).toFixed(1)}s</span>}
        </div>

        <MarkdownRenderer content={report.markdown_content} />
      </div>
    </div>
  );
}

