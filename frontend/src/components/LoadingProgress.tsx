'use client';

export type AnalysisPhase = 'uploading' | 'analyzing';

interface LoadingProgressProps {
  phase: AnalysisPhase;
  /** Completion percentage (0-100). Real upload % when uploading, backend-reported % when analyzing. */
  percent: number;
  /** Backend pipeline stage key (analyzing phase only). */
  stage?: string;
}

const STAGE_LABELS: Record<string, string> = {
  queued: 'Queued',
  analyzing_video: 'Analyzing facial features',
  analyzing_audio: 'Analyzing audio',
  reading_metadata: 'Reading video metadata',
  finalizing: 'Running detection model',
  completed: 'Done',
  failed: 'Failed',
};

export default function LoadingProgress({ phase, percent, stage }: LoadingProgressProps) {
  const isUploading = phase === 'uploading';
  const clamped = Math.max(0, Math.min(100, Math.round(percent)));
  // Show a determinate bar whenever we have a real percentage; fall back to the
  // indeterminate animation only before the first backend progress arrives.
  const determinate = isUploading || clamped > 0;

  const heading = isUploading ? 'Uploading Video…' : 'Analyzing Video…';
  const subLabel = isUploading
    ? 'Sending your video to the analysis server.'
    : (stage && STAGE_LABELS[stage]) || 'Examining the video for deepfake indicators.';

  return (
    <div className="max-w-xl mx-auto text-center py-12">
      <h2 className="text-2xl font-semibold text-gray-900 mb-2">{heading}</h2>
      <p className="text-gray-600 mb-6">{subLabel}</p>

      {/* Progress track */}
      <div
        className="relative w-full h-3 bg-gray-200 rounded-full overflow-hidden"
        role="progressbar"
        aria-label={isUploading ? 'Upload progress' : 'Analysis progress'}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={determinate ? clamped : undefined}
      >
        {determinate ? (
          <div
            className="h-full bg-indigo-600 rounded-full transition-[width] duration-300 ease-out"
            style={{ width: `${clamped}%` }}
          />
        ) : (
          <div className="animate-indeterminate bg-indigo-600" />
        )}
      </div>

      <p className="mt-3 text-sm text-gray-500">{determinate ? `${clamped}%` : 'Starting…'}</p>
    </div>
  );
}
