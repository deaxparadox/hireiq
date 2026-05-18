import { useEffect, useRef, useState, useCallback } from 'react';
import { apiClient, ApiError, isApiAbortError } from '@/lib/apiClient';

const MAX_RESUME_BYTES = 5 * 1024 * 1024;

export type ResumeUploadStatus = 'idle' | 'uploading' | 'success' | 'error';

interface UseResumeUploadOptions {
  onSuccess?: (
    parsed: Record<string, unknown>,
    rawText: string,
    rawFilename: string,
    emailMismatch: boolean,
    resumeEmail: string,
  ) => void;
}

export function useResumeUpload({ onSuccess }: UseResumeUploadOptions = {}) {
  const [uploadStatus, setUploadStatus] = useState<ResumeUploadStatus>('idle');
  const [uploadMessage, setUploadMessage] = useState('');
  const uploadControllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    return () => {
      uploadControllerRef.current?.abort();
    };
  }, []);

  const resetUpload = useCallback(() => {
    setUploadStatus('idle');
    setUploadMessage('');
  }, []);

  const validateAndUpload = useCallback(async (file: File) => {
    setUploadMessage('');

    const lower = file.name.toLowerCase();
    if (!lower.endsWith('.pdf') && !lower.endsWith('.docx') && !file.type.match(/pdf|msword|wordprocessingml/)) {
      setUploadStatus('error');
      setUploadMessage('Please upload a PDF or Word document.');
      return;
    }
    if (file.size > MAX_RESUME_BYTES) {
      setUploadStatus('error');
      setUploadMessage('File must be 5 MB or smaller.');
      return;
    }

    setUploadStatus('uploading');
    uploadControllerRef.current?.abort();
    const controller = new AbortController();
    uploadControllerRef.current = controller;

    try {
      const fd = new FormData();
      fd.append('file', file);

      const data = await apiClient<{ parsed_profile?: Record<string, unknown>; raw_cv_text?: string; raw_cv_filename?: string; email_mismatch?: boolean; resume_email?: string }>('/user/upload-resume', {
        method: 'POST',
        signal: controller.signal,
        timeoutMs: 90_000,
        body: fd,
      });

      const parsed: Record<string, unknown> = data.parsed_profile || {};
      const rawText: string = typeof data.raw_cv_text === 'string' ? data.raw_cv_text : '';
      const rawFilename: string = typeof data.raw_cv_filename === 'string' ? data.raw_cv_filename : file.name;
      const emailMismatch = !!data.email_mismatch;
      const resumeEmail = typeof data.resume_email === 'string' ? data.resume_email : '';

      setUploadStatus('success');
      onSuccess?.(parsed, rawText, rawFilename, emailMismatch, resumeEmail);
    } catch (e: unknown) {
      if (isApiAbortError(e)) return;
      const msg = (() => {
        if (e instanceof ApiError && e.status === 429) {
          return `You're uploading too frequently. Please wait ${e.retryAfter ?? 60} seconds and try again.`;
        }
        if (e instanceof ApiError) return e.message;
        if (e instanceof Error) return e.message;
        return 'Upload failed. Please try again.';
      })();
      setUploadStatus('error');
      setUploadMessage(msg);
    } finally {
      if (uploadControllerRef.current === controller) {
        uploadControllerRef.current = null;
      }
    }
  }, [onSuccess]);

  return { uploadStatus, uploadMessage, validateAndUpload, resetUpload };
}
