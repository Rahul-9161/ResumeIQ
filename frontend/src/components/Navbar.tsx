import { useState } from 'react'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import { ArrowRight, LogOut, Menu, Sparkles, User, X } from 'lucide-react'
import { useAuth } from '@/hooks/useAuth'

interface NavbarProps {
  hasResults?: boolean
  lastAnalysisId?: string | null
}

export default function Navbar({ hasResults = false, lastAnalysisId = null }: NavbarProps) {
  const { isAuthenticated, user, logout } = useAuth()
  const navigate = useNavigate()
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)

  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `text-sm font-medium transition-colors whitespace-nowrap ${
      isActive ? 'text-indigo-600' : 'text-slate-600 hover:text-slate-900'
    }`

  const mobileLinkClass = ({ isActive }: { isActive: boolean }) =>
    `block px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
      isActive ? 'bg-indigo-50 text-indigo-700' : 'text-slate-700 hover:bg-slate-100'
    }`

  const handleLogout = () => {
    setMobileMenuOpen(false)
    logout()
    navigate('/login', { replace: true })
  }

  const latestResultPath = lastAnalysisId ? `/results/${lastAnalysisId}` : '/results'

  return (
    <header className="sticky top-0 z-30 bg-white/95 backdrop-blur border-b border-slate-200">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
        <Link
          to={isAuthenticated ? '/dashboard' : '/'}
          onClick={() => setMobileMenuOpen(false)}
          className="flex items-center gap-2.5 group shrink-0"
        >
          <div className="w-9 h-9 rounded-lg bg-indigo-600 text-white flex items-center justify-center shadow-sm group-hover:bg-indigo-700 transition-colors">
            <Sparkles className="w-5 h-5" />
          </div>
          <div className="leading-tight">
            <span className="text-lg font-bold tracking-tight text-slate-900">
              Resume<span className="text-indigo-600">IQ</span>
            </span>
            <p className="hidden sm:block text-[11px] text-slate-500">
              Your Resume. Your Career. Your Next Opportunity.
            </p>
          </div>
        </Link>

        {isAuthenticated ? (
          <>
            <nav
              aria-label="Primary Navigation"
              className="hidden lg:flex items-center gap-5"
            >
              <NavLink to="/dashboard" className={linkClass}>
                Dashboard
              </NavLink>
              <NavLink to="/analyzer" className={linkClass}>
                Analyzer
              </NavLink>
              <NavLink to="/history" className={linkClass}>
                History
              </NavLink>
              <NavLink to="/resumes" className={linkClass}>
                Resumes
              </NavLink>
              <NavLink to="/jobs" className={linkClass}>
                Jobs
              </NavLink>
              {hasResults && (
                <NavLink to={latestResultPath} className={linkClass}>
                  Latest Report
                </NavLink>
              )}
            </nav>

            <div className="hidden lg:flex items-center gap-3 shrink-0">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-slate-100 border border-slate-200 text-xs font-medium text-slate-700 max-w-[160px]">
                <User className="w-3.5 h-3.5 text-indigo-600 shrink-0" />
                <span className="truncate">{user?.name}</span>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-slate-700 text-sm font-medium hover:bg-slate-50 transition-colors"
              >
                <LogOut className="w-3.5 h-3.5" />
                <span>Log Out</span>
              </button>
            </div>

            <button
              type="button"
              onClick={() => setMobileMenuOpen((prev) => !prev)}
              aria-expanded={mobileMenuOpen}
              aria-controls="mobile-nav-menu"
              aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
              className="lg:hidden inline-flex items-center justify-center p-2 rounded-lg border border-slate-200 text-slate-700 hover:bg-slate-100 transition-colors"
            >
              {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </>
        ) : (
          <nav aria-label="Primary Navigation" className="flex items-center gap-3.5 sm:gap-5">
            <NavLink to="/" end className={linkClass}>
              Home
            </NavLink>
            <NavLink to="/login" className={linkClass}>
              Sign In
            </NavLink>
            <Link
              to="/register"
              className="inline-flex items-center gap-1.5 px-3.5 sm:px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs sm:text-sm font-semibold hover:bg-indigo-700 transition-colors shadow-sm"
            >
              Get Started
              <ArrowRight className="w-4 h-4 hidden sm:inline" />
            </Link>
          </nav>
        )}
      </div>

      {isAuthenticated && mobileMenuOpen && (
        <div
          id="mobile-nav-menu"
          className="lg:hidden border-t border-slate-200 bg-white px-4 py-3 space-y-1 shadow-sm"
        >
          <NavLink
            to="/dashboard"
            onClick={() => setMobileMenuOpen(false)}
            className={mobileLinkClass}
          >
            Dashboard
          </NavLink>
          <NavLink
            to="/analyzer"
            onClick={() => setMobileMenuOpen(false)}
            className={mobileLinkClass}
          >
            Analyzer
          </NavLink>
          <NavLink
            to="/history"
            onClick={() => setMobileMenuOpen(false)}
            className={mobileLinkClass}
          >
            History
          </NavLink>
          <NavLink
            to="/resumes"
            onClick={() => setMobileMenuOpen(false)}
            className={mobileLinkClass}
          >
            Resumes
          </NavLink>
          <NavLink
            to="/jobs"
            onClick={() => setMobileMenuOpen(false)}
            className={mobileLinkClass}
          >
            Jobs
          </NavLink>
          {hasResults && (
            <NavLink
              to={latestResultPath}
              onClick={() => setMobileMenuOpen(false)}
              className={mobileLinkClass}
            >
              Latest Report
            </NavLink>
          )}

          <div className="pt-2 mt-2 border-t border-slate-200 flex items-center justify-between gap-2">
            <div className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-700 min-w-0">
              <User className="w-3.5 h-3.5 text-indigo-600 shrink-0" />
              <span className="truncate">{user?.name}</span>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-slate-700 text-xs font-medium hover:bg-slate-50 transition-colors shrink-0"
            >
              <LogOut className="w-3.5 h-3.5" />
              Log Out
            </button>
          </div>
        </div>
      )}
    </header>
  )
}
