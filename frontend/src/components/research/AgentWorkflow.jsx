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
  AlertTriangle,
} from 'lucide-react';
import { formatDuration } from '../../lib/utils';

const AGENT_META = [
  {
    key: 'orchestrator',
    label: 'Research Planner',
    icon: Sparkles,
    desc: 'Breaks the question into focused subtasks',
    accent: '#a78bfa',
  },
  {
    key: 'researcher',
    label: 'Web Researcher',
    icon: Search,
    desc: 'Gathers sources and evidence from the web',
    accent: '#60a5fa',
  },
  {
    key: 'analyst',
    label: 'Analyst Agent',
    icon: Cpu,
    desc: 'Synthesizes findings, trends, and gaps',
    accent: '#22d3ee',
  },
  {
    key: 'fact_checker',
    label: 'Fact Checker',
    icon: ShieldCheck,
    desc: 'Validates claims against collected evidence',
    accent: '#34d399',
  },
  {
    key: 'report_generator',
    label: 'Report Writer',
    icon: FileText,
    desc: 'Composes the final structured report',
    accent: '#f59e0b',
  },
];

const STATUS_META = {
  idle: { label: 'Pending', pill: 'bg-[#182235] text-[#8a96aa] border-[#2a3650]', dot: 'bg-[#6b7a91]' },
  pending: { label: 'Pending', pill: 'bg-[#182235] text-[#8a96aa] border-[#2a3650]', dot: 'bg-[#6b7a91]' },
  running: { label: 'Running', pill: 'bg-[#6d8cff]/12 text-[#a9bcff] border-[#6d8cff]/30', dot: 'bg-[#6d8cff]' },
  retrying: { label: 'Retrying', pill: 'bg-amber-400/10 text-amber-300 border-amber-400/25', dot: 'bg-amber-400' },
  completed: { label: 'Completed', pill: 'bg-emerald-400/10 text-emerald-300 border-emerald-400/25', dot: 'bg-emerald-400' },
  failed: { label: 'Failed', pill: 'bg-rose-400/10 text-rose-300 border-rose-400/25', dot: 'bg-rose-400' },
};

