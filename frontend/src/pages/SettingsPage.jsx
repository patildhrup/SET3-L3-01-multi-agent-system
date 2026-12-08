import { Info, Server, Database, Palette, Keyboard, ExternalLink, ShieldCheck } from 'lucide-react';

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1').replace(/\/$/, '');

export default function SettingsPage() {
  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <p className="text-xs font-semibold tracking-[0.16em] uppercase text-[#7f8fb0] mb-2">Workspace</p>
        <h1 className="text-2xl sm:text-3xl font-semibold text-[#f5f7fb] tracking-tight">Settings</h1>
        <p className="text-sm text-[#8a96aa] mt-1.5">Workspace preferences and integration details for this environment.</p>
      </div>

      <section className="rounded-2xl border border-[#1f2a3d] bg-[#121826] overflow-hidden">
        <div className="px-5 py-4 border-b border-[#1c2740] flex items-center gap-3">
          <div className="h-9 w-9 rounded-xl bg-[#6d8cff]/12 flex items-center justify-center text-[#8da2ff]">
            <Server className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-[#f0f4fa]">Backend connection</h2>
            <p className="text-xs text-[#7f8da3]">The frontend uses the configured API base URL.</p>
          </div>
        </div>
        <div className="p-5 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 py-2">
            <div>
              <p className="text-sm text-[#eaf0f8]">API base URL</p>
              <p className="text-xs text-[#7f8da3] mt-0.5">Configured via <code className="font-mono text-[#a9bcff]">VITE_API_BASE_URL</code>.</p>
            </div>
            <code className="text-xs font-mono text-[#c7d6ff] bg-[#0d1422] border border-[#24324a] px-3 py-2 rounded-lg break-all">{API_BASE_URL}</code>
          </div>
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 py-2 border-t border-[#1a2438]">
            <div>
              <p className="text-sm text-[#eaf0f8]">Live updates</p>
              <p className="text-xs text-[#7f8da3] mt-0.5">Research progress uses Server-Sent Events from the backend.</p>
            </div>
            <span className="inline-flex items-center gap-2 text-xs text-emerald-300 bg-emerald-400/10 border border-emerald-400/20 px-3 py-1.5 rounded-full">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
              SSE enabled
            </span>
          </div>
        </div>
      </section>

      <section className="rounded-2xl border border-[#1f2a3d] bg-[#121826] overflow-hidden">
        <div className="px-5 py-4 border-b border-[#1c2740] flex items-center gap-3">
          <div className="h-9 w-9 rounded-xl bg-[#22d3ee]/10 flex items-center justify-center text-[#67e8f9]">
            <Database className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-[#f0f4fa]">Data & storage</h2>
            <p className="text-xs text-[#7f8da3]">How research data is handled.</p>
          </div>
        </div>
        <div className="p-5 space-y-4 text-sm">
          <div className="flex items-start gap-3">
            <ShieldCheck className="h-4 w-4 text-emerald-400 mt-0.5 shrink-0" />
            <div>
              <p className="text-[#eaf0f8]">Research sessions and reports</p>
              <p className="text-xs text-[#7f8da3] mt-0.5 leading-relaxed">Sessions, sources, findings, verifications, and generated reports are stored and served by your configured backend services.</p>
            </div>
          </div>
          <div className="flex items-start gap-3 pt-2 border-t border-[#1a2438]">
            <Info className="h-4 w-4 text-[#8da2ff] mt-0.5 shrink-0" />
            <div>
              <p className="text-[#eaf0f8]">Saved reports</p>
              <p className="text-xs text-[#7f8da3] mt-0.5 leading-relaxed">“Saved Reports” bookmarks are stored locally in this browser for convenience. They don’t modify backend data.</p>
            </div>
          </div>
        </div>
      </section>

      <section className="rounded-2xl border border-[#1f2a3d] bg-[#121826] overflow-hidden">
        <div className="px-5 py-4 border-b border-[#1c2740] flex items-center gap-3">
          <div className="h-9 w-9 rounded-xl bg-[#a78bfa]/10 flex items-center justify-center text-[#c4b5fd]">
            <Palette className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-[#f0f4fa]">Appearance</h2>
            <p className="text-xs text-[#7f8da3]">Interface theme.</p>
          </div>
        </div>
        <div className="p-5">
          <div className="flex items-center justify-between gap-4">
            <div>
              <p className="text-sm text-[#eaf0f8]">Theme</p>
              <p className="text-xs text-[#7f8da3] mt-0.5">Dark mode is optimized for long research sessions.</p>
            </div>
            <span className="inline-flex items-center gap-2 rounded-lg border border-[#2a3650] bg-[#0f1522] px-3 py-2 text-sm text-[#d7e1f3]">
              <span className="h-2 w-2 rounded-full bg-[#6d8cff]" />
              Dark
            </span>
          </div>
        </div>
      </section>

      <section className="rounded-2xl border border-[#1f2a3d] bg-[#121826] overflow-hidden">
        <div className="px-5 py-4 border-b border-[#1c2740] flex items-center gap-3">
          <div className="h-9 w-9 rounded-xl bg-amber-400/10 flex items-center justify-center text-amber-300">
            <Keyboard className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-[#f0f4fa]">Shortcuts</h2>
            <p className="text-xs text-[#7f8da3]">Small productivity helpers.</p>
          </div>
        </div>
        <div className="p-5 space-y-3">
          <ShortcutRow keys={['Ctrl', 'Enter']} label="Start research from the query input" />
          <ShortcutRow keys={['Esc']} label="Close dialogs" />
        </div>
      </section>

      <div className="text-xs text-[#6b7a91] px-1">
        Astra Research UI — connected to your existing multi-agent research backend.
      </div>
    </div>
  );
}

function ShortcutRow({ keys, label }) {
  return (
    <div className="flex items-center justify-between gap-4 py-1">
      <span className="text-sm text-[#b9c7dc]">{label}</span>
      <div className="flex items-center gap-1">
        {keys.map((k, i) => (
          <span key={i} className="inline-flex items-center">
            <kbd className="font-sans text-[11px] px-2 py-1 rounded-md bg-[#182235] border border-[#26324a] text-[#c7d2e3] min-w-[2rem] text-center">{k}</kbd>
            {i < keys.length - 1 && <span className="mx-1 text-[#5f6f87]">+</span>}
          </span>
        ))}
      </div>
    </div>
  );
}
