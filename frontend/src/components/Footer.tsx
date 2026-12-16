import { Link } from 'react-router-dom'
import { Sparkles } from 'lucide-react'
import { useAuth } from '@/hooks/useAuth'

export default function Footer() {
  const { isAuthenticated } = useAuth()

  return (
    <footer className="bg-white border-t border-slate-200 mt-auto">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 py-8 flex flex-col sm:flex-row items-center justify-between gap-4">
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 rounded-md bg-indigo-600 text-white flex items-center justify-center">
            <Sparkles className="w-4 h-4" />
          </div>
          <div>
            <span className="text-sm font-bold text-slate-900">
              Resume<span className="text-indigo-600">IQ</span>
            </span>
            <span className="hidden sm:inline text-xs text-slate-500 ml-2">
              Your Resume. Your Career. Your Next Opportunity.
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-center gap-4 sm:gap-6 text-xs text-slate-500">
          <Link to={isAuthenticated ? '/dashboard' : '/'} className="hover:text-slate-900 transition-colors">
            {isAuthenticated ? 'Dashboard' : 'Overview'}
          </Link>
          <Link to="/analyzer" className="hover:text-slate-900 transition-colors">
            ATS Analyzer
          </Link>
          {isAuthenticated ? (
            <Link to="/history" className="hover:text-slate-900 transition-colors">
              History
            </Link>
          ) : (
            <Link to="/login" className="hover:text-slate-900 transition-colors">
              Sign In
            </Link>
          )}
          <span>Supports PDF &amp; DOCX up to 10 MB</span>
        </div>
      </div>
    </footer>
  )
}
