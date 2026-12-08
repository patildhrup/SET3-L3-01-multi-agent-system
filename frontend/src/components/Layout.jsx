import { useState } from 'react';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  Bot,
  History,
  LayoutDashboard,
  Plus,
  Bookmark,
  Menu,
  X,
  Sparkles,
  ChevronRight,
} from 'lucide-react';

const navItems = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/history', label: 'Research History', icon: History },
  { to: '/saved', label: 'Saved Reports', icon: Bookmark },
];

export default function Layout({ children }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();

  const handleNewResearch = () => {
    setMobileOpen(false);
    navigate('/dashboard', { state: { focusNew: true } });
  };

  const NavLinks = ({ onNavigate }) => (
    <nav className="flex flex-col gap-1">
      {navItems.map((item) => {
        const Icon = item.icon;
        return (
          <NavLink
            key={item.to}
            to={item.to}
            onClick={onNavigate}
            className={({ isActive }) =>
              `group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all duration-150 ${
                isActive
                  ? 'bg-[#6d8cff]/14 text-[#eef2f8] shadow-[inset_0_0_0_1px_rgba(109,140,255,0.28)]'
                  : 'text-[#9aa7bc] hover:text-[#eef2f8] hover:bg-[#182235]'
              }`
            }
          >
            {({ isActive }) => (
              <>
                <Icon className={`h-4.5 w-4.5 shrink-0 ${isActive ? 'text-[#8da2ff]' : 'text-[#7f8da3] group-hover:text-[#b7c6de]'}`} />
                <span className="flex-1">{item.label}</span>
                {isActive && <span className="h-1.5 w-1.5 rounded-full bg-[#6d8cff]" />}
              </>
            )}
          </NavLink>
        );
      })}
    </nav>
  );

  const SidebarContent = ({ onNavigate }) => (
    <div className="flex flex-col h-full">
      {/* Brand */}
      <div className="px-4 pt-5 pb-6">
        <button
          onClick={() => { onNavigate?.(); navigate('/'); }}
          className="flex items-center gap-3 group w-full text-left"
        >
          <div className="h-10 w-10 rounded-xl bg-gradient-to-br from-[#6d8cff] to-[#8b7cff] flex items-center justify-center text-white shadow-lg shadow-[#6d8cff]/20">
            <Bot className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <div className="font-semibold text-[15px] text-[#f3f6fb] tracking-tight leading-tight">Astra Research</div>
            <div className="text-[11px] text-[#7f8da3] flex items-center gap-1 mt-0.5">
              <Sparkles className="h-3 w-3 text-[#8da2ff]" />
              Multi-Agent Intelligence
            </div>
          </div>
        </button>
      </div>

      {/* New Research */}
      <div className="px-3 mb-5">
        <button
          onClick={handleNewResearch}
          className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-[#6d8cff] hover:bg-[#7c98ff] text-white px-4 py-2.5 text-sm font-semibold transition-all duration-150 shadow-lg shadow-[#6d8cff]/20 hover:shadow-[#6d8cff]/30"
        >
          <Plus className="h-4 w-4" />
          New Research
        </button>
      </div>

      {/* Nav */}
      <div className="px-3 flex-1">
        <div className="px-3 mb-2 text-[10px] font-semibold tracking-[0.14em] uppercase text-[#6b7a91]">Workspace</div>
        <NavLinks onNavigate={onNavigate} />
      </div>

      {/* Bottom panel */}
      <div className="px-3 pb-4 mt-4 space-y-3">
        <div className="rounded-xl border border-[#1f2a3d] bg-[#0f1522]/70 p-3.5">
          <div className="flex items-center justify-between mb-2">
            <span className="text-[11px] font-medium text-[#c7d2e3]">Research Pipeline</span>
            <span className="text-[10px] text-[#6b7a91]">5 agents</span>
          </div>
          <div className="flex items-center gap-1">
            {['Plan', 'Search', 'Analyze', 'Verify', 'Write'].map((step, i) => (
              <div key={step} className="flex items-center gap-1 flex-1 min-w-0">
                <div className="h-1.5 flex-1 rounded-full bg-[#24324a] overflow-hidden">
                  <div className="h-full w-full bg-gradient-to-r from-[#6d8cff]/70 to-[#8b7cff]/50 rounded-full" style={{ opacity: 0.35 + i * 0.13 }} />
                </div>
              </div>
            ))}
          </div>
          <div className="mt-2 text-[10px] text-[#6b7a91]">Orchestrated by LangGraph</div>
        </div>

        <div className="flex items-center gap-3 rounded-xl px-3 py-2.5 border border-transparent hover:border-[#1f2a3d] hover:bg-[#121a2a] transition-colors">
          <div className="h-8 w-8 rounded-full bg-gradient-to-br from-[#2a3650] to-[#3a4766] border border-[#3a4766] flex items-center justify-center text-[11px] font-semibold text-[#d7e1f3]">
            R
          </div>
          <div className="min-w-0 flex-1">
            <div className="text-xs font-medium text-[#e6ebf5] truncate">Researcher</div>
            <div className="text-[10px] text-[#6b7a91] truncate">Local workspace</div>
          </div>
          <ChevronRight className="h-3.5 w-3.5 text-[#5f6f87]" />
        </div>
      </div>
    </div>
  );

  const isLanding = location.pathname === '/';

  return (
    <div className="min-h-screen bg-[#0b0f17] text-[#eef2f8] flex">
      {/* Desktop sidebar */}
      {!isLanding && (
        <aside className="hidden lg:flex lg:w-[272px] lg:flex-col lg:fixed lg:inset-y-0 border-r border-[#182235] bg-[#0f1522]/95 backdrop-blur-sm z-30">
          <SidebarContent />
        </aside>
      )}

      {/* Mobile header */}
      {!isLanding && (
        <div className="lg:hidden fixed top-0 left-0 right-0 z-40 h-14 border-b border-[#182235] bg-[#0f1522]/95 backdrop-blur-md flex items-center justify-between px-4">
          <button
            onClick={() => navigate('/')}
            className="flex items-center gap-2.5"
            aria-label="Go to home"
          >
            <div className="h-8 w-8 rounded-lg bg-gradient-to-br from-[#6d8cff] to-[#8b7cff] flex items-center justify-center text-white">
              <Bot className="h-4 w-4" />
            </div>
            <span className="font-semibold text-sm text-[#f3f6fb] tracking-tight">Astra Research</span>
          </button>
          <button
            onClick={() => setMobileOpen((v) => !v)}
            className="inline-flex items-center justify-center h-9 w-9 rounded-lg text-[#9aa7bc] hover:text-white hover:bg-[#182235] transition-colors"
            aria-label={mobileOpen ? 'Close menu' : 'Open menu'}
            aria-expanded={mobileOpen}
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      )}

      {/* Mobile drawer */}
      {!isLanding && mobileOpen && (
        <div className="lg:hidden fixed inset-0 z-50">
          <div className="absolute inset-0 bg-[#05080f]/60 backdrop-blur-[2px]" onClick={() => setMobileOpen(false)} />
          <aside className="absolute left-0 top-0 bottom-0 w-[min(300px,85vw)] bg-[#0f1522] border-r border-[#182235] shadow-2xl animate-fade-slide-in">
            <div className="absolute top-3 right-3">
              <button
                onClick={() => setMobileOpen(false)}
                className="h-9 w-9 inline-flex items-center justify-center rounded-lg text-[#9aa7bc] hover:text-white hover:bg-[#182235]"
                aria-label="Close menu"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <SidebarContent onNavigate={() => setMobileOpen(false)} />
          </aside>
        </div>
      )}

      {/* Main */}
      <div className={`flex-1 min-w-0 ${!isLanding ? 'lg:pl-[272px]' : ''}`}>
        <main className={`min-h-screen ${!isLanding ? 'pt-14 lg:pt-0' : ''}`}>
          <div className={isLanding ? '' : 'max-w-[1480px] mx-auto px-4 sm:px-6 lg:px-8 py-6 lg:py-8'}>
            <div key={location.pathname} className="animate-fade-slide-in">
              {children}
            </div>
          </div>
        </main>
      </div>
    </div>
  );
}
