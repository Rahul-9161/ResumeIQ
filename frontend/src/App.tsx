import { useState } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import Footer from '@/components/Footer'
import Navbar from '@/components/Navbar'
import Analyzer from '@/pages/Analyzer'
import Home from '@/pages/Home'
import Results from '@/pages/Results'
import type { FullAnalysisResponse } from '@/types/analysis'

const SESSION_RESULT_KEY = 'resumeiq_last_analysis'
const SESSION_FILE_KEY = 'resumeiq_last_filename'

function loadStoredResult(): FullAnalysisResponse | null {
  try {
    const raw = sessionStorage.getItem(SESSION_RESULT_KEY)
    return raw ? (JSON.parse(raw) as FullAnalysisResponse) : null
  } catch {
    return null
  }
}

export default function App() {
  const [analysisResult, setAnalysisResult] = useState<FullAnalysisResponse | null>(loadStoredResult)
  const [analyzedFileName, setAnalyzedFileName] = useState<string | null>(() =>
    sessionStorage.getItem(SESSION_FILE_KEY)
  )

  const handleAnalysisComplete = (result: FullAnalysisResponse, fileName: string) => {
    setAnalysisResult(result)
    setAnalyzedFileName(fileName)
    try {
      sessionStorage.setItem(SESSION_RESULT_KEY, JSON.stringify(result))
      sessionStorage.setItem(SESSION_FILE_KEY, fileName)
    } catch {
      // Ignore storage quota issues cleanly
    }
  }

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <Navbar hasResults={analysisResult !== null} />
      <main className="flex-1">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route
            path="/analyze"
            element={<Analyzer onAnalysisComplete={handleAnalysisComplete} />}
          />
          <Route
            path="/results"
            element={<Results result={analysisResult} fileName={analyzedFileName} />}
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      <Footer />
    </div>
  )
}