export default function AgentWorkflow({ agentExecutions = [], liveAgentState = {}, currentAgent, compact = false }) {
  const latestByAgent = {};
  for (const exec of agentExecutions) {
    latestByAgent[exec.agent_name] = exec;
  }

  return (
    <div className="relative">
      {/* Connector line (desktop) */}
      {!compact && (
        <div className="hidden xl:block absolute top-[44px] left-[10%] right-[10%] h-px bg-gradient-to-r from-transparent via-[#2a3a55] to-transparent" aria-hidden="true">
          <div className="absolute inset-0 bg-gradient-to-r from-[#6d8cff]/0 via-[#6d8cff]/30 to-[#6d8cff]/0" />
        </div>
      )}

      <div className={`grid grid-cols-1 sm:grid-cols-2 ${compact ? 'xl:grid-cols-5' : 'xl:grid-cols-5'} gap-4`}>
        {AGENT_META.map((agent, index) => {
          const Icon = agent.icon;
          const dbRecord = latestByAgent[agent.key];
          const live = liveAgentState[agent.key];
          const status = live?.status || dbRecord?.status || (currentAgent === agent.key ? 'running' : 'idle');
          const meta = STATUS_META[status] || STATUS_META.idle;
          const task = live?.task_description || dbRecord?.task_description || agent.desc;
          const durationMs = live?.duration_ms ?? dbRecord?.duration_ms;
          const tokens = live?.tokens_used ?? dbRecord?.tokens_used ?? 0;
          const outputSummary = live?.output_summary || dbRecord?.output_summary;
          const errorMsg = live?.error_message || dbRecord?.error_message;
          const isActive = status === 'running' || status === 'retrying';

          return (
            <div
              key={agent.key}
              className={`relative rounded-2xl border p-4 transition-all duration-300 ${
                isActive
                  ? 'bg-[#141c2e] border-[#6d8cff]/40 shadow-[0_0_0_1px_rgba(109,140,255,0.15),0_12px_32px_rgba(0,0,0,0.35)]'
                  : status === 'completed'
                  ? 'bg-[#121a28] border-emerald-500/20'
                  : status === 'failed'
                  ? 'bg-[#16141a] border-rose-500/25'
                  : 'bg-[#121826] border-[#1f2a3d] hover:border-[#2a3852]'
              }`}
            >
              {/* Step number */}
              <div className="flex items-start justify-between gap-3 mb-4">
                <div className="flex items-center gap-3">
                  <div
                    className="relative h-10 w-10 rounded-xl flex items-center justify-center shrink-0"
                    style={{ backgroundColor: `${agent.accent}14`, color: agent.accent, boxShadow: isActive ? `0 0 0 1px ${agent.accent}40, 0 8px 20px ${agent.accent}15` : `inset 0 0 0 1px ${agent.accent}25` }}
                  >
                    <Icon className="h-5 w-5" />
                    {isActive && (
                      <span className="absolute -top-1 -right-1 h-2.5 w-2.5 rounded-full bg-[#6d8cff]">
                        <span className="absolute inset-0 rounded-full bg-[#6d8cff] animate-ping opacity-60" />
                      </span>
                    )}
                  </div>
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="text-[10px] font-mono text-[#6b7a91]">0{index + 1}</span>
                      {status === 'completed' && <CheckCircle2 className="h-3 w-3 text-emerald-400" />}
                    </div>
                    <h3 className="text-sm font-semibold text-[#f0f4fa] leading-tight mt-0.5">{agent.label}</h3>
                  </div>
                </div>
              </div>

              <p className="text-xs text-[#8e9aaf] leading-relaxed min-h-[2.5rem] line-clamp-2">{task}</p>

              <div className="mt-4 flex items-center justify-between gap-2">
                <span className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-medium ${meta.pill}`}>
                  {status === 'running' || status === 'retrying' ? (
                    <Loader2 className="h-3 w-3 animate-spin" />
                  ) : status === 'completed' ? (
                    <CheckCircle2 className="h-3 w-3" />
                  ) : status === 'failed' ? (
                    <XCircle className="h-3 w-3" />
                  ) : (
                    <span className={`h-1.5 w-1.5 rounded-full ${meta.dot}`} />
                  )}
                  {meta.label}
                </span>
                <span className="inline-flex items-center gap-1 text-[10px] text-[#6f7d92] font-mono">
                  <Clock className="h-3 w-3" />
                  {formatDuration(durationMs)}
                </span>
              </div>

              {/* Output summary */}
              {outputSummary && typeof outputSummary === 'object' && Object.keys(outputSummary).length > 0 && (
                <div className="mt-3 pt-3 border-t border-[#1f2a3d] space-y-1">
                  {Object.entries(outputSummary).slice(0, 2).map(([k, v]) => (
                    <div key={k} className="flex items-baseline justify-between gap-2 text-[10px]">
                      <span className="text-[#6b7a91] capitalize truncate">{k.replace(/_/g, ' ')}</span>
                      <span className="text-[#b7c5da] font-mono shrink-0">{typeof v === 'number' ? v.toLocaleString() : String(v).slice(0, 28)}</span>
                    </div>
                  ))}
                  {tokens > 0 && (
                    <div className="flex items-baseline justify-between gap-2 text-[10px]">
                      <span className="text-[#6b7a91]">tokens</span>
                      <span className="text-[#b7c5da] font-mono">{tokens.toLocaleString()}</span>
                    </div>
                  )}
                </div>
              )}

              {status === 'failed' && errorMsg && (
                <div className="mt-3 flex items-start gap-2 text-[10px] text-rose-300/90 bg-rose-500/5 border border-rose-500/10 rounded-lg p-2">
                  <AlertTriangle className="h-3 w-3 mt-0.5 shrink-0" />
                  <span className="line-clamp-2">{errorMsg}</span>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

