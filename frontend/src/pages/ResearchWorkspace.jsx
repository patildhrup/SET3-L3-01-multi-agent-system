import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  ArrowUpRight,
  BookOpen,
  CheckCircle2,
  Clock,
  Download,
  ExternalLink,
  FileText,
  Globe,
  Layers,
  ListChecks,
  Loader2,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  XCircle,
} from 'lucide-react';
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts';
import AgentWorkflow from '../components/research/AgentWorkflow';
import MarkdownRenderer from '../components/MarkdownRenderer';
import StatusBadge from '../components/common/StatusBadge';
import EmptyState from '../components/common/EmptyState';
import ErrorState from '../components/common/ErrorState';
import { Skeleton, SkeletonText } from '../components/common/Skeleton';
import { useToast } from '../components/common/Toast';
import { useSavedReports } from '../lib/savedReports';
import { reportsApi, researchApi } from '../api/client';
import { formatDate, formatDuration, getDomain, truncate } from '../lib/utils';

const VERIFICATION_COLORS = {
  Verified: '#34d399',
  'Partially Verified': '#fbbf24',
  Unverified: '#94a3b8',
  Contradicted: '#f87171',
};

export default function ResearchWorkspace() {
  const { sessionId } = useParams();
  const toast = useToast();
  const { isSaved, toggleReport } = useSavedReports();

  const [session, setSession] = useState(null);
  const [agents, setAgents] = useState([]);
  const [sources, setSources] = useState([]);
  const [findings, setFindings] = useState([]);
  const [verifications, setVerifications] = useState([]);
  const [report, setReport] = useState(null);

  const [liveAgentState, setLiveAgentState] = useState({});
  const [events, setEvents] = useState([]);
  const [activeTab, setActiveTab] = useState('overview');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [refreshing, setRefreshing] = useState(false);
  const eventSourceRef = useRef(null);

  const fetchAll = useCallback(async (options = {}) => {
    const { silent = false } = options;
    if (!sessionId || sessionId === 'undefined' || sessionId === 'null') {
      setError('Invalid research session ID.');
      setLoading(false);
      setRefreshing(false);
      return;
    }
    if (!silent) setRefreshing(true);
    try {
      const [sessRes, agRes, srcRes, fndRes, verRes] = await Promise.allSettled([
        researchApi.getSession(sessionId),
        researchApi.getAgents(sessionId),
        researchApi.getSources(sessionId),
        researchApi.getFindings(sessionId),
        researchApi.getVerification(sessionId),
      ]);

      if (sessRes.status !== 'fulfilled') {
        throw sessRes.reason;
      }

      const sess = sessRes.value;
      const ag = agRes.status === 'fulfilled' ? agRes.value : [];
      const src = srcRes.status === 'fulfilled' ? srcRes.value : [];
      const fnd = fndRes.status === 'fulfilled' ? fndRes.value : [];
      const ver = verRes.status === 'fulfilled' ? verRes.value : [];

      const partialErrors = [agRes, srcRes, fndRes, verRes]
        .filter((r) => r.status === 'rejected')
        .map((r) => r.reason?.response?.data?.detail || r.reason?.message)
        .filter(Boolean);

      setSession(sess);
      setAgents(Array.isArray(ag) ? ag : []);
      setSources(Array.isArray(src) ? src : []);
      setFindings(Array.isArray(fnd) ? fnd : []);
      setVerifications(Array.isArray(ver) ? ver : []);
      setError(partialErrors.length ? `Some session data could not be loaded: ${partialErrors[0]}` : '');

      if (sess?.has_report) {
        try {
          const rep = await researchApi.getSessionReport(sessionId);
          setReport(rep);
        } catch {
          // report may not be ready yet
        }
      }
    } catch (err) {
      setError(err?.response?.data?.detail || err.message || 'Failed to load research session.');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [sessionId]);

  useEffect(() => {
    setLoading(true);
    fetchAll({ silent: true });
  }, [fetchAll]);

  // SSE live updates
  useEffect(() => {
    if (!sessionId || sessionId === 'undefined' || sessionId === 'null') return undefined;
    const streamUrl = researchApi.getStreamUrl(sessionId);
    const es = new EventSource(streamUrl);
    eventSourceRef.current = es;

    const handleEvent = (e) => {
      try {
        const data = JSON.parse(e.data);
        setEvents((prev) => [...prev.slice(-79), { ...data, _ts: Date.now() }]);

        if (data.agent_name) {
          setLiveAgentState((prev) => ({
            ...prev,
            [data.agent_name]: { ...(prev[data.agent_name] || {}), ...data },
          }));
        }

        setSession((prev) => {
          if (!prev) return prev;
          const nextStatus =
            data.event_type === 'session_completed' ? 'completed'
              : data.event_type === 'session_failed' ? 'failed'
                : prev.status === 'pending' ? 'running'
                  : prev.status;
          return {
            ...prev,
            status: nextStatus,
            current_agent: data.agent_name || prev.current_agent,
            progress: typeof data.progress === 'number' ? data.progress : prev.progress,
            iteration_count: typeof data.iteration === 'number' ? data.iteration : prev.iteration_count,
            error_message: data.error_message || prev.error_message,
          };
        });

        if (['agent_completed', 'report_ready', 'session_completed', 'session_failed', 'agent_error'].includes(data.event_type)) {
          fetchAll({ silent: true });
        }
        if (data.event_type === 'session_completed') {
          toast.success('Your research report is ready.', 'Research completed');
        }
        if (data.event_type === 'session_failed') {
          toast.error(data.error_message || 'The research session failed.', 'Research failed');
        }
        if (data.event_type === 'session_completed' || data.event_type === 'session_failed') {
          es.close();
        }
      } catch {
        // ignore malformed events / heartbeats
      }
    };

    const eventTypes = [
      'session_started',
      'agent_started',
      'agent_completed',
      'agent_retrying',
      'agent_error',
      'report_ready',
      'session_completed',
      'session_failed',
    ];
    eventTypes.forEach((t) => es.addEventListener(t, handleEvent));

    es.onerror = () => {
      // EventSource will auto-retry; we don't surface this as fatal.
    };

    return () => {
      es.close();
    };
  }, [sessionId, fetchAll, toast]);

  const verificationStats = useMemo(() => {
    const order = ['Verified', 'Partially Verified', 'Unverified', 'Contradicted'];
    return order
      .map((name) => ({
        name,
        value: verifications.filter((v) => v.status === name).length,
        color: VERIFICATION_COLORS[name],
      }))
      .filter((d) => d.value > 0);
  }, [verifications]);

  const verifiedCount = verifications.filter((v) => v.status === 'Verified').length;
  const totalClaims = verifications.length;

  const handleToggleSave = () => {
    if (!report) return;
    const wasSaved = isSaved(report.id);
    toggleReport(report);
    toast.success(wasSaved ? 'Report removed from Saved Reports.' : 'Report added to Saved Reports.');
  };

  const tabs = [
    { id: 'overview', label: 'Overview' },
    { id: 'report', label: 'Report', count: report ? 1 : 0 },
    { id: 'sources', label: 'Sources', count: sources.length },
    { id: 'findings', label: 'Findings', count: findings.length },
    { id: 'verification', label: 'Verification', count: verifications.length },
    { id: 'activity', label: 'Activity', count: events.length },
  ];

  if (loading) {
    return <WorkspaceSkeleton />;
  }

  if (error && !session) {
    return (
      <div className="space-y-4">
        <Link to="/dashboard" className="inline-flex items-center gap-2 text-sm text-[#8a96aa] hover:text-[#eef2f8]">
          <ArrowLeft className="h-4 w-4" /> Back to dashboard
        </Link>
        <ErrorState title="Could not load this research session" message={error} onRetry={() => fetchAll({ silent: true })} />
      </div>
    );
  }

  const isRunning = session?.status === 'running' || session?.status === 'pending';

  return (
    <div className="space-y-6 pb-8">
      {/* Header */}
      <div className="space-y-4">
        <div className="flex items-center gap-2 text-sm text-[#7f8da3]">
          <Link to="/dashboard" className="hover:text-[#eef2f8] transition-colors inline-flex items-center gap-1.5">
            <ArrowLeft className="h-4 w-4" />
            Dashboard
          </Link>
          <span className="text-[#3a4762]">/</span>
          <span className="text-[#9aa7bc] truncate">Research session</span>
        </div>

        <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5 sm:p-6">
          <div className="flex flex-col xl:flex-row xl:items-start justify-between gap-5">
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2.5 mb-3">
                <StatusBadge status={session?.status} />
                {isRunning && (
                  <span className="inline-flex items-center gap-1.5 text-[11px] text-[#8da2ff]">
                    <span className="relative flex h-2 w-2">
                      <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-[#6d8cff] opacity-60" />
                      <span className="relative inline-flex rounded-full h-2 w-2 bg-[#6d8cff]" />
                    </span>
                    Live updates active
                  </span>
                )}
              </div>
              <h1 className="text-xl sm:text-2xl font-semibold text-[#f5f7fb] tracking-tight leading-snug">
                {session?.query || 'Research session'}
              </h1>
              <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-[#7f8da3]">
                <span className="inline-flex items-center gap-1.5">
                  <Clock className="h-3.5 w-3.5" />
                  Started {formatDate(session?.created_at)}
                </span>
                {session?.duration_ms != null && (
                  <span className="inline-flex items-center gap-1.5">
                    <TrendingUp className="h-3.5 w-3.5" />
                    Duration {formatDuration(session.duration_ms)}
                  </span>
                )}
                <span className="inline-flex items-center gap-1.5">
                  <Layers className="h-3.5 w-3.5" />
                  Iteration {session?.iteration_count ?? 0} / {session?.max_iterations ?? 0}
                </span>
                {typeof session?.total_tokens === 'number' && session.total_tokens > 0 && (
                  <span className="inline-flex items-center gap-1.5">
                    <Sparkles className="h-3.5 w-3.5" />
                    {session.total_tokens.toLocaleString()} tokens
                  </span>
                )}
              </div>
            </div>

            <div className="flex items-center gap-2 shrink-0">
              <button
                onClick={() => fetchAll()}
                disabled={refreshing}
                className="inline-flex items-center gap-2 rounded-xl border border-[#28344a] bg-[#151c2b] hover:bg-[#1a2336] px-3.5 py-2 text-sm font-medium text-[#d7e1f3] transition-colors disabled:opacity-60"
              >
                <RefreshCw className={`h-4 w-4 ${refreshing ? 'animate-spin' : ''}`} />
                Refresh
              </button>
              {report?.id && (
                <Link
                  to={`/reports/${report.id}`}
                  className="inline-flex items-center gap-2 rounded-xl bg-[#6d8cff] hover:bg-[#7c98ff] px-4 py-2 text-sm font-semibold text-white transition-colors"
                >
                  <FileText className="h-4 w-4" />
                  Open report
                </Link>
              )}
            </div>
          </div>

          {/* Progress */}
          <div className="mt-6 space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="text-[#8a96aa]">
                {isRunning ? (
                  <span className="inline-flex items-center gap-2">
                    <Loader2 className="h-3.5 w-3.5 animate-spin text-[#8da2ff]" />
                    {session?.current_agent ? `Running: ${formatAgentName(session.current_agent)}` : 'Research in progress...'}
                  </span>
                ) : session?.status === 'completed' ? (
                  <span className="inline-flex items-center gap-2 text-emerald-300">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Research completed
                  </span>
                ) : session?.status === 'failed' ? (
                  <span className="inline-flex items-center gap-2 text-rose-300">
                    <XCircle className="h-3.5 w-3.5" />
                    Research failed
                  </span>
                ) : (
                  <span className="text-[#8a96aa]">Waiting to start</span>
                )}
              </span>
              <span className="font-mono text-[#b7c5da]">{session?.progress ?? 0}%</span>
            </div>
            <div className="h-2 rounded-full bg-[#1a2438] overflow-hidden">
              <div
                className={`h-full rounded-full transition-all duration-700 ease-out ${
                  session?.status === 'failed' ? 'bg-rose-400' : session?.status === 'completed' ? 'bg-emerald-400' : 'bg-gradient-to-r from-[#6d8cff] to-[#8b7cff]'
                }`}
                style={{ width: `${Math.min(100, Math.max(0, session?.progress ?? 0))}%` }}
              />
            </div>
          </div>

          {session?.error_message && (
            <div className="mt-4 rounded-xl border border-rose-500/20 bg-rose-500/[0.06] px-4 py-3 text-sm text-rose-200 flex items-start gap-2.5">
              <AlertTriangle className="h-4 w-4 mt-0.5 shrink-0 text-rose-400" />
              <div>
                <p className="font-medium text-rose-200">Session error</p>
                <p className="text-rose-200/80 mt-0.5">{session.error_message}</p>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Workflow */}
      <section className="space-y-3">
        <div className="flex items-center justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold text-[#f0f4fa]">Agent workflow</h2>
            <p className="text-xs text-[#7f8da3] mt-0.5">Real-time status from the backend research pipeline.</p>
          </div>
        </div>
        <AgentWorkflow agentExecutions={agents} liveAgentState={liveAgentState} currentAgent={session?.current_agent} />
      </section>

      {/* Tabs */}
      <div className="border-b border-[#1c2740]">
        <div className="flex gap-1 overflow-x-auto pb-px">
          {tabs.map((tab) => {
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`inline-flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 transition-colors whitespace-nowrap ${
                  active
                    ? 'border-[#6d8cff] text-[#eef2f8]'
                    : 'border-transparent text-[#7f8da3] hover:text-[#d7e1f3] hover:border-[#2a3852]'
                }`}
              >
                <span>{tab.label}</span>
                {typeof tab.count === 'number' && tab.count > 0 && (
                  <span className={`text-[10px] px-1.5 py-0.5 rounded-full ${active ? 'bg-[#6d8cff]/20 text-[#a9bcff]' : 'bg-[#182235] text-[#7f8da3]'}`}>
                    {tab.count}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </div>

      {/* Tab content */}
      <div className="animate-fade-in">
        {activeTab === 'overview' && (
          <OverviewTab
            session={session}
            findings={findings}
            sources={sources}
            verifications={verifications}
            verificationStats={verificationStats}
            verifiedCount={verifiedCount}
            totalClaims={totalClaims}
            report={report}
            onOpenReport={() => setActiveTab('report')}
          />
        )}

        {activeTab === 'report' && (
          <ReportTab report={report} isRunning={isRunning} onToggleSave={handleToggleSave} isSaved={report ? isSaved(report.id) : false} />
        )}

        {activeTab === 'sources' && <SourcesTab sources={sources} isRunning={isRunning} />}

        {activeTab === 'findings' && <FindingsTab findings={findings} isRunning={isRunning} />}

        {activeTab === 'verification' && (
          <VerificationTab verifications={verifications} verificationStats={verificationStats} isRunning={isRunning} />
        )}

        {activeTab === 'activity' && <ActivityTab events={events} agents={agents} />}
      </div>
    </div>
  );
}

function formatAgentName(name) {
  return (name || '').replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
}

function OverviewTab({ session, findings, sources, verifications, verificationStats, verifiedCount, totalClaims, report, onOpenReport }) {
  const plan = session?.research_plan || {};
  const tasks = Array.isArray(session?.tasks) ? session.tasks : [];
  const objective = plan.objective || '';
  const methodology = plan.methodology || '';
  const scope = plan.scope || '';

  return (
    <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
      <div className="xl:col-span-2 space-y-6">
        {/* Summary */}
        <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5 sm:p-6">
          <div className="flex items-center gap-2 mb-4">
            <div className="h-8 w-8 rounded-lg bg-[#6d8cff]/12 flex items-center justify-center text-[#8da2ff]">
              <BookOpen className="h-4 w-4" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-[#f0f4fa]">Research overview</h3>
              <p className="text-xs text-[#7f8da3]">Objective and plan from the orchestrator agent.</p>
            </div>
          </div>

          {objective ? (
            <div className="space-y-4">
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[#6b7a91] mb-1.5">Objective</p>
                <p className="text-sm text-[#d7e1f3] leading-relaxed">{objective}</p>
              </div>
              {scope && (
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[#6b7a91] mb-1.5">Scope</p>
                  <p className="text-sm text-[#b9c7dc] leading-relaxed">{scope}</p>
                </div>
              )}
              {methodology && (
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[#6b7a91] mb-1.5">Methodology</p>
                  <p className="text-sm text-[#b9c7dc] leading-relaxed">{methodology}</p>
                </div>
              )}
            </div>
          ) : (
            <div className="text-sm text-[#7f8da3] py-4">
              {session?.status === 'pending' || session?.status === 'running'
                ? 'The research plan will appear here once the orchestrator finishes planning.'
                : 'No research plan was recorded for this session.'}
            </div>
          )}
        </div>

        {/* Tasks */}
        <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5 sm:p-6">
          <div className="flex items-center justify-between gap-4 mb-4">
            <div className="flex items-center gap-2">
              <div className="h-8 w-8 rounded-lg bg-[#22d3ee]/10 flex items-center justify-center text-[#67e8f9]">
                <ListChecks className="h-4 w-4" />
              </div>
              <div>
                <h3 className="text-sm font-semibold text-[#f0f4fa]">Research tasks</h3>
                <p className="text-xs text-[#7f8da3]">Subtasks created by the planner.</p>
              </div>
            </div>
            <span className="text-xs text-[#6f7d92]">{tasks.length} tasks</span>
          </div>

          {tasks.length === 0 ? (
            <p className="text-sm text-[#7f8da3] py-4">No tasks recorded yet.</p>
          ) : (
            <div className="space-y-3">
              {tasks.map((t, i) => (
                <div key={t.id || i} className="rounded-xl border border-[#1f2a3d] bg-[#0f1522] p-4">
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-start gap-3 min-w-0">
                      <span className="mt-0.5 h-6 w-6 rounded-md bg-[#182235] border border-[#24324a] flex items-center justify-center text-[10px] font-mono text-[#8a96aa] shrink-0">
                        {i + 1}
                      </span>
                      <div className="min-w-0">
                        <p className="text-sm font-medium text-[#eaf0f8]">{t.title || `Task ${i + 1}`}</p>
                        {t.description && <p className="text-xs text-[#8a96aa] mt-1 leading-relaxed">{t.description}</p>}
                        {Array.isArray(t.search_queries) && t.search_queries.length > 0 && (
                          <div className="mt-2 flex flex-wrap gap-1.5">
                            {t.search_queries.slice(0, 4).map((q, qi) => (
                              <span key={qi} className="inline-flex px-2 py-0.5 rounded-md bg-[#141c2b] border border-[#22304a] text-[10px] text-[#8ea0bb]">
                                {truncate(q, 50)}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>
                    {t.status && <StatusBadge status={t.status} className="shrink-0" />}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Top findings preview */}
        {findings.length > 0 && (
          <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5 sm:p-6">
            <div className="flex items-center justify-between gap-4 mb-4">
              <div>
                <h3 className="text-sm font-semibold text-[#f0f4fa]">Key findings</h3>
                <p className="text-xs text-[#7f8da3] mt-0.5">Highlights from the analysis agent.</p>
              </div>
              <span className="text-xs text-[#6f7d92]">{findings.length} total</span>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {findings.slice(0, 4).map((f, i) => (
                <div key={f.id || i} className="rounded-xl border border-[#1f2a3d] bg-[#0f1522] p-4">
                  <div className="flex items-start justify-between gap-2 mb-2">
                    <span className="text-[10px] font-medium uppercase tracking-wider text-[#7f8fb0]">{f.category || 'Finding'}</span>
                    {typeof f.confidence === 'number' && (
                      <span className="text-[10px] font-mono text-[#8da2ff]">{Math.round(f.confidence * 100)}%</span>
                    )}
                  </div>
                  <p className="text-sm font-medium text-[#eaf0f8] leading-snug">{f.title}</p>
                  {f.summary && <p className="text-xs text-[#8a96aa] mt-1.5 leading-relaxed line-clamp-3">{f.summary}</p>}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      <div className="space-y-6">
        {/* Stats */}
        <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5">
          <h3 className="text-sm font-semibold text-[#f0f4fa] mb-4">At a glance</h3>
          <div className="space-y-3">
            <MetricRow label="Sources collected" value={sources.length} />
            <MetricRow label="Findings" value={findings.length} />
            <MetricRow label="Claims checked" value={totalClaims} />
            <MetricRow label="Verified claims" value={verifiedCount} valueColor="text-emerald-300" />
            <MetricRow label="Report" value={report ? 'Ready' : 'Pending'} valueColor={report ? 'text-emerald-300' : 'text-[#8a96aa]'} />
          </div>
        </div>

        {/* Verification chart */}
        <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5">
          <h3 className="text-sm font-semibold text-[#f0f4fa] mb-1">Verification breakdown</h3>
          <p className="text-xs text-[#7f8da3] mb-4">Claim status from the fact checker.</p>
          {verificationStats.length === 0 ? (
            <div className="h-48 flex items-center justify-center text-center px-4">
              <div>
                <ShieldCheck className="h-8 w-8 text-[#3a4762] mx-auto mb-2" />
                <p className="text-xs text-[#7f8da3]">Verification results will appear here after the fact-checking step.</p>
              </div>
            </div>
          ) : (
            <>
              <div className="h-48">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={verificationStats} dataKey="value" nameKey="name" innerRadius={52} outerRadius={78} paddingAngle={3} strokeWidth={0}>
                      {verificationStats.map((entry) => (
                        <Cell key={entry.name} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{ backgroundColor: '#141b2a', border: '1px solid #24324a', borderRadius: '10px', color: '#eef2f8', fontSize: '12px' }}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="space-y-2 mt-2">
                {verificationStats.map((item) => (
                  <div key={item.name} className="flex items-center justify-between text-xs">
                    <span className="inline-flex items-center gap-2 text-[#aab7cc]">
                      <span className="h-2 w-2 rounded-full" style={{ backgroundColor: item.color }} />
                      {item.name}
                    </span>
                    <span className="font-mono text-[#d7e1f3]">{item.value}</span>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>

        {/* Report CTA */}
        <div className="rounded-2xl border border-[#1f2a3d] bg-gradient-to-b from-[#151c2d] to-[#121826] p-5">
          <div className="flex items-center gap-3 mb-3">
            <div className="h-9 w-9 rounded-xl bg-amber-400/10 flex items-center justify-center text-amber-300">
              <FileText className="h-4 w-4" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-[#f0f4fa]">Research report</h3>
              <p className="text-xs text-[#7f8da3]">{report ? 'Ready to view' : 'Generated at the end of the pipeline'}</p>
            </div>
          </div>
          {report ? (
            <div className="space-y-3">
              <p className="text-sm text-[#c7d2e3] line-clamp-2">{report.title}</p>
              <button
                onClick={onOpenReport}
                className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-[#1a2336] hover:bg-[#212c42] border border-[#2a3650] px-4 py-2.5 text-sm font-medium text-[#eef2f8] transition-colors"
              >
                View report
                <ArrowUpRight className="h-4 w-4" />
              </button>
            </div>
          ) : (
            <p className="text-xs text-[#7f8da3] leading-relaxed">
              The final report will appear here when the report writer agent completes.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}

function MetricRow({ label, value, valueColor = 'text-[#eef2f8]' }) {
  return (
    <div className="flex items-center justify-between gap-4 text-sm">
      <span className="text-[#8a96aa]">{label}</span>
      <span className={`font-semibold font-mono ${valueColor}`}>{typeof value === 'number' ? value.toLocaleString() : value}</span>
    </div>
  );
}
function ReportTab({ report, isRunning, onToggleSave, isSaved }) {
  if (!report) {
    return (
      <EmptyState
        icon={FileText}
        title={isRunning ? 'Report is being prepared' : 'No report available yet'}
        description={isRunning ? 'The report writer agent will compile the final report once analysis and verification are complete.' : 'This session does not have a generated report yet. If the session is still running, check back shortly.'}
      />
    );
  }

  return (
    <div className="space-y-5">
      <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5 sm:p-6">
        <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-5">
          <div className="min-w-0">
            <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[#7f8fb0] mb-2">Final report</p>
            <h2 className="text-xl sm:text-2xl font-semibold text-[#f5f7fb] tracking-tight leading-snug">{report.title}</h2>
            <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-[#7f8da3]">
              {report.created_at && <span>Generated {formatDate(report.created_at)}</span>}
              {typeof report.total_claims_count === 'number' && (
                <span className="inline-flex items-center gap-1.5 text-emerald-300">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  {report.verified_claims_count || 0}/{report.total_claims_count} claims verified
                </span>
              )}
              {report.duration_ms != null && <span>Duration {formatDuration(report.duration_ms)}</span>}
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button
              onClick={onToggleSave}
              className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-sm font-medium transition-colors ${
                isSaved
                  ? 'bg-[#6d8cff]/12 border-[#6d8cff]/30 text-[#c7d6ff]'
                  : 'bg-[#151c2b] border-[#28344a] text-[#d7e1f3] hover:bg-[#1a2336]'
              }`}
            >
              <BookmarkIcon active={isSaved} />
              {isSaved ? 'Saved' : 'Save report'}
            </button>
            <a
              href={reportsApi.getDownloadUrl(report.id)}
              className="inline-flex items-center gap-2 rounded-xl bg-[#6d8cff] hover:bg-[#7c98ff] px-4 py-2 text-sm font-semibold text-white transition-colors"
            >
              <Download className="h-4 w-4" />
              Export PDF
            </a>
          </div>
        </div>

        {report.executive_summary && (
          <div className="mt-6 rounded-xl border border-[#22304a] bg-[#0f1522] p-4 sm:p-5">
            <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[#7f8fb0] mb-2">Executive summary</p>
            <p className="text-sm text-[#d2dced] leading-relaxed whitespace-pre-line">{report.executive_summary}</p>
          </div>
        )}
      </div>

      <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5 sm:p-8">
        <MarkdownRenderer content={report.markdown_content || ''} />
      </div>

      {Array.isArray(report.citations) && report.citations.length > 0 && (
        <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5 sm:p-6">
          <h3 className="text-sm font-semibold text-[#f0f4fa] mb-4">Citations</h3>
          <ol className="space-y-3">
            {report.citations.map((c, i) => (
              <li key={c.url || i} className="flex gap-3 text-sm">
                <span className="font-mono text-[11px] text-[#6b7a91] mt-0.5 w-6 shrink-0">{c.index || i + 1}.</span>
                <div className="min-w-0">
                  <a href={c.url} target="_blank" rel="noreferrer" className="text-[#a9bcff] hover:text-[#c7d6ff] hover:underline underline-offset-2 break-words">
                    {c.title || c.url}
                  </a>
                  <div className="text-[11px] text-[#6f7d92] mt-0.5 flex items-center gap-2">
                    <span>{c.domain || getDomain(c.url)}</span>
                    {typeof c.relevance_score === 'number' && c.relevance_score > 0 && <span>· relevance {Math.round(c.relevance_score * 100)}%</span>}
                  </div>
                </div>
              </li>
            ))}
          </ol>
        </div>
      )}
    </div>
  );
}

function BookmarkIcon({ active }) {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill={active ? 'currentColor' : 'none'} stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16z" />
    </svg>
  );
}
function SourcesTab({ sources, isRunning }) {
  if (sources.length === 0) {
    return (
      <EmptyState
        icon={Globe}
        title={isRunning ? 'Collecting sources' : 'No sources found'}
        description={isRunning ? 'The web researcher agent is gathering and ranking sources. They will appear here as they are saved.' : 'No sources were recorded for this session.'}
      />
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-4 mb-1">
        <p className="text-sm text-[#8a96aa]">{sources.length} source{sources.length === 1 ? '' : 's'} collected</p>
      </div>
      {sources.map((s, idx) => {
        const domain = s.domain || getDomain(s.url);
        return (
          <article key={s.id || idx} className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5 hover:border-[#2a3852] transition-colors">
            <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2 mb-2">
                  <div className="h-6 w-6 rounded-md bg-[#182235] border border-[#24324a] flex items-center justify-center text-[10px] text-[#8ea0bb] font-mono shrink-0">
                    {domain ? domain.charAt(0).toUpperCase() : <Globe className="h-3 w-3" />}
                  </div>
                  <span className="text-xs text-[#7f8da3] truncate">{domain || 'Source'}</span>
                </div>
                <a
                  href={s.url}
                  target="_blank"
                  rel="noreferrer"
                  className="group inline-flex items-start gap-2 text-sm font-medium text-[#eaf0f8] hover:text-white"
                >
                  <span className="leading-snug">{s.title || s.url}</span>
                  <ExternalLink className="h-3.5 w-3.5 mt-0.5 text-[#6b7a91] group-hover:text-[#a9bcff] shrink-0" />
                </a>
                {s.url && <p className="text-[11px] text-[#5f6f87] mt-1 truncate">{s.url}</p>}
              </div>
              <div className="flex items-center gap-2 shrink-0">
                {typeof s.relevance_score === 'number' && (
                  <ScorePill label="Relevance" value={s.relevance_score} tone="indigo" />
                )}
                {typeof s.credibility_score === 'number' && (
                  <ScorePill label="Credibility" value={s.credibility_score} tone="emerald" />
                )}
              </div>
            </div>
            {s.snippet && <p className="mt-3 text-sm text-[#9aa7bc] leading-relaxed line-clamp-3">{s.snippet}</p>}
          </article>
        );
      })}
    </div>
  );
}

function ScorePill({ label, value, tone }) {
  const pct = Math.round((value || 0) * 100);
  const toneClass = tone === 'emerald'
    ? 'bg-emerald-400/8 text-emerald-300 border-emerald-400/20'
    : 'bg-[#6d8cff]/10 text-[#a9bcff] border-[#6d8cff]/20';
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-lg border px-2 py-1 text-[10px] font-medium ${toneClass}`} title={`${label}: ${pct}%`}>
      <span className="text-[#8a96aa] font-normal">{label}</span>
      <span className="font-mono">{pct}%</span>
    </span>
  );
}

function FindingsTab({ findings, isRunning }) {
  if (findings.length === 0) {
    return (
      <EmptyState
        icon={Sparkles}
        title={isRunning ? 'Analysis in progress' : 'No findings recorded'}
        description={isRunning ? 'The analyst agent is synthesizing the collected evidence. Findings will appear here soon.' : 'No analytical findings were recorded for this session.'}
      />
    );
  }

  const grouped = findings.reduce((acc, f) => {
    const cat = (f.category || 'finding').toLowerCase();
    if (!acc[cat]) acc[cat] = [];
    acc[cat].push(f);
    return acc;
  }, {});

  const categoryLabels = {
    finding: 'Key findings',
    trend: 'Trends',
    advantage: 'Advantages',
    disadvantage: 'Disadvantages',
    conflict: 'Conflicts',
    gap: 'Research gaps',
    insight: 'Insights',
  };

  return (
    <div className="space-y-6">
      {Object.entries(grouped).map(([cat, items]) => (
        <div key={cat} className="space-y-3">
          <div className="flex items-center gap-2">
            <h3 className="text-sm font-semibold text-[#f0f4fa]">{categoryLabels[cat] || cat}</h3>
            <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-[#182235] text-[#7f8da3] border border-[#24324a]">{items.length}</span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {items.map((f, i) => (
              <div key={f.id || i} className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5">
                <div className="flex items-start justify-between gap-3 mb-2">
                  <h4 className="text-sm font-medium text-[#eaf0f8] leading-snug">{f.title}</h4>
                  {typeof f.confidence === 'number' && (
                    <span className="shrink-0 inline-flex items-center rounded-md bg-[#0f1522] border border-[#22304a] px-2 py-0.5 text-[10px] font-mono text-[#a9bcff]">
                      {Math.round(f.confidence * 100)}%
                    </span>
                  )}
                </div>
                {f.summary && <p className="text-sm text-[#9aa7bc] leading-relaxed">{f.summary}</p>}
                {Array.isArray(f.evidence_urls) && f.evidence_urls.length > 0 && (
                  <div className="mt-3 pt-3 border-t border-[#1c2740]">
                    <p className="text-[10px] uppercase tracking-wider text-[#6b7a91] mb-1.5">Evidence</p>
                    <div className="flex flex-wrap gap-2">
                      {f.evidence_urls.slice(0, 3).map((url, ui) => (
                        <a
                          key={ui}
                          href={url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 text-[11px] text-[#8da2ff] hover:text-[#b7c7ff] hover:underline underline-offset-2"
                        >
                          <Globe className="h-3 w-3" />
                          {getDomain(url) || 'Source'}
                        </a>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
function VerificationTab({ verifications, verificationStats, isRunning }) {
  if (verifications.length === 0) {
    return (
      <EmptyState
        icon={ShieldCheck}
        title={isRunning ? 'Fact-checking in progress' : 'No verification results'}
        description={isRunning ? 'The fact checker agent is validating claims against collected evidence. Results will appear here.' : 'No claim verification results were recorded for this session.'}
      />
    );
  }

  return (
    <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
      <div className="xl:col-span-2 space-y-3">
        {verifications.map((v, idx) => {
          const color = VERIFICATION_COLORS[v.status] || '#94a3b8';
          return (
            <div key={v.id || idx} className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5">
              <div className="flex items-start justify-between gap-4">
                <div className="flex items-start gap-3 min-w-0">
                  <div className="mt-0.5 h-8 w-8 rounded-lg flex items-center justify-center shrink-0" style={{ backgroundColor: `${color}14`, color }}>
                    {v.status === 'Verified' ? <ShieldCheck className="h-4 w-4" /> : v.status === 'Contradicted' ? <XCircle className="h-4 w-4" /> : <ShieldAlert className="h-4 w-4" />}
                  </div>
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-[#eaf0f8] leading-snug">{v.claim}</p>
                    {v.evidence_summary && <p className="text-sm text-[#9aa7bc] mt-2 leading-relaxed">{v.evidence_summary}</p>}
                    {v.contradiction_notes && (
                      <p className="text-sm text-rose-300/90 mt-2 leading-relaxed">
                        <span className="font-medium text-rose-300">Contradiction:</span> {v.contradiction_notes}
                      </p>
                    )}
                    {Array.isArray(v.source_urls) && v.source_urls.length > 0 && (
                      <div className="mt-3 flex flex-wrap gap-2">
                        {v.source_urls.slice(0, 4).map((url, ui) => (
                          <a key={ui} href={url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-[11px] text-[#8da2ff] hover:text-[#b7c7ff] hover:underline underline-offset-2">
                            <Globe className="h-3 w-3" />
                            {getDomain(url) || 'Source'}
                          </a>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
                <div className="shrink-0 flex flex-col items-end gap-2">
                  <span className="inline-flex items-center rounded-full border px-2.5 py-1 text-[10px] font-semibold" style={{ backgroundColor: `${color}12`, color, borderColor: `${color}30` }}>
                    {v.status}
                  </span>
                  {typeof v.confidence === 'number' && (
                    <span className="text-[10px] font-mono text-[#7f8da3]">{Math.round(v.confidence * 100)}% conf.</span>
                  )}
                </div>
              </div>
            </div>
          );
        })}
      </div>

      <div className="space-y-4">
        <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5">
          <h3 className="text-sm font-semibold text-[#f0f4fa] mb-1">Summary</h3>
          <p className="text-xs text-[#7f8da3] mb-4">How claims were evaluated.</p>
          <div className="space-y-3">
            {['Verified', 'Partially Verified', 'Unverified', 'Contradicted'].map((name) => {
              const count = verifications.filter((v) => v.status === name).length;
              const total = verifications.length || 1;
              const pct = Math.round((count / total) * 100);
              const color = VERIFICATION_COLORS[name];
              return (
                <div key={name}>
                  <div className="flex items-center justify-between text-xs mb-1.5">
                    <span className="text-[#aab7cc]">{name}</span>
                    <span className="font-mono text-[#d7e1f3]">{count}</span>
                  </div>
                  <div className="h-1.5 rounded-full bg-[#1a2438] overflow-hidden">
                    <div className="h-full rounded-full" style={{ width: `${pct}%`, backgroundColor: color }} />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5">
          <h3 className="text-sm font-semibold text-[#f0f4fa] mb-3">Notes</h3>
          <ul className="space-y-2 text-xs text-[#8a96aa] leading-relaxed">
            <li className="flex gap-2"><span className="text-emerald-400 mt-0.5">•</span><span>Verified claims are supported by collected evidence.</span></li>
            <li className="flex gap-2"><span className="text-amber-400 mt-0.5">•</span><span>Partial or unverified claims may need more sources.</span></li>
            <li className="flex gap-2"><span className="text-rose-400 mt-0.5">•</span><span>Contradictions indicate conflicting evidence across sources.</span></li>
          </ul>
        </div>
      </div>
    </div>
  );
}

function ActivityTab({ events, agents }) {
  const hasEvents = events.length > 0;
  const hasAgents = agents.length > 0;

  if (!hasEvents && !hasAgents) {
    return (
      <EmptyState
        icon={Clock}
        title="No activity yet"
        description="Live agent events and execution history will appear here once the session starts."
      />
    );
  }

  return (
    <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
      <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5">
        <div className="flex items-center justify-between gap-4 mb-4">
          <div>
            <h3 className="text-sm font-semibold text-[#f0f4fa]">Live event stream</h3>
            <p className="text-xs text-[#7f8da3] mt-0.5">Real-time updates from the backend.</p>
          </div>
          <span className="text-[10px] text-[#6f7d92]">{events.length} events</span>
        </div>
        {events.length === 0 ? (
          <p className="text-sm text-[#7f8da3] py-6 text-center">Waiting for events...</p>
        ) : (
          <div className="space-y-2 max-h-[520px] overflow-y-auto pr-1">
            {[...events].reverse().map((ev, idx) => (
              <div key={`${ev._ts || idx}-${idx}`} className="rounded-xl border border-[#1c2740] bg-[#0f1522] px-3.5 py-3">
                <div className="flex items-center justify-between gap-3">
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="h-1.5 w-1.5 rounded-full bg-[#6d8cff] shrink-0" />
                    <span className="text-xs font-medium text-[#e6ebf5] truncate">
                      {formatAgentName(ev.agent_name) || ev.event_type || 'Event'}
                    </span>
                  </div>
                  <span className="text-[10px] font-mono text-[#6f7d92] shrink-0">{ev.status || ev.event_type}</span>
                </div>
                {(ev.task_description || ev.message) && (
                  <p className="text-xs text-[#8a96aa] mt-1.5 leading-relaxed">{ev.task_description || ev.message}</p>
                )}
                {typeof ev.progress === 'number' && (
                  <p className="text-[10px] text-[#6f7d92] mt-1.5">Progress: {ev.progress}%</p>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5">
        <div className="flex items-center justify-between gap-4 mb-4">
          <div>
            <h3 className="text-sm font-semibold text-[#f0f4fa]">Execution history</h3>
            <p className="text-xs text-[#7f8da3] mt-0.5">Persisted agent runs for this session.</p>
          </div>
          <span className="text-[10px] text-[#6f7d92]">{agents.length} records</span>
        </div>
        {agents.length === 0 ? (
          <p className="text-sm text-[#7f8da3] py-6 text-center">No agent execution records yet.</p>
        ) : (
          <div className="space-y-2 max-h-[520px] overflow-y-auto pr-1">
            {agents.map((a, idx) => (
              <div key={a.id || idx} className="rounded-xl border border-[#1c2740] bg-[#0f1522] px-3.5 py-3">
                <div className="flex items-center justify-between gap-3">
                  <span className="text-xs font-medium text-[#e6ebf5]">{formatAgentName(a.agent_name)}</span>
                  <StatusBadge status={a.status} />
                </div>
                {a.task_description && <p className="text-xs text-[#8a96aa] mt-1.5 leading-relaxed line-clamp-2">{a.task_description}</p>}
                <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[10px] text-[#6f7d92]">
                  {a.duration_ms != null && <span>Duration {formatDuration(a.duration_ms)}</span>}
                  {typeof a.tokens_used === 'number' && a.tokens_used > 0 && <span>{a.tokens_used.toLocaleString()} tokens</span>}
                </div>
                {a.error_message && <p className="mt-2 text-[11px] text-rose-300/90">{a.error_message}</p>}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function WorkspaceSkeleton() {
  return (
    <div className="space-y-6 animate-fade-in">
      <div className="space-y-3">
        <Skeleton className="h-4 w-32" />
        <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-6 space-y-4">
          <Skeleton className="h-5 w-24 rounded-full" />
          <Skeleton className="h-7 w-2/3" />
          <Skeleton className="h-4 w-1/2" />
          <Skeleton className="h-2 w-full rounded-full" />
        </div>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-4">
        {[1, 2, 3, 4, 5].map((i) => (
          <div key={i} className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-4 space-y-3">
            <Skeleton className="h-10 w-10 rounded-xl" />
            <Skeleton className="h-4 w-28" />
            <Skeleton className="h-3 w-full" />
            <Skeleton className="h-3 w-2/3" />
          </div>
        ))}
      </div>
      <div className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-6 space-y-3">
        <Skeleton className="h-5 w-40" />
        <SkeletonText lines={4} />
      </div>
    </div>
  );
}