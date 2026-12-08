import { useNavigate } from 'react-router-dom';
import { ArrowRight, Bot, Search, BarChart3, ShieldCheck, FileText, Sparkles, CheckCircle2 } from 'lucide-react';

const FEATURES = [
  { icon: Search, title: 'Deep web research', desc: 'Agents search, collect, and extract evidence from multiple live sources.' },
  { icon: BarChart3, title: 'Structured analysis', desc: 'Findings are synthesized into trends, insights, gaps, and clear takeaways.' },
  { icon: ShieldCheck, title: 'Claim verification', desc: 'A dedicated fact-checker validates claims against collected evidence.' },
  { icon: FileText, title: 'Report-ready output', desc: 'Get a clean, cited research report you can review, copy, or export.' },
];

const STEPS = [
  { num: '01', title: 'Ask a question', desc: 'Define the topic and choose research depth.' },
  { num: '02', title: 'Agents collaborate', desc: 'Planner, researcher, analyst, verifier, and writer run as a pipeline.' },
  { num: '03', title: 'Get a verified report', desc: 'Review sources, findings, and a structured final report.' },
];

export default function HomePage() {
  const navigate = useNavigate();

  return (
    <div className="min-h-screen bg-[#0b0f17] text-[#eef2f8]">
      {/* Top nav */}
      <header className="border-b border-[#182235] bg-[#0b0f17]/80 backdrop-blur-md sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <button onClick={() => navigate('/')} className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-[#6d8cff] to-[#8b7cff] flex items-center justify-center text-white shadow-lg shadow-[#6d8cff]/20">
              <Bot className="h-5 w-5" />
            </div>
            <span className="font-semibold text-[15px] tracking-tight text-[#f3f6fb]">Astra Research</span>
          </button>
          <div className="flex items-center gap-3">
            <button onClick={() => navigate('/history')} className="hidden sm:inline-flex text-sm text-[#9aa7bc] hover:text-[#eef2f8] px-3 py-2 transition-colors">
              History
            </button>
            <button
              onClick={() => navigate('/dashboard')}
              className="inline-flex items-center gap-2 rounded-xl bg-[#6d8cff] hover:bg-[#7c98ff] text-white px-4 py-2.5 text-sm font-semibold transition-all shadow-lg shadow-[#6d8cff]/20"
            >
              Go to dashboard
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="relative overflow-hidden">
        <div className="absolute inset-0 pointer-events-none" aria-hidden="true">
          <div className="absolute -top-24 right-0 h-96 w-96 rounded-full bg-[#6d8cff]/10 blur-3xl" />
          <div className="absolute top-40 -left-24 h-80 w-80 rounded-full bg-[#8b7cff]/10 blur-3xl" />
          <div className="absolute inset-0 bg-[linear-gradient(to_right,rgba(109,140,255,0.03)_1px,transparent_1px),linear-gradient(to_bottom,rgba(109,140,255,0.03)_1px,transparent_1px)] bg-[size:32px_32px]" />
        </div>

        <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20 sm:py-28 lg:py-32">
          <div className="max-w-3xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-[#2a3a55] bg-[#0f1522]/80 px-3 py-1 text-[11px] font-medium text-[#a9b9d4] mb-6">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
              Multi-agent AI research workspace
            </div>

            <h1 className="font-display text-4xl sm:text-5xl lg:text-6xl font-semibold tracking-tight leading-[1.06] text-[#f5f7fb]">
              Turn complex questions into
              <span className="block text-gradient">verified research reports.</span>
            </h1>

            <p className="mt-6 text-base sm:text-lg text-[#9aa7bc] max-w-2xl leading-relaxed">
              Astra coordinates specialized AI agents to plan, search, analyze, verify, and write — so you get source-backed answers instead of a single opaque response.
            </p>

            <div className="mt-10 flex flex-col sm:flex-row items-start sm:items-center gap-4">
              <button
                onClick={() => navigate('/dashboard')}
                className="inline-flex items-center gap-2 rounded-xl bg-[#6d8cff] hover:bg-[#7c98ff] text-white px-6 py-3.5 text-sm font-semibold transition-all shadow-lg shadow-[#6d8cff]/25"
              >
                Go to dashboard
                <ArrowRight className="h-4 w-4" />
              </button>
              <div className="flex items-center gap-4 text-sm text-[#8a96aa]">
                <span className="inline-flex items-center gap-2"><CheckCircle2 className="h-4 w-4 text-emerald-400" />Live agent workflow</span>
                <span className="inline-flex items-center gap-2"><CheckCircle2 className="h-4 w-4 text-emerald-400" />Cited reports</span>
              </div>
            </div>
          </div>

          {/* Product preview */}
          <div className="mt-16 rounded-2xl border border-[#22304a] bg-[#111827]/80 backdrop-blur-sm shadow-2xl shadow-black/30 overflow-hidden">
            <div className="px-4 py-3 border-b border-[#1e293b] flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="h-2.5 w-2.5 rounded-full bg-[#f87171]/70" />
                <span className="h-2.5 w-2.5 rounded-full bg-[#fbbf24]/70" />
                <span className="h-2.5 w-2.5 rounded-full bg-[#34d399]/70" />
              </div>
              <span className="text-[11px] text-[#6b7a91] font-mono">research workspace</span>
              <div className="w-14" />
            </div>
            <div className="p-6 sm:p-8 grid grid-cols-1 lg:grid-cols-5 gap-4">
              {[
                { name: 'Research Planner', status: 'Completed', color: 'text-emerald-300' },
                { name: 'Web Researcher', status: 'Completed', color: 'text-emerald-300' },
                { name: 'Analyst Agent', status: 'Running', color: 'text-[#a9bcff]' },
                { name: 'Fact Checker', status: 'Pending', color: 'text-[#8a96aa]' },
                { name: 'Report Writer', status: 'Pending', color: 'text-[#8a96aa]' },
              ].map((a, i) => (
                <div key={a.name} className="rounded-xl border border-[#22304a] bg-[#0f1522] p-4">
                  <div className="flex items-center justify-between mb-3">
                    <span className="text-[10px] font-mono text-[#6b7a91]">0{i + 1}</span>
                    <span className={`text-[10px] font-medium ${a.color}`}>{a.status}</span>
                  </div>
                  <p className="text-sm font-medium text-[#eef2f8]">{a.name}</p>
                  <div className="mt-3 h-1 rounded-full bg-[#1a2438] overflow-hidden">
                    <div className={`h-full rounded-full ${a.status === 'Completed' ? 'w-full bg-emerald-400/70' : a.status === 'Running' ? 'w-2/3 bg-[#6d8cff]' : 'w-0'}`} />
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Features */}
      <section className="border-t border-[#182235] bg-[#0d1320]">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20">
          <div className="max-w-2xl mb-12">
            <p className="text-[11px] font-semibold tracking-[0.16em] uppercase text-[#7f8fb0] mb-3">Why Astra</p>
            <h2 className="font-display text-3xl sm:text-4xl font-semibold tracking-tight text-[#f5f7fb]">Built for real research workflows.</h2>
            <p className="mt-4 text-[#9aa7bc] leading-relaxed">Every run uses a transparent multi-agent pipeline with live status, collected sources, and a final report you can trust and inspect.</p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {FEATURES.map((f) => {
              const Icon = f.icon;
              return (
                <div key={f.title} className="rounded-2xl border border-[#1f2a3d] bg-[#121826] p-6">
                  <div className="h-10 w-10 rounded-xl bg-[#6d8cff]/12 flex items-center justify-center text-[#8da2ff] mb-4">
                    <Icon className="h-5 w-5" />
                  </div>
                  <h3 className="text-base font-semibold text-[#f0f4fa]">{f.title}</h3>
                  <p className="mt-2 text-sm text-[#9aa7bc] leading-relaxed">{f.desc}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* How it works */}
      <section className="border-t border-[#182235]">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-12 items-start">
            <div>
              <p className="text-[11px] font-semibold tracking-[0.16em] uppercase text-[#7f8fb0] mb-3">How it works</p>
              <h2 className="font-display text-3xl sm:text-4xl font-semibold tracking-tight text-[#f5f7fb]">From question to report in one flow.</h2>
              <p className="mt-4 text-[#9aa7bc] leading-relaxed max-w-lg">Start from the dashboard, watch agents work in real time, and open a structured report with sources and verification.</p>
              <button
                onClick={() => navigate('/dashboard')}
                className="mt-8 inline-flex items-center gap-2 rounded-xl bg-[#6d8cff] hover:bg-[#7c98ff] text-white px-5 py-3 text-sm font-semibold transition-all shadow-lg shadow-[#6d8cff]/20"
              >
                Open dashboard
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
            <div className="space-y-4">
              {STEPS.map((step) => (
                <div key={step.num} className="flex gap-4 rounded-2xl border border-[#1f2a3d] bg-[#121826] p-5">
                  <div className="font-mono text-sm text-[#8da2ff] mt-0.5">{step.num}</div>
                  <div>
                    <h3 className="text-sm font-semibold text-[#f0f4fa]">{step.title}</h3>
                    <p className="mt-1 text-sm text-[#9aa7bc] leading-relaxed">{step.desc}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="border-t border-[#182235]">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20">
          <div className="rounded-3xl border border-[#24324a] bg-gradient-to-br from-[#121a2d] to-[#101726] p-8 sm:p-12 text-center">
            <div className="inline-flex items-center justify-center h-12 w-12 rounded-2xl bg-[#6d8cff]/15 text-[#8da2ff] mb-5">
              <Sparkles className="h-6 w-6" />
            </div>
            <h2 className="font-display text-3xl sm:text-4xl font-semibold tracking-tight text-[#f5f7fb]">Ready to research smarter?</h2>
            <p className="mt-4 text-[#9aa7bc] max-w-xl mx-auto leading-relaxed">Open the dashboard, ask your question, and let the agent pipeline handle the rest.</p>
            <button
              onClick={() => navigate('/dashboard')}
              className="mt-8 inline-flex items-center gap-2 rounded-xl bg-[#6d8cff] hover:bg-[#7c98ff] text-white px-6 py-3.5 text-sm font-semibold transition-all shadow-lg shadow-[#6d8cff]/25"
            >
              Go to dashboard
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      </section>

      <footer className="border-t border-[#182235] py-8">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-4 text-sm text-[#6b7a91]">
          <span>Astra Research</span>
          <span>Multi-agent intelligence workspace</span>
        </div>
      </footer>
    </div>
  );
}
