'use client';

import React, { useState, Suspense } from 'react';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/hooks/useAuth';
import { useProfileOptional } from '@/contexts/ProfileContext';
import { apiClient, ApiError } from '@/lib/apiClient';
import { AkiraOnboarding } from '@/components/voice/AkiraOnboarding';
import { Upload, Mic, ArrowRight, CheckCircle, FileText, X } from 'lucide-react';
import { debugError } from '@/lib/debugLog';
import { getPostVoiceRoute } from '@/lib/profileJourney';

type Step = 'upload' | 'voice';
type UploadStatus = 'idle' | 'uploading' | 'success' | 'error';

const MAX_RESUME_BYTES = 5 * 1024 * 1024;

function OnboardingPage() {
  const router = useRouter();
  const { session, loading: authLoading } = useAuth();
  // P2.3: Refresh the shared profile cache after voice session ends so the
  // matches page sees fresh data without an extra fetch.
  const profileCtx = useProfileOptional();

  const [step, setStep] = useState<Step>('upload');
  const [uploadStatus, setUploadStatus] = useState<UploadStatus>('idle');
  const [uploadMessage, setUploadMessage] = useState('');
  const [selectedFileName, setSelectedFileName] = useState('');
  const [isDragOver, setIsDragOver] = useState(false);

  // Auth guard
  React.useEffect(() => {
    if (!authLoading && !session?.access_token) {
      router.replace('/auth/login');
    }
  }, [authLoading, session?.access_token, router]);

  const handleFileUpload = async (file: File) => {
    if (!file.type.match(/pdf|msword|wordprocessingml/)) {
      setUploadStatus('error');
      setUploadMessage('Please upload a PDF or Word document.');
      return;
    }
    if (file.size > MAX_RESUME_BYTES) {
      setUploadStatus('error');
      setUploadMessage('File must be 5 MB or smaller.');
      return;
    }
    if (!session?.access_token) {
      setUploadStatus('error');
      setUploadMessage('Sign in required.');
      return;
    }

    setSelectedFileName(file.name);
    setUploadStatus('uploading');
    setUploadMessage('');

    try {
      const fd = new FormData();
      fd.append('file', file);

      const uploadData: any = await apiClient('/user/upload-resume', {
        method: 'POST',
        body: fd,
      });

      const parsed = uploadData.parsed_profile || {};
      const rawCvText: string = uploadData.raw_cv_text || '';
      const rawCvFilename: string = file.name;

      // Auto-save parsed profile to DB
      await apiClient('/user/apply-resume-merge', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          candidate_profile: parsed,
          raw_cv_text: rawCvText,
          raw_cv_filename: rawCvFilename,
        }),
      });

      setUploadStatus('success');
      setUploadMessage('CV uploaded and saved. Now let\'s talk to Akira to fill in anything else.');
    } catch (e: unknown) {
      debugError('CV upload failed:', e);
      const msg =
        e instanceof ApiError
          ? e.message
          : e instanceof Error
          ? e.message
          : 'Upload failed. Please try again.';
      setUploadStatus('error');
      setUploadMessage(msg);
    }
  };

  const onFileInput = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) void handleFileUpload(file);
  };

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(false);
    const file = e.dataTransfer.files?.[0];
    if (file) void handleFileUpload(file);
  };

  const onDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(true);
  };

  const onDragLeave = () => setIsDragOver(false);

  const handleContinueToVoice = () => setStep('voice');

  const handleVoiceDone = async () => {
    if (!session?.access_token) {
      router.replace('/auth/login');
      return;
    }

    // P0.3: The voice agent saves to Supabase asynchronously via run_in_executor.
    // If the frontend reads the profile immediately after disconnect, the write
    // may not have landed yet. Retry a few times with short delays so we route
    // based on the actual saved profile, not a stale read.
    const maxRetries = 5;
    const retryDelayMs = 500;
    let lastProfile: Record<string, unknown> = {};

    for (let attempt = 0; attempt < maxRetries; attempt++) {
      try {
        const data: any = await apiClient('/user/profile');
        lastProfile = data.profile || {};

        // If the profile passes the matches gate, go straight to matches.
        // Otherwise keep retrying -- the async save may still be landing.
        const route = getPostVoiceRoute(lastProfile);
        if (route === '/app/matches') {
          // P2.3: Refresh the shared profile cache so the matches page (and
          // sidebar) sees the voice-collected data immediately.
          if (profileCtx) {
            profileCtx.mergeLocal(lastProfile);
            void profileCtx.refresh();
          }
          router.replace('/app/matches');
          return;
        }
      } catch (e) {
        debugError(`Profile fetch attempt ${attempt + 1} failed:`, e);
      }

      if (attempt < maxRetries - 1) {
        await new Promise((resolve) => setTimeout(resolve, retryDelayMs));
      }
    }

    // After all retries, push the latest profile into the shared cache and route.
    if (profileCtx) {
      profileCtx.mergeLocal(lastProfile);
      void profileCtx.refresh();
    }
    router.replace(getPostVoiceRoute(lastProfile));
  };

  if (authLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[var(--color-background)]">
        <div className="auth-spinner w-8 h-8" aria-hidden />
      </div>
    );
  }

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[var(--color-background)] p-4">
      {/* Progress indicator */}
      <div className="mb-8 flex items-center gap-3">
        <div className={`flex h-8 w-8 items-center justify-center rounded-full text-[13px] font-bold ${step === 'upload' ? 'bg-[var(--color-accent)] text-white' : 'bg-[var(--color-accent)]/20 text-[var(--color-accent)]'}`}>
          {uploadStatus === 'success' && step !== 'upload' ? (
            <CheckCircle className="h-4 w-4" />
          ) : (
            '1'
          )}
        </div>
        <span className={`text-[13px] font-semibold ${step === 'upload' ? 'text-[var(--color-text-primary)]' : 'text-[var(--color-text-muted)]'}`}>
          Upload CV
        </span>
        <ArrowRight className="h-4 w-4 text-[var(--color-text-muted)]" />
        <div className={`flex h-8 w-8 items-center justify-center rounded-full text-[13px] font-bold ${step === 'voice' ? 'bg-[var(--color-accent)] text-white' : 'bg-[var(--color-border)] text-[var(--color-text-muted)]'}`}>
          2
        </div>
        <span className={`text-[13px] font-semibold ${step === 'voice' ? 'text-[var(--color-text-primary)]' : 'text-[var(--color-text-muted)]'}`}>
          Talk to Akira
        </span>
      </div>

      {step === 'upload' && (
        <div className="w-full max-w-lg">
          <div className="mb-6 text-center">
            <h1 className="text-[22px] font-bold text-[var(--color-text-primary)]">
              Upload your CV
            </h1>
            <p className="mt-1.5 text-[14px] text-[var(--color-text-secondary)]">
              We'll extract your experience and skills automatically. You can always edit later.
            </p>
          </div>

          {/* Drop zone */}
          <label
            htmlFor="cv-upload"
            className={`block w-full cursor-pointer rounded-2xl border-2 border-dashed p-10 text-center transition-colors ${
              isDragOver
                ? 'border-[var(--color-accent)] bg-[var(--color-accent)]/5'
                : uploadStatus === 'success'
                ? 'border-green-400 bg-green-50'
                : uploadStatus === 'error'
                ? 'border-red-400 bg-red-50'
                : 'border-[var(--color-border)] bg-[var(--color-card)] hover:border-[var(--color-accent)]/60 hover:bg-[var(--color-accent)]/3'
            }`}
            onDrop={onDrop}
            onDragOver={onDragOver}
            onDragLeave={onDragLeave}
          >
            <input
              id="cv-upload"
              type="file"
              accept=".pdf,.doc,.docx"
              className="sr-only"
              onChange={onFileInput}
              disabled={uploadStatus === 'uploading'}
            />

            {uploadStatus === 'uploading' ? (
              <div className="flex flex-col items-center gap-3">
                <div className="auth-spinner w-8 h-8 text-[var(--color-accent)]" />
                <p className="text-[14px] font-medium text-[var(--color-text-secondary)]">
                  Parsing your CV…
                </p>
              </div>
            ) : uploadStatus === 'success' ? (
              <div className="flex flex-col items-center gap-3">
                <CheckCircle className="h-10 w-10 text-green-500" />
                <p className="text-[15px] font-semibold text-green-700">{selectedFileName}</p>
                <p className="text-[13px] text-green-600">{uploadMessage}</p>
              </div>
            ) : (
              <div className="flex flex-col items-center gap-3">
                <div className={`flex h-14 w-14 items-center justify-center rounded-2xl ${uploadStatus === 'error' ? 'bg-red-100' : 'bg-[var(--color-accent)]/10'}`}>
                  {uploadStatus === 'error' ? (
                    <X className="h-7 w-7 text-red-500" />
                  ) : (
                    <Upload className="h-7 w-7 text-[var(--color-accent)]" />
                  )}
                </div>
                <div>
                  <p className="text-[15px] font-semibold text-[var(--color-text-primary)]">
                    {uploadStatus === 'error' ? 'Upload failed' : 'Drop your CV here'}
                  </p>
                  <p className="mt-0.5 text-[13px] text-[var(--color-text-muted)]">
                    {uploadStatus === 'error' ? uploadMessage : 'PDF or Word · max 5 MB · or click to browse'}
                  </p>
                </div>
              </div>
            )}
          </label>

          {/* Actions */}
          <div className="mt-5 flex flex-col gap-3">
            {uploadStatus === 'success' && (
              <button
                type="button"
                onClick={handleContinueToVoice}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-[var(--color-accent)] px-6 py-3 text-[14px] font-bold text-white shadow-sm transition-all hover:opacity-90 active:scale-95"
              >
                <Mic className="h-4 w-4" />
                Continue to Akira
              </button>
            )}
          </div>

          <p className="mt-4 text-center text-[12px] text-[var(--color-text-muted)]">
            <FileText className="mr-1 inline h-3.5 w-3.5" />
            Your CV is never shared with employers without your approval.
          </p>
        </div>
      )}

      {step === 'voice' && (
        <div className="w-full max-w-2xl">
          <div className="mb-6 text-center">
            <h1 className="text-[22px] font-bold text-[var(--color-text-primary)]">
              Meet Akira
            </h1>
            <p className="mt-1.5 text-[14px] text-[var(--color-text-secondary)]">
              Tell Akira about your career goals. It takes about 3 minutes.
            </p>
          </div>
          <AkiraOnboarding onClose={handleVoiceDone} />
        </div>
      )}
    </div>
  );
}

export default function OnboardingPageWrapper() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center bg-[var(--color-background)]">
          <div className="auth-spinner w-8 h-8" aria-hidden />
        </div>
      }
    >
      <OnboardingPage />
    </Suspense>
  );
}
