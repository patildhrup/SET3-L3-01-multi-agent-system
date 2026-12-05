import { NavLink } from 'react-router-dom';
import { Bot, History, Home, LayoutDashboard, Sparkles } from 'lucide-react';

export default function Layout({ children }) {
  const navClass = ({ isActive }) =>
    `flex items-center gap-2.5 rounded-lg px-3.5 py-2 text-sm font-medium transition-colors ${isActive
      ? 'bg-indigo-600 text-white shadow-sm'
      : 'text-slate-300 hover:bg-slate-800 hover:text-white'
    }`;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col md:flex-row">
      <aside className="w-full md:w-64 bg-slate-900 border-b md:border-b-0 md:border-r border-slate-800 p-4 flex flex-col gap-6">
        <div className="flex items-center gap-3 px-2 py-1">
          <div className="h-9 w-9 rounded-xl bg-indigo-600/20 border border-indigo-500/40 flex items-center justify-center text-indigo-400">
            <Bot className="h-5 w-5" />
          </div>
          <div>
            <div className="font-semibold text-sm text-white tracking-tight">AI Research Agent</div>
            <div className="text-xs text-slate-400 flex items-center gap-1">
              <Sparkles className="h-3 w-3 text-indigo-400" />
              Multi-Agent LangGraph
            </div>
          </div>
        </div>

        <nav className="flex md:flex-col gap-1.5">
          <NavLink to="/" end className={navClass}>
            <Home className="h-4 w-4" />
            Home
          </NavLink>
          <NavLink to="/dashboard" className={navClass}>
            <LayoutDashboard className="h-4 w-4" />
            Dashboard
          </NavLink>
          <NavLink to="/history" className={navClass}>
            <History className="h-4 w-4" />
            Research History
          </NavLink>
        </nav>

        <div className="mt-auto hidden md:block rounded-xl bg-slate-800/60 border border-slate-700/60 p-3.5 text-xs text-slate-400 space-y-1.5">
          <div className="font-medium text-slate-200">5-Agent Pipeline</div>
          <div>1. Orchestrator</div>
          <div>2. Research (Tavily)</div>
          <div>3. Analysis (No Web)</div>
          <div>4. Fact Checker</div>
          <div>5. Report Generator</div>
        </div>
      </aside>

      <main className="flex-1 min-w-0 p-4 md:p-8 max-w-7xl mx-auto w-full">{children}</main>
    </div>
  );
}

