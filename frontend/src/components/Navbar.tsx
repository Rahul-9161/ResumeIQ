import { Link, NavLink } from 'react-router-dom'
import { ArrowRight, Sparkles } from 'lucide-react'

interface NavbarProps {
  hasResults?: boolean
}

export default function Navbar({ hasResults = false }: NavbarProps) {
  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `text-sm font-medium transition-colors ${
      isActive ? 'text-indigo-600' : 'text-slate-600 hover:text-slate-900'
    }`

  return (
    <header className="sticky top-0 z-30 bg-white/95 backdrop-blur border-b border-slate-200">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
        <Link to="/" className="flex items-center gap-2.5 group">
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

        <nav aria-label="Primary Navigation" className="flex items-center gap-3.5 sm:gap-6">
          <NavLink to="/" end className={linkClass}>
            Home
          </NavLink>
          <NavLink to="/analyze" className={linkClass}>
            Analyzer
          </NavLink>
          {hasResults && (
            <NavLink to="/results" className={linkClass}>
              Results
            </NavLink>
          )}
          <Link
            to="/analyze"
            className="hidden sm:inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 transition-colors shadow-sm"
          >
            Get Started
            <ArrowRight className="w-4 h-4" />
          </Link>
        </nav>
      </div>
    </header>
  )
}
