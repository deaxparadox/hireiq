"use client";

import { apiClient } from '@/lib/apiClient';

export type CoverLetterTone = 'professional' | 'conversational' | 'formal';
export type CoverLetterSectionKey = 'opening' | 'value_proposition' | 'achievements' | 'closing';

export type CoverLetterSections = Record<CoverLetterSectionKey, string>;

export interface CoverLetterResponse {
  tone: CoverLetterTone;
  company_id: string;
  job_id: string;
  company_name?: string | null;
  job_title?: string | null;
  matched_skills: string[];
  sections: CoverLetterSections;
}

export async function generateCoverLetter(params: {
  companyId: string;
  jobId: string;
  tone: CoverLetterTone;
  sectionKey?: CoverLetterSectionKey;
  feedback?: string;
}): Promise<CoverLetterResponse> {
  return apiClient<CoverLetterResponse>('/api/application-materials/cover-letter', {
    method: 'POST',
    body: JSON.stringify({
      company_id: params.companyId,
      job_id: params.jobId,
      tone: params.tone,
      section_key: params.sectionKey,
      feedback: params.feedback ?? '',
    }),
  });
}
