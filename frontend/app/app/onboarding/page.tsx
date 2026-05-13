'use client';

import React, { useEffect, useRef, useState, Suspense } from 'react';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/hooks/useAuth';
import { useProfileOptional } from '@/contexts/ProfileContext';
import { useResumeUpload } from '@/hooks/useResumeUpload';
import { apiClient, isApiAbortError } from '@/lib/apiClient';
import { AkiraOnboarding } from '@/components/voice/AkiraOnboarding';
import { useAkira } from '@/contexts/AkiraContext';
import { Upload, Mic, ArrowRight, CheckCircle, FileText, X, AlertTriangle, RefreshCw } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { debugError, debugWarn } from '@/lib/debugLog';
import { getPostVoiceRoute } from '@/lib/profileJourney';

type Step = 'upload' | 'voice';

function OnboardingPage() {
  const router = useRouter();
  const { session, loading: authLoading } = useAuth();
  // P2.3: Refresh the shared profile cache after voice session ends so the
  // matches page sees fresh data without an extra fetch.
  const profileCtx = useProfileOptional();
  const { voiceConsent, setVoiceConsent } = useAkira();
  const voiceDoneControllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    return () => {
      voiceDoneControllerRef.current?.abort();
    };
  }, []);

  const [step, setStep] = useState<Step>('upload');
  const [selectedFileName, setSelectedFileName] = useState('');
  const [isDragOver, setIsDragOver] = useState(false);
  const [pendingMergeData, setPendingMergeData] = useState<{
    parsed: Record<string, unknown>;
    rawCvText: string;
    rawCvFilename: string;
  } | null>(null);
  const [mismatchResumeEmail, setMismatchResumeEmail] = useState('');
  const [mergeError, setMergeError] = useState(false);

  const doMerge = async (parsed: Record<string, unknown>, rawCvText: string, rawCvFilename: string): Promise<boolean> => {
    try {
      await apiClient('/user/apply-resume-merge', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          candidate_profile: parsed,
          raw_cv_text: rawCvText,
          raw_cv_filename: rawCvFilename,
        }),
      });
      return true;
    } catch (e) {
      debugError('CV merge failed:', e);
      return false;
    }
  };

  const { uploadStatus, uploadMessage, validateAndUpload, resetUpload } = useResumeUpload({
    onSuccess: async (parsed, rawCvText, rawCvFilename, emailMismatch, resumeEmail) => {
      if (emailMismatch) {
        debugWarn(`Resume email mismatch: CV contains ${resumeEmail}, which differs from account email`);
        setPendingMergeData({ parsed, rawCvText, rawCvFilename });
        setMismatchResumeEmail(resumeEmail);
        return;
      }
      const ok = await doMerge(parsed, rawCvText, rawCvFilename);
      if (!ok) {
        setPendingMergeData({ parsed, rawCvText, rawCvFilename });
        setMergeError(true);
      }
    },
  });

  const confirmMismatchMerge = async () => {
    if (!pendingMergeData) return;
    const ok = await doMerge(pendingMergeData.parsed, pendingMergeData.rawCvText, pendingMergeData.rawCvFilename);
    if (ok) {
      setPendingMergeData(null);
      setMismatchResumeEmail('');
    } else {
      setMismatchResumeEmail('');
      setMergeError(true);
    }
  };

  const retryMerge = async () => {
    if (!pendingMergeData) return;
    setMergeError(false);
    const ok = await doMerge(pendingMergeData.parsed, pendingMergeData.rawCvText, pendingMergeData.rawCvFilename);
    if (ok) {
      setPendingMergeData(null);
    } else {
      setMergeError(true);
    }
  };

  const dismissAndReset = () => {
    setPendingMergeData(null);
    setMismatchResumeEmail('');
    setMergeError(false);
    resetUpload();
  };

  // Auth guard
  React.useEffect(() => {
    if (!authLoading && !session?.access_token) {
      router.replace('/auth/login');
    }
  }, [authLoading, session?.access_token, router]);

  const handleFileUpload = async (file: File) => {
    if (!session?.access_token) return;
    setSelectedFileName(file.name);
    await validateAndUpload(file);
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

  // Accessibility / UX fix (#42): voice-free path. Sends the user straight
  // to /app/profile?incomplete=true where ProfileModal opens to the form
  // and highlights the fields the matches gate still needs. The CV upload
  // step has already populated resume_skills / education / work history;
  // the user typically only needs to add target_role to proceed.
  const handleSkipVoice = () => {
    router.replace('/app/profile?incomplete=true');
  };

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
    voiceDoneControllerRef.current?.abort();
    const controller = new AbortController();
    voiceDoneControllerRef.current = controller;

    for (let attempt = 0; attempt < maxRetries; attempt++) {
      try {
        const data = await apiClient<{ profile?: Record<string, unknown> }>('/user/profile', {
          signal: controller.signal,
        });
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
        if (isApiAbortError(e)) return;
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
      <div className="flex min-h-screen items-center justify-center bg-background">
        <div className="auth-spinner w-8 h-8" aria-hidden />
      </div>
    );
  }

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-background p-4">
      {/* Progress indicator */}
      <div className="mb-8 flex items-center gap-3">
        <div className={`flex h-8 w-8 items-center justify-center rounded-full text-[13px] font-bold ${step === 'upload' ? 'bg-primary text-white' : 'bg-primary/20 text-primary'}`}>
          {uploadStatus === 'success' && step !== 'upload' ? (
            <CheckCircle className="h-4 w-4" />
          ) : (
            '1'
          )}
        </div>
        <span className={`text-[13px] font-semibold ${step === 'upload' ? 'text-foreground' : 'text-muted-foreground'}`}>
          Upload CV
        </span>
        <ArrowRight className="h-4 w-4 text-muted-foreground" />
        <div className={`flex h-8 w-8 items-center justify-center rounded-full text-[13px] font-bold ${step === 'voice' ? 'bg-primary text-white' : 'bg-border text-muted-foreground'}`}>
          2
        </div>
        <span className={`text-[13px] font-semibold ${step === 'voice' ? 'text-foreground' : 'text-muted-foreground'}`}>
          Talk to Akira
        </span>
      </div>

      {step === 'upload' && (
        <div className="w-full max-w-lg">
          <div className="mb-6 text-center">
            <h1 className="text-[22px] font-bold text-foreground">
              Upload your CV
            </h1>
            <p className="mt-1.5 text-[14px] text-secondary-foreground">
              We'll extract your experience and skills automatically. You can always edit later.
            </p>
          </div>

          {/* Drop zone */}
          <label
            htmlFor="cv-upload"
            className={`block w-full cursor-pointer rounded-2xl border-2 border-dashed p-10 text-center transition-colors ${
              isDragOver
                ? 'border-primary bg-primary/5'
                : uploadStatus === 'success' && mergeError
                ? 'border-red-400 bg-red-50'
                : uploadStatus === 'success' && pendingMergeData
                ? 'border-primary bg-primary/5'
                : uploadStatus === 'success'
                ? 'border-green-400 bg-green-50'
                : uploadStatus === 'error'
                ? 'border-red-400 bg-red-50'
                : 'border-border bg-card hover:border-primary/60 hover:bg-primary/3'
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
                <div className="auth-spinner w-8 h-8 text-primary" />
                <p className="text-[14px] font-medium text-secondary-foreground">
                  Parsing your CV…
                </p>
              </div>
            ) : uploadStatus === 'success' && mergeError ? (
              <div className="flex flex-col items-center gap-3">
                <X className="h-10 w-10 text-red-500" />
                <p className="text-[15px] font-semibold text-red-700">{selectedFileName}</p>
                <p className="text-[13px] text-red-600">
                  CV was parsed but could not be saved. Please try again.
                </p>
              </div>
            ) : uploadStatus === 'success' && pendingMergeData ? (
              <div className="flex flex-col items-center gap-3">
                <AlertTriangle className="h-10 w-10 text-primary" />
                <p className="text-[15px] font-semibold text-primary">{selectedFileName}</p>
                <p className="text-[13px] text-primary">
                  This CV contains {mismatchResumeEmail}, which differs from your account email. Is this your resume?
                </p>
              </div>
            ) : uploadStatus === 'success' ? (
              <div className="flex flex-col items-center gap-3">
                <CheckCircle className="h-10 w-10 text-green-500" />
                <p className="text-[15px] font-semibold text-green-700">{selectedFileName}</p>
                <p className="text-[13px] text-green-600">CV uploaded and saved. Now let&apos;s talk to Akira to fill in anything else.</p>
              </div>
            ) : (
              <div className="flex flex-col items-center gap-3">
                <div className={`flex h-14 w-14 items-center justify-center rounded-2xl ${uploadStatus === 'error' ? 'bg-red-100' : 'bg-primary/10'}`}>
                  {uploadStatus === 'error' ? (
                    <X className="h-7 w-7 text-red-500" />
                  ) : (
                    <Upload className="h-7 w-7 text-primary" />
                  )}
                </div>
                <div>
                  <p className="text-[15px] font-semibold text-foreground">
                    {uploadStatus === 'error' ? 'Upload failed' : 'Drop your CV here'}
                  </p>
                  <p className="mt-0.5 text-[13px] text-muted-foreground">
                    {uploadStatus === 'error' ? uploadMessage : 'PDF or Word · max 5 MB · or click to browse'}
                  </p>
                </div>
              </div>
            )}
          </label>

          {/* Actions */}
          <div className="mt-5 flex flex-col gap-3">
            {uploadStatus === 'success' && mergeError && (
              <>
                <Button
                  type="button"
                  onClick={() => void retryMerge()}
                  className="flex w-full items-center justify-center gap-2 rounded-xl bg-primary px-6 py-3 text-[14px] font-bold text-white shadow-sm transition-all hover:opacity-90 active:scale-95 h-auto [&_svg]:size-auto"
                >
                  <RefreshCw className="h-4 w-4" />
                  Retry save
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  onClick={dismissAndReset}
                  className="flex w-full items-center justify-center gap-2 rounded-xl px-6 py-3 text-[14px] font-bold shadow-sm transition-all active:scale-95 h-auto"
                >
                  Upload a different CV
                </Button>
              </>
            )}
            {uploadStatus === 'success' && pendingMergeData && !mergeError && (
              <>
                <Button
                  type="button"
                  onClick={() => void confirmMismatchMerge()}
                  className="flex w-full items-center justify-center gap-2 rounded-xl bg-primary px-6 py-3 text-[14px] font-bold text-white shadow-sm transition-all hover:opacity-90 active:scale-95 h-auto [&_svg]:size-auto"
                >
                  <CheckCircle className="h-4 w-4" />
                  Yes, use this CV
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  onClick={dismissAndReset}
                  className="flex w-full items-center justify-center gap-2 rounded-xl px-6 py-3 text-[14px] font-bold shadow-sm transition-all active:scale-95 h-auto"
                >
                  Upload a different CV
                </Button>
              </>
            )}
            {uploadStatus === 'success' && !pendingMergeData && !mergeError && (
              <>
                <Button
                  type="button"
                  onClick={handleContinueToVoice}
                  className="flex w-full items-center justify-center gap-2 rounded-xl bg-primary px-6 py-3 text-[14px] font-bold text-white shadow-sm transition-all hover:opacity-90 active:scale-95 h-auto [&_svg]:size-auto"
                >
                  <Mic className="h-4 w-4" />
                  Continue to Akira
                </Button>
                {/* Accessibility / UX fix (#42): users without a microphone,
                    in a noisy environment, hearing impaired, or simply
                    preferring text need a way out of the mandatory voice
                    step. Routes to ProfileModal opened in incomplete mode. */}
                <Button
                  type="button"
                  variant="outline"
                  onClick={handleSkipVoice}
                  className="flex w-full items-center justify-center gap-2 rounded-xl px-6 py-3 text-[14px] font-bold shadow-sm transition-all active:scale-95 h-auto"
                >
                  Skip voice, continue with text
                </Button>
              </>
            )}
          </div>

          <p className="mt-4 text-center text-[12px] text-muted-foreground">
            <FileText className="mr-1 inline h-3.5 w-3.5" />
            Your CV is never shared with employers without your approval.
          </p>
        </div>
      )}

      {step === 'voice' && (
        <div className="w-full max-w-2xl">
          <div className="mb-6 text-center">
            <h1 className="text-[22px] font-bold text-foreground">
              Meet Akira
            </h1>
            <p className="mt-1.5 text-[14px] text-secondary-foreground">
              Tell Akira about your career goals. It takes about 3 minutes.
            </p>
          </div>
          <AkiraOnboarding
            onClose={handleVoiceDone}
            onSkip={handleSkipVoice}
            voiceConsent={voiceConsent}
            onVoiceConsentChange={setVoiceConsent}
          />
        </div>
      )}
    </div>
  );
}

export default function OnboardingPageWrapper() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center bg-background">
          <div className="auth-spinner w-8 h-8" aria-hidden />
        </div>
      }
    >
      <OnboardingPage />
    </Suspense>
  );
}
