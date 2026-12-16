import { useCallback, useState } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import Footer from '@/components/Footer'
import Navbar from '@/components/Navbar'
import ProtectedRoute from '@/components/ProtectedRoute'
import { AuthProvider } from '@/context/AuthContext'
import Analyzer from '@/pages/Analyzer'
import Dashboard from '@/pages/Dashboard'
import History from '@/pages/History'
import Home from '@/pages/Home'
import Jobs from '@/pages/Jobs'
import Login from '@/pages/Login'
import Register from '@/pages/Register'
import Resumes from '@/pages/Resumes'
import Results, { type CachedAnalysisMeta } from '@/pages/Results'
import type { AnalysisResponse, FullAnalysisResponse } from '@/types/analysis'

const SESSION_RESULT_KEY = 'resumeiq_last_analysis'
const SESSION_FILE_KEY = 'resumeiq_last_filename'
const SESSION_META_KEY = 'resumeiq_last_analysis_meta'

function loadStoredResult(): FullAnalysisResponse | null {
  try {
    const raw = sessionStorage.getItem(SESSION_RESULT_KEY)
    return raw ? (JSON.parse(raw) as FullAnalysisResponse) : null
  } catch {
    return null
  }
}

function loadStoredMeta(): CachedAnalysisMeta | null {
  try {
    const raw = sessionStorage.getItem(SESSION_META_KEY)
    return raw ? (JSON.parse(raw) as CachedAnalysisMeta) : null
  } catch {
    return null
  }
}

export default function App() {
  const [analysisResult, setAnalysisResult] = useState<FullAnalysisResponse | null>(loadStoredResult)
  const [analyzedFileName, setAnalyzedFileName] = useState<string | null>(() => {
    try {
      return sessionStorage.getItem(SESSION_FILE_KEY)
    } catch {
      return null
    }
  })
  const [cachedMeta, setCachedMeta] = useState<CachedAnalysisMeta | null>(loadStoredMeta)

  const clearCachedAnalysis = useCallback(() => {
    setAnalysisResult(null)
    setAnalyzedFileName(null)
    setCachedMeta(null)
    try {
      sessionStorage.removeItem(SESSION_RESULT_KEY)
      sessionStorage.removeItem(SESSION_FILE_KEY)
      sessionStorage.removeItem(SESSION_META_KEY)
    } catch {
      // Ignore storage errors cleanly
    }
  }, [])

  const handleAnalysisComplete = useCallback((analysis: AnalysisResponse) => {
    const meta: CachedAnalysisMeta = {
      id: analysis.id,
      resumeId: analysis.resumeId,
      jobDescriptionId: analysis.jobDescriptionId,
      createdAt: analysis.createdAt,
      jobTitle: analysis.jobTitle,
    }
    setAnalysisResult(analysis.analysisResult)
    setAnalyzedFileName(analysis.resumeFileName)
    setCachedMeta(meta)
    try {
      sessionStorage.setItem(SESSION_RESULT_KEY, JSON.stringify(analysis.analysisResult))
      sessionStorage.setItem(SESSION_FILE_KEY, analysis.resumeFileName)
      sessionStorage.setItem(SESSION_META_KEY, JSON.stringify(meta))
    } catch {
      // Ignore storage quota issues cleanly
    }
  }, [])

  const handleAnalysisDeleted = useCallback(
    (analysisId: string) => {
      if (!cachedMeta || cachedMeta.id === analysisId) {
        clearCachedAnalysis()
      }
    },
    [cachedMeta, clearCachedAnalysis]
  )

  const handleResumeDeleted = useCallback(
    (resumeId: string) => {
      if (!cachedMeta || cachedMeta.resumeId === resumeId) {
        clearCachedAnalysis()
      }
    },
    [cachedMeta, clearCachedAnalysis]
  )

  const handleJobDeleted = useCallback(
    (jobDescriptionId: string) => {
      if (!cachedMeta || cachedMeta.jobDescriptionId === jobDescriptionId) {
        clearCachedAnalysis()
      }
    },
    [cachedMeta, clearCachedAnalysis]
  )

  return (
    <AuthProvider onSessionCleared={clearCachedAnalysis}>
      <div className="min-h-screen flex flex-col bg-slate-50">
        <Navbar
          hasResults={analysisResult !== null}
          lastAnalysisId={cachedMeta?.id ?? null}
        />
        <main className="flex-1">
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            <Route
              path="/dashboard"
              element={
                <ProtectedRoute>
                  <Dashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/analyze"
              element={
                <ProtectedRoute>
                  <Analyzer onAnalysisComplete={handleAnalysisComplete} />
                </ProtectedRoute>
              }
            />
            <Route
              path="/analyzer"
              element={
                <ProtectedRoute>
                  <Analyzer onAnalysisComplete={handleAnalysisComplete} />
                </ProtectedRoute>
              }
            />
            <Route
              path="/history"
              element={
                <ProtectedRoute>
                  <History onAnalysisDeleted={handleAnalysisDeleted} />
                </ProtectedRoute>
              }
            />
            <Route
              path="/resumes"
              element={
                <ProtectedRoute>
                  <Resumes onResumeDeleted={handleResumeDeleted} />
                </ProtectedRoute>
              }
            />
            <Route
              path="/jobs"
              element={
                <ProtectedRoute>
                  <Jobs onJobDeleted={handleJobDeleted} />
                </ProtectedRoute>
              }
            />
            <Route
              path="/results/:id"
              element={
                <ProtectedRoute>
                  <Results
                    result={analysisResult}
                    fileName={analyzedFileName}
                    cachedMeta={cachedMeta}
                    onInvalidateCache={handleAnalysisDeleted}
                  />
                </ProtectedRoute>
              }
            />
            <Route
              path="/results"
              element={
                <ProtectedRoute>
                  <Results
                    result={analysisResult}
                    fileName={analyzedFileName}
                    cachedMeta={cachedMeta}
                    onInvalidateCache={handleAnalysisDeleted}
                  />
                </ProtectedRoute>
              }
            />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
        <Footer />
      </div>
    </AuthProvider>
  )
}
