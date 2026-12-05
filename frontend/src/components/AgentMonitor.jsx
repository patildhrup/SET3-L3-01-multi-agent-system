import {
  CheckCircle2,
  Clock,
  Cpu,
  FileText,
  Loader2,
  Search,
  ShieldCheck,
  Sparkles,
  XCircle,
} from 'lucide-react';

const AGENT_META = [
  { key: 'orchestrator', label: 'Orchestrator', icon: Sparkles, desc: 'Plans & coordinates subtasks' },
  { key: 'researcher', label: 'Researcher', icon: Search, desc: 'Searches web via Tavily & ChromaDB' },
  { key: 'analyst', label: 'Analyst', icon: Cpu, desc: 'Synthesizes findings & trends' },
  { key: 'fact_checker', label: 'Fact Checker', icon: ShieldCheck, desc: 'Validates claims vs evidence' },
  { key: 'report_generator', label: 'Report Generator', icon: FileText, desc: 'Compiles 11-section report' },
];

const STATUS_BADGE = {
  idle: 'bg-slate-800 text-slate-400 border-slate-700',
  running: 'bg-indigo-500/20 text-indigo-300 border-indigo-500/40',
  completed: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  failed: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
  retrying: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
};

export default function AgentMonitor({ agentExecutions = [], liveAgentState = {}, currentAgent }) {
  const latestByAgent = {};
  for (const exec of agentExecutions) {
    latestByAgent[exec.agent_name] = exec;
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
      {AGENT_META.map((agent) => {
        const Icon = agent.icon;
        const dbRecord = latestByAgent[agent.key];
        const live = liveAgentState[agent.key];

        const status =
          live?.status ||
          dbRecord?.status ||
          (currentAgent === agent.key ? 'running' : 'idle');
        const task = live?.task_description || dbRecord?.task_description || agent.desc;
        const durationMs = live?.duration_ms ?? dbRecord?.duration_ms;
        const tokens = live?.tokens_used ?? dbRecord?.tokens_used ?? 0;
        const outputSummary = live?.output_summary || dbRecord?.output_summary;

        return (
          <div
            key={agent.key}
            className={`rounded-xl border p-3.5 transition-all ${
              status === 'running'
                ? 'bg-indigo-950/30 border-indigo-500/50 shadow-lg shadow-indigo-950/20'
                : 'bg-slate-900 border-slate-800'
            }`}
          >
            <div className="flex items-center justify-between gap-2 mb-2">
              <div className="flex items-center gap-2 min-w-0">
                <Icon className="h-4 w-4 text-indigo-400 shrink-0" />
                <span className="text-sm font-semibold text-white truncate">{agent.label}</span>
              </div>
              <span
                className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium capitalize ${
                  STATUS_BADGE[status] || STATUS_BADGE.idle
                }`}
              >
                {status === 'running' && <Loader2 className="h-3 w-3 animate-spin" />}
                {status === 'completed' && <CheckCircle2 className="h-3 w-3" />}
                {status === 'failed' && <XCircle className="h-3 w-3" />}
                {status}
              </span>
            </div>

            <p className="text-xs text-slate-400 line-clamp-2 min-h-[2rem]">{task}</p>

            <div className="mt-3 pt-2.5 border-t border-slate-800/80 flex items-center justify-between text-[11px] text-slate-400">
              <span className="inline-flex items-center gap-1">
                <Clock className="h-3 w-3" />
                {durationMs != null ? `${(durationMs / 1000).toFixed(1)}s` : '--'}
              </span>
              <span>{tokens > 0 ? `${tokens.toLocaleString()} tok` : '--'}</span>
            </div>

            {outputSummary && Object.keys(outputSummary).length > 0 && (
              <div className="mt-2 rounded-lg bg-slate-950/70 p-2 text-[11px] text-slate-300 space-y-0.5">
                {Object.entries(outputSummary)
                  .slice(0, 3)
                  .map(([k, v]) => (
                    <div key={k} className="truncate">
                      <span className="text-slate-500">{k.replace(/_/g, ' ')}:</span>{' '}
                      <span>{String(v)}</span>
                    </div>
                  ))}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

