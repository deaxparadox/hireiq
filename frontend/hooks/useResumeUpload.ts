import { useState, useCallback } from 'react';
import { apiClient, ApiError } from '@/lib/apiClient';

const MAX_RESUME_BYTES = 5 * 1024 * 1024;

export type ResumeUploadStatus = 'idle' | 'uploading' | 'success' | 'error';

interface UseResumeUploadOptions {
  onSuccess?: (parsed: Record<string, unknown>, rawText: string, rawFilename: string) => void;
}

export function useResumeUpload({ onSuccess }: UseResumeUploadOptions = {}) {
  const [uploadStatus, setUploadStatus] = useState<ResumeUploadStatus>('idle');
  const [uploadMessage, setUploadMessage] = useState('');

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

    try {
      const fd = new FormData();
      fd.append('file', file);

      const data = await apiClient<{ parsed_profile?: Record<string, unknown>; raw_cv_text?: string; raw_cv_filename?: string }>('/user/upload-resume', {
        method: 'POST',
        body: fd,
      });

      const parsed: Record<string, unknown> = data.parsed_profile || {};
      const rawText: string = typeof data.raw_cv_text === 'string' ? data.raw_cv_text : '';
      const rawFilename: string = typeof data.raw_cv_filename === 'string' ? data.raw_cv_filename : file.name;

      setUploadStatus('success');
      onSuccess?.(parsed, rawText, rawFilename);
    } catch (e: unknown) {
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
    }
  }, [onSuccess]);

  return { uploadStatus, uploadMessage, validateAndUpload, resetUpload };
}
