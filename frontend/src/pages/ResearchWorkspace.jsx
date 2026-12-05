import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  FileText,
  Globe,
  Loader2,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts';
import AgentMonitor from '../components/AgentMonitor';
import MarkdownRenderer from '../components/MarkdownRenderer';
import { reportsApi, researchApi } from '../api/client';

const VERIFICATION_COLORS = {
  Verified: '#10b981',
  'Partially Verified': '#f59e0b',
  Unverified: '#64748b',
  Contradicted: '#ef4444',
};

export default function ResearchWorkspace() {
  const { sessionId } = useParams();
  const [session, setSession] = useState(null);
  const [agents, setAgents] = useState([]);
  const [sources, setSources] = useState([]);
  const [findings, setFindings] = useState([]);
  const [verifications, setVerifications] = useState([]);
  const [report, setReport] = useState(null);
  const [liveAgentState, setLiveAgentState] = useState({});
  const [events, setEvents] = useState([]);
  const [activeTab, setActiveTab] = useState('plan');
  const [error, setError] = useState('');
  const eventSourceRef = useRef(null);

  const fetchAll = useCallback(async () => {
    try {
      const [sess, ag, src, fnd, ver] = await Promise.all([
        researchApi.getSession(sessionId),
        researchApi.getAgents(sessionId),
        researchApi.getSources(sessionId),
        researchApi.getFindings(sessionId),
        researchApi.getVerification(sessionId),
      ]);
      setSession(sess);
      setAgents(Array.isArray(ag) ? ag : []);
      setSources(Array.isArray(src) ? src : []);
      setFindings(Array.isArray(fnd) ? fnd : []);
      setVerifications(Array.isArray(ver) ? ver : []);

      if (sess?.has_report) {
        try {
          const rep = await researchApi.getSessionReport(sessionId);
          setReport(rep);
        } catch {
          // ignore if not ready
        }
      }
    } catch (err) {
      setError(err?.response?.data?.detail || 'Failed to load research session.');
    }
  }, [sessionId]);

  useEffect(() => {
    const timer = setTimeout(() => {
      fetchAll();
    }, 0);
    return () => clearTimeout(timer);
  }, [fetchAll]);

  // Real-time SSE connection with automatic EventSource reconnection
  useEffect(() => {
    const streamUrl = researchApi.getStreamUrl(sessionId);
    const es = new EventSource(streamUrl);
    eventSourceRef.current = es;

    const handleEvent = (e) => {
      try {
        const data = JSON.parse(e.data);
        setEvents((prev) => [...prev.slice(-49), data]);

        if (data.agent_name) {
          setLiveAgentState((prev) => ({
            ...prev,
            [data.agent_name]: data,
          }));
        }

        setSession((prev) =>
          prev
            ? {
                ...prev,
                status: data.event_type === 'session_completed' ? 'completed' : data.event_type === 'session_failed' ? 'failed' : 'running',
                current_agent: data.agent_name || prev.current_agent,
                progress: data.progress ?? prev.progress,
                iteration_count: data.iteration ?? prev.iteration_count,
                error_message: data.error_message || prev.error_message,
              }
            : prev
        );

        if (['agent_completed', 'report_ready', 'session_completed', 'session_failed'].includes(data.event_type)) {
          fetchAll();
        }
        if (data.event_type === 'session_completed' || data.event_type === 'session_failed') {
          es.close();
        }
      } catch {
        // ignore malformed heartbeat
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

    return () => {
      es.close();
    };
  }, [sessionId, fetchAll]);

  const verificationStats = Object.keys(VERIFICATION_COLORS)
    .map((status) => ({
      name: status,
      value: verifications.filter((v) => v.status === status).length,
      color: VERIFICATION_COLORS[status],
    }))
    .filter((d) => d.value > 0);

  if (error && !session) {
    return (
      <div className="rounded-2xl bg-rose-950/30 border border-rose-500/30 p-6 text-rose-200">
        {error}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="rounded-2xl bg-slate-900 border border-slate-800 p-6 space-y-4">
        <div className="flex flex-col md:flex-row md:items-start justify-between gap-4">
          <div className="space-y-1">
            <div className="text-xs uppercase tracking-wider text-indigo-400 font-semibold">
              Research Workspace
            </div>
            <h1 className="text-xl font-bold text-white">{session?.query || 'Loading...'}</h1>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            <button
              onClick={fetchAll}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 px-3 py-1.5 text-xs text-slate-200 cursor-pointer"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh
            </button>
            {report?.id && (
              <Link
                to={`/reports/${report.id}`}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 px-3.5 py-1.5 text-xs font-semibold text-white"
              >
                <FileText className="h-3.5 w-3.5" />
                Open Full Report
              </Link>
            )}
          </div>
        </div>

        {/* Progress Bar */}
        <div className="space-y-1.5">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span className="flex items-center gap-2">
              {session?.status === 'running' && <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-400" />}
              {session?.status === 'completed' && <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />}
              Status: <strong className="text-slate-200 capitalize">{session?.status || 'pending'}</strong>
              {session?.iteration_count ? ` • Iteration ${session.iteration_count}/${session.max_iterations}` : ''}
              {session?.total_tokens ? ` • ${session.total_tokens.toLocaleString()} tokens` : ''}
            </span>
            <span>{session?.progress ?? 0}%</span>
          </div>
          <div className="h-2 w-full rounded-full bg-slate-800 overflow-hidden">
            <div
              className="h-full bg-indigo-500 transition-all duration-500"
              style={{ width: `${session?.progress ?? 0}%` }}
            />
          </div>
        </div>

        {session?.error_message && (
          <div className="rounded-lg bg-rose-500/10 border border-rose-500/30 p-3 text-xs text-rose-300 flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            {session.error_message}
          </div>
        )}
      </div>

      {/* 5-Agent Monitor */}
      <div className="space-y-2">
        <div className="text-sm font-semibold text-white">Real-Time Agent Pipeline</div>
        <AgentMonitor
          agentExecutions={agents}
          liveAgentState={liveAgentState}
          currentAgent={session?.current_agent}
        />
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-800 pb-2">
        {[
          { id: 'plan', label: `Plan & Timeline (${session?.tasks?.length || 0})` },
          { id: 'findings', label: `Findings (${findings.length})` },
          { id: 'sources', label: `Sources (${sources.length})` },
          { id: 'verification', label: `Verification (${verifications.length})` },
          { id: 'report', label: 'Report Preview' },
        ].map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`rounded-lg px-3.5 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
              activeTab === tab.id
                ? 'bg-indigo-600 text-white'
                : 'bg-slate-900 text-slate-400 hover:text-white'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Tab Content */}
      {activeTab === 'plan' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="rounded-2xl bg-slate-900 border border-slate-800 p-5 space-y-4">
            <h2 className="text-sm font-semibold text-white">Research Plan</h2>
            {session?.research_plan?.objective ? (
              <div className="space-y-3 text-xs text-slate-300">
                <div>
                  <span className="text-slate-400 font-medium">Objective: </span>
                  {session.research_plan.objective}
                </div>
                {session.research_plan.methodology && (
                  <div>
                    <span className="text-slate-400 font-medium">Methodology: </span>
                    {session.research_plan.methodology}
                  </div>
                )}
              </div>
            ) : (
              <p className="text-xs text-slate-400">Waiting for Orchestrator to generate plan...</p>
            )}

            <div className="space-y-2.5 pt-2">
              {(session?.tasks || []).map((t, i) => (
                <div key={t.id || i} className="rounded-xl bg-slate-950 border border-slate-800 p-3 space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-white">{t.title}</span>
                    <span className="text-[11px] capitalize text-indigo-300">{t.status}</span>
                  </div>
                  <p className="text-xs text-slate-400">{t.description}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-2xl bg-slate-900 border border-slate-800 p-5 space-y-3">
            <h2 className="text-sm font-semibold text-white">Live Execution Stream</h2>
            {events.length === 0 && agents.length === 0 ? (
              <p className="text-xs text-slate-400">Listening for agent events...</p>
            ) : (
              <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
                {(events.length > 0 ? events : agents).map((ev, idx) => (
                  <div key={idx} className="rounded-lg bg-slate-950 border border-slate-800 px-3 py-2 text-xs">
                    <div className="flex items-center justify-between text-slate-200 font-medium">
                      <span className="capitalize">{ev.agent_name || ev.event_type}</span>
                      <span className="text-[11px] text-slate-400">{ev.status}</span>
                    </div>
                    {ev.task_description && <div className="text-slate-400 mt-0.5">{ev.task_description}</div>}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {activeTab === 'findings' && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {findings.length === 0 ? (
            <div className="col-span-full text-sm text-slate-400">No findings recorded yet.</div>
          ) : (
            findings.map((f, idx) => (
              <div key={f.id || idx} className="rounded-2xl bg-slate-900 border border-slate-800 p-4 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-semibold text-white">{f.title}</span>
                  <span className="text-xs text-indigo-300">
                    {Math.round((f.confidence || 0.7) * 100)}% conf
                  </span>
                </div>
                <p className="text-xs text-slate-300 leading-relaxed">{f.summary}</p>
              </div>
            ))
          )}
        </div>
      )}

      {activeTab === 'sources' && (
        <div className="space-y-3">
          {sources.length === 0 ? (
            <div className="text-sm text-slate-400">No sources gathered yet.</div>
          ) : (
            sources.map((s, idx) => (
              <div key={s.id || idx} className="rounded-xl bg-slate-900 border border-slate-800 p-4 space-y-1.5">
                <div className="flex items-start justify-between gap-3">
                  <a
                    href={s.url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-sm font-semibold text-indigo-300 hover:text-indigo-200 flex items-center gap-1.5"
                  >
                    <Globe className="h-3.5 w-3.5 shrink-0" />
                    {s.title}
                    <ExternalLink className="h-3 w-3 shrink-0" />
                  </a>
                  <span className="text-[11px] text-slate-400 shrink-0">
                    Rel: {Math.round((s.relevance_score || 0) * 100)}% • Cred:{' '}
                    {Math.round((s.credibility_score || 0) * 100)}%
                  </span>
                </div>
                <div className="text-xs text-slate-500 break-all">{s.url}</div>
                <p className="text-xs text-slate-300">{s.snippet}</p>
              </div>
            ))
          )}
        </div>
      )}

      {activeTab === 'verification' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 space-y-3">
            {verifications.length === 0 ? (
              <div className="text-sm text-slate-400">No verification results yet.</div>
            ) : (
              verifications.map((v, idx) => (
                <div key={v.id || idx} className="rounded-xl bg-slate-900 border border-slate-800 p-4 space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-sm font-medium text-white">{v.claim}</span>
                    <span
                      className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold shrink-0"
                      style={{
                        backgroundColor: `${VERIFICATION_COLORS[v.status] || '#64748b'}22`,
                        color: VERIFICATION_COLORS[v.status] || '#cbd5e1',
                      }}
                    >
                      {v.status === 'Verified' ? (
                        <ShieldCheck className="h-3 w-3" />
                      ) : (
                        <ShieldAlert className="h-3 w-3" />
                      )}
                      {v.status}
                    </span>
                  </div>
                  {v.evidence_summary && <p className="text-xs text-slate-300">{v.evidence_summary}</p>}
                  {v.contradiction_notes && (
                    <p className="text-xs text-rose-300">Contradiction: {v.contradiction_notes}</p>
                  )}
                </div>
              ))
            )}
          </div>

          <div className="rounded-2xl bg-slate-900 border border-slate-800 p-5">
            <h3 className="text-sm font-semibold text-white mb-3">Claim Verification Breakdown</h3>
            {verificationStats.length === 0 ? (
              <p className="text-xs text-slate-400">Chart will appear after Fact Checker completes.</p>
            ) : (
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={verificationStats} dataKey="value" nameKey="name" innerRadius={45} outerRadius={75}>
                      {verificationStats.map((entry) => (
                        <Cell key={entry.name} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        </div>
      )}

      {activeTab === 'report' && (
        <div className="rounded-2xl bg-slate-900 border border-slate-800 p-6 space-y-4">
          {!report ? (
            <p className="text-sm text-slate-400">Report is not generated yet.</p>
          ) : (
            <>
              <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-800">
                <h2 className="text-lg font-bold text-white">{report.title}</h2>
                <a
                  href={reportsApi.getDownloadUrl(report.id)}
                  className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 px-4 py-2 text-xs font-semibold text-white"
                >
                  Download PDF
                </a>
              </div>
              <MarkdownRenderer content={report.markdown_content} />
            </>
          )}
        </div>
      )}
    </div>
  );
}

