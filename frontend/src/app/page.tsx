'use client';

import { useState } from 'react';
import dynamic from 'next/dynamic';
import FileUpload from '@/components/FileUpload';
import LoadingProgress, { type AnalysisPhase } from '@/components/LoadingProgress';
import { AnalysisResult } from '@/types/analysis';

// recharts (used inside AnalysisDashboard) is a large dependency and is only
// needed once an analysis completes. Load it lazily so it stays out of the
// initial page bundle and first load is fast.
const AnalysisDashboard = dynamic(() => import('@/components/AnalysisDashboard'), {
  ssr: false,
  loading: () => (
    <div className="text-center py-12">
      <div className="animate-spin rounded-full h-16 w-16 border-b-2 border-indigo-600 mx-auto mb-4"></div>
      <p className="text-gray-600">Loading results…</p>
    </div>
  ),
});

export default function Home() {
  const [analysisResult, setAnalysisResult] = useState<AnalysisResult | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [phase, setPhase] = useState<AnalysisPhase>('uploading');
  const [percent, setPercent] = useState(0);
  const [stage, setStage] = useState<string | undefined>(undefined);

  const handleAnalysisComplete = (result: AnalysisResult) => {
    setAnalysisResult(result);
    setIsAnalyzing(false);
  };

  const handleAnalysisStart = () => {
    setIsAnalyzing(true);
    setAnalysisResult(null);
    setPhase('uploading');
    setPercent(0);
    setStage(undefined);
  };

  const handleProgress = (nextPhase: AnalysisPhase, nextPercent: number, nextStage?: string) => {
    setPhase(nextPhase);
    setPercent(nextPercent);
    if (nextStage !== undefined) setStage(nextStage);
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100">
      <div className="container mx-auto px-4 py-8">
        {/* Header */}
        <div className="text-center mb-12">
          <h1 className="text-5xl font-bold text-gray-900 mb-4">
            NotReal.ly
          </h1>
          <p className="text-xl text-gray-600 max-w-2xl mx-auto">
            Advanced deepfake detection powered by multi-modal AI analysis. 
            Upload a video to get an authenticity score and detailed analysis.
          </p>
        </div>

        {/* Main Content */}
        <div className="max-w-4xl mx-auto">
          {!analysisResult && !isAnalyzing && (
            <FileUpload
              onAnalysisStart={handleAnalysisStart}
              onAnalysisComplete={handleAnalysisComplete}
              onProgress={handleProgress}
            />
          )}

          {isAnalyzing && <LoadingProgress phase={phase} percent={percent} stage={stage} />}
          
          {analysisResult && (
            <AnalysisDashboard 
              result={analysisResult} 
              onNewAnalysis={() => {
                setAnalysisResult(null);
                setIsAnalyzing(false);
              }}
            />
          )}
        </div>
      </div>
    </div>
  );
}