// frontend/components/profile/ResumeTab.tsx
// Mercor-inspired resume tab with structured sections for companies to find candidates

import React from 'react';
import {
  PlusIcon,
  TrashIcon,
  DocumentArrowUpIcon,
  CheckCircleIcon,
  ExclamationTriangleIcon,
  ArrowPathIcon,
  ArrowDownTrayIcon,
  EyeIcon,
  EyeSlashIcon,
  DocumentTextIcon,
  XMarkIcon,
} from '@heroicons/react/24/outline';
import { useToast } from '../ui/Toast';
import { apiClient, ApiError } from '@/lib/apiClient';
import { getAuthHeaders } from '@/lib/authHeaders';
import { API_URL } from '@/lib/config';

// Types for resume data structures
interface Education {
  id: string;
  school: string;
  degree: string;
  major: string;
  startYear: string;
  endYear: string;
  gpa: string;
}

interface WorkExperience {
  id: string;
  company: string;
  role: string;
  startYear: string;
  endYear: string;
  city: string;
  country: string;
  description: string;
}

interface ResumeTabProps {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  profileData: Record<string, any>;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  onFieldChange: (key: string, value: any) => void;
  /** Sprint 3c Story 1: Bearer token for upload-resume (same as ProfileModal `userToken`) */
  userToken?: string | null;
  /** @deprecated use userToken */
  authToken?: string | null;
  highlightSkillsRequired?: boolean;
}

// Generate unique IDs
const generateId = () => Math.random().toString(36).substr(2, 9);

// Year options for dropdowns
const currentYear = new Date().getFullYear();
const yearOptions = ['Select year', ...Array.from({ length: 50 }, (_, i) => (currentYear - i).toString()), 'Present'];

const MAX_RESUME_BYTES = 5 * 1024 * 1024;

type CvUploadStatus = 'idle' | 'uploading' | 'success' | 'error';

function formatApiDetail(detail: unknown): string {
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((x: { msg?: string }) => (typeof x?.msg === 'string' ? x.msg : JSON.stringify(x)))
      .join('; ');
  }
  return 'Request failed';
}

/** Count populated resume buckets for Sprint 3c Story 1 success copy */
function countParsedResumeFields(parsed: Record<string, unknown>): number {
  let n = 0;
  for (const k of ['resume_full_name', 'resume_email', 'current_role', 'working_language_pref']) {
    const v = parsed[k];
    if (v != null && String(v).trim()) n += 1;
  }
  for (const k of ['resume_education', 'resume_work_experience', 'resume_skills', 'quantified_achievements']) {
    const v = parsed[k];
    if (Array.isArray(v) && v.length > 0) n += 1;
  }
  return n;
}

const ResumeTab: React.FC<ResumeTabProps> = ({
  profileData,
  onFieldChange,
  userToken,
  authToken,
  highlightSkillsRequired = false,
}) => {
  const toast = useToast();
  const bearerToken = (userToken ?? authToken)?.trim() ?? '';

  const [uploadStatus, setUploadStatus] = React.useState<CvUploadStatus>('idle');
  const [uploadMessage, setUploadMessage] = React.useState('');
  const [parsedFieldCount, setParsedFieldCount] = React.useState(0);
  const [recentUploadName, setRecentUploadName] = React.useState('');
  const [isDownloadingRawCv, setIsDownloadingRawCv] = React.useState(false);
  const savedResumeFilename = String(
    profileData.raw_cv_filename || profileData.resume_file_name || ''
  ).trim();
  const savedRawCvLength =
    typeof profileData.raw_cv_text === 'string' ? profileData.raw_cv_text.trim().length : 0;
  const [showRawCvPreview, setShowRawCvPreview] = React.useState(false);

  // Local state for skills input to allow free typing with spaces
  const [skillsInput, setSkillsInput] = React.useState<string>('');
  const [skillsInitialized, setSkillsInitialized] = React.useState(false);

  // Initialize skills input from profile data
  React.useEffect(() => {
    if (!skillsInitialized && profileData.resume_skills) {
      const raw = profileData.resume_skills;
      // DB may store skills as a comma-separated string or an array
      const skills = Array.isArray(raw) ? raw : typeof raw === 'string' ? raw.split(',').map((s: string) => s.trim()).filter(Boolean) : [];
      setSkillsInput(skills.join(', '));
      setSkillsInitialized(true);
    }
  }, [profileData.resume_skills, skillsInitialized]);
  const asArray = (v: unknown): any[] => (Array.isArray(v) ? v : []);

  // Helper to safely coerce profile data to an array.
  // DB may store these fields as plain strings instead of object arrays.
  const safeArray = (val: unknown): any[] => {
    if (Array.isArray(val)) return val;
    return [];
  };

  // Helper to get array data with defaults - ensure IDs exist
  const getEducation = (): Education[] => {
    const education = asArray(profileData.resume_education);
    // Map entries and ensure IDs exist - don't filter here so new empty entries show
    return education.map((edu: any) => ({
      ...edu,
      id: edu.id || generateId()
    }));
  };
  const getWorkExperience = (): WorkExperience[] => {
    const work = asArray(profileData.resume_work_experience);
    return work.map((w: any) => ({ ...w, id: w.id || generateId() }));
  };
  const getQuantifiedAchievements = (): string[] => {
    const qa = profileData.quantified_achievements;
    return Array.isArray(qa) ? qa : (typeof qa === 'string' && qa ? [qa] : []);
  };

  // Education handlers
  const addEducation = () => {
    const newEdu: Education = {
      id: generateId(),
      school: '',
      degree: '',
      major: '',
      startYear: '',
      endYear: '',
      gpa: '',
    };
    onFieldChange('resume_education', [...getEducation(), newEdu]);
  };

  const updateEducation = (id: string, field: keyof Education, value: string) => {
    const updated = getEducation().map(edu =>
      edu.id === id ? { ...edu, [field]: value } : edu
    );
    onFieldChange('resume_education', updated);
  };

  const removeEducation = (id: string) => {
    onFieldChange('resume_education', getEducation().filter(edu => edu.id !== id));
  };

  // Work Experience handlers
  const addWorkExperience = () => {
    const newWork: WorkExperience = {
      id: generateId(),
      company: '',
      role: '',
      startYear: '',
      endYear: '',
      city: '',
      country: '',
      description: '',
    };
    onFieldChange('resume_work_experience', [...getWorkExperience(), newWork]);
  };

  const updateWorkExperience = (id: string, field: keyof WorkExperience, value: string) => {
    const updated = getWorkExperience().map(work =>
      work.id === id ? { ...work, [field]: value } : work
    );
    onFieldChange('resume_work_experience', updated);
  };

  const removeWorkExperience = (id: string) => {
    onFieldChange('resume_work_experience', getWorkExperience().filter(work => work.id !== id));
  };

  // Quantified achievements handlers (list of strings, e.g. "17% YoY revenue", "scaled to 2M users")
  const addQuantifiedAchievement = () => {
    onFieldChange('quantified_achievements', [...getQuantifiedAchievements(), '']);
  };

  const updateQuantifiedAchievement = (index: number, value: string) => {
    const list = [...getQuantifiedAchievements()];
    list[index] = value;
    onFieldChange('quantified_achievements', list);
  };

  const removeQuantifiedAchievement = (index: number) => {
    const list = getQuantifiedAchievements().filter((_, i) => i !== index);
    onFieldChange('quantified_achievements', list);
  };

  // Skills handlers - use local state to allow free typing with spaces
  const handleSkillsInputChange = (value: string) => {
    setSkillsInput(value);
  };

  // Convert to array only on blur (when user leaves the field)
  const handleSkillsBlur = () => {
    const skills = skillsInput.split(',').map(s => s.trim()).filter(s => s);
    onFieldChange('resume_skills', skills);
  };

  // Get skills for display (tags below input)
  const getSkillsArray = (): string[] => {
    return skillsInput.split(',').map(s => s.trim()).filter(s => s);
  };

  const fileInputRef = React.useRef<HTMLInputElement>(null);

  /** Sprint 3c Story 1: push parsed CV into parent form (user reviews + Save with PUT) */
  const applyParsedCvToForm = React.useCallback(
    (parsed: Record<string, unknown>) => {
      const p = parsed || {};
      const str = (v: unknown) => (v == null ? '' : String(v).trim());

      if (str(p.resume_full_name)) onFieldChange('resume_full_name', str(p.resume_full_name));
      if (str(p.resume_email)) onFieldChange('resume_email', str(p.resume_email));
      if (str(p.current_role)) onFieldChange('current_role', str(p.current_role));
      if (str(p.working_language_pref))
        onFieldChange('working_language_pref', str(p.working_language_pref));

      const eduRaw = p.resume_education;
      if (Array.isArray(eduRaw) && eduRaw.length > 0) {
        const education = eduRaw.map((edu: Record<string, unknown>) => ({
          id: String(edu.id || generateId()),
          school: String(edu.school ?? ''),
          degree: String(edu.degree ?? ''),
          major: String(edu.major ?? ''),
          startYear: String(edu.startYear ?? edu.start_year ?? ''),
          endYear: String(edu.endYear ?? edu.end_year ?? ''),
          gpa: String(edu.gpa ?? ''),
        }));
        onFieldChange('resume_education', education);
      }

      const workRaw = p.resume_work_experience;
      if (Array.isArray(workRaw) && workRaw.length > 0) {
        const work = workRaw.map((w: Record<string, unknown>) => ({
          id: String(w.id || generateId()),
          company: String(w.company ?? ''),
          role: String(w.role ?? ''),
          startYear: String(w.startYear ?? w.start_year ?? ''),
          endYear: String(w.endYear ?? w.end_year ?? ''),
          city: String(w.city ?? ''),
          country: String(w.country ?? ''),
          description: String(w.description ?? ''),
        }));
        onFieldChange('resume_work_experience', work);
      }

      const skillsRaw = p.resume_skills;
      if (Array.isArray(skillsRaw) && skillsRaw.length > 0) {
        const skills = skillsRaw.map((s: unknown) => String(s).trim()).filter(Boolean);
        onFieldChange('resume_skills', skills);
        setSkillsInput(skills.join(', '));
        setSkillsInitialized(true);
      }

      const qaRaw = p.quantified_achievements;
      if (Array.isArray(qaRaw) && qaRaw.length > 0) {
        const qa = qaRaw.map((x: unknown) => String(x).trim()).filter(Boolean);
        onFieldChange('quantified_achievements', qa);
      }
    },
    [onFieldChange]
  );

  const resetCvUploadUi = () => {
    setUploadStatus('idle');
    setUploadMessage('');
    setParsedFieldCount(0);
  };

  const validateAndUpload = async (file: File) => {
    setUploadMessage('');
    const lower = file.name.toLowerCase();
    if (!lower.endsWith('.pdf') && !lower.endsWith('.docx')) {
      setUploadStatus('error');
      setUploadMessage('Please upload a PDF or DOCX file.');
      return;
    }
    if (file.size > MAX_RESUME_BYTES) {
      setUploadStatus('error');
      setUploadMessage('File must be 5 MB or smaller.');
      return;
    }
    if (!bearerToken) {
      setUploadStatus('error');
      setUploadMessage('Sign in required to upload a resume.');
      return;
    }

    setUploadStatus('uploading');
    try {
      const fd = new FormData();
      fd.append('file', file);
      const data = await apiClient<{ detail?: unknown; parsed_profile?: Record<string, unknown> }>(
        '/user/upload-resume',
        {
          method: 'POST',
          headers: { Authorization: `Bearer ${bearerToken}` },
          body: fd,
        }
      );
      const parsed = data.parsed_profile || {};
      applyParsedCvToForm(parsed);
      if (typeof (data as any).raw_cv_text === 'string' && (data as any).raw_cv_text.trim()) {
        onFieldChange('raw_cv_text', (data as any).raw_cv_text);
      }
      if (typeof (data as any).raw_cv_filename === 'string' && (data as any).raw_cv_filename.trim()) {
        onFieldChange('raw_cv_filename', (data as any).raw_cv_filename);
      }
      const n = countParsedResumeFields(parsed);
      setParsedFieldCount(n);
      setRecentUploadName(file.name);
      setUploadStatus('success');
      setUploadMessage(
        n > 0
          ? `Parsed ${n} field group${n === 1 ? '' : 's'} from your CV. Review and edit below, then save.`
          : 'CV parsed; add or fix details below, then save.'
      );
      toast.success('CV parsed', 'Fields below were filled from your file. Save when ready.');
    } catch (e: unknown) {
      const msg =
        e instanceof ApiError
          ? (typeof (e.body as any)?.detail !== 'undefined'
              ? formatApiDetail((e.body as any).detail)
              : e.message)
          : e instanceof Error
            ? e.message
            : 'Upload failed';
      setUploadStatus('error');
      setUploadMessage(msg);
      toast.error('CV upload failed', msg);
    }
  };

  const downloadRawCv = async () => {
    if (!savedRawCvLength) {
      toast.info('No raw CV available', 'Upload and save a resume before downloading raw CV text.');
      return;
    }

    setIsDownloadingRawCv(true);
    try {
      const response = await fetch(`${API_URL}/user/raw-cv`, {
        method: 'GET',
        headers: getAuthHeaders(),
        credentials: 'include',
      });

      if (!response.ok) {
        let message = `HTTP ${response.status}`;
        try {
          const body = await response.json();
          if (typeof body?.detail === 'string') {
            message = body.detail;
          }
        } catch {
          try {
            message = await response.text();
          } catch {
            // ignore
          }
        }
        throw new Error(message);
      }

      const blob = await response.blob();
      const disposition = response.headers.get('content-disposition') || '';
      const match = disposition.match(/filename="([^"]+)"/i);
      const fallback = `${(savedResumeFilename || 'resume').replace(/\.[^.]+$/, '') || 'resume'}-raw.txt`;
      const filename = match?.[1] || fallback;

      const url = window.URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = filename;
      anchor.click();
      window.URL.revokeObjectURL(url);
    } catch (e: unknown) {
      const message = e instanceof Error ? e.message : 'Failed to download raw CV';
      toast.error('Raw CV download failed', message);
    } finally {
      setIsDownloadingRawCv(false);
    }
  };

  const onDropZone = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    const f = e.dataTransfer.files?.[0];
    if (f) void validateAndUpload(f);
  };

  // Project handlers

  // Common input styles
  const inputClass = "w-full px-3 py-2 rounded-lg text-sm transition-colors duration-200 border-2 border-[var(--color-border)] focus:border-[var(--color-accent)] focus:outline-none";
  const labelClass = "block text-sm font-medium text-[var(--color-text-secondary)] mb-1";
  const sectionClass = "mb-8";
  const sectionTitleClass = "section-header-title mb-4";

  return (
    <div className="max-w-3xl space-y-8">
      {/* Header */}
      <div className="">
        <h3 className="section-header-title mb-1">Resume</h3>
        <p className="text-sm text-[var(--color-text-secondary)]">This will be shown to companies to find you opportunities</p>
      </div>

      {/* Contact Information */}
      <div className={sectionClass}>
        <h3 className="section-header-title mb-1">Contact Information</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className={labelClass}>Full Name *</label>
            <input
              type="text"
              className={inputClass}
              value={profileData.resume_full_name || ''}
              onChange={(e) => onFieldChange('resume_full_name', e.target.value)}
              placeholder="Your full name"
            />
          </div>
          <div>
            <label className={labelClass}>Email</label>
            <input
              type="email"
              className={inputClass}
              value={profileData.resume_email || ''}
              onChange={(e) => onFieldChange('resume_email', e.target.value)}
              placeholder="your@email.com"
            />
          </div>
        </div>
      </div>

      {/* Sprint 3c Story 1 + Story 15 backend: CV upload → form populate → user Save (PUT) */}
      <div className={sectionClass}>
        <h3 className={sectionTitleClass}>Resume file</h3>
        <p className="text-sm text-[var(--color-text-secondary)] mb-3">
          PDF or DOCX, max 5 MB. Uploading here fills the form for review before you save.
          If you already uploaded a CV during onboarding, its saved file details are shown below.
        </p>
        {savedResumeFilename && (
          <div className="mb-4 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3">
            <div className="flex items-start gap-3">
              <CheckCircleIcon className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" aria-hidden />
              <div className="flex-1">
                <p className="text-sm font-semibold text-emerald-800">Saved CV on file</p>
                <p className="text-sm text-emerald-700 break-all">{savedResumeFilename}</p>
                <p className="mt-1 text-xs text-emerald-700/80">
                  Parsed resume fields below were derived from this file.
                  {savedRawCvLength > 0 ? ` Document is stored for context.` : ''}
                </p>
                <div className="mt-4 flex flex-wrap gap-2">
                  {savedRawCvLength > 0 && (
                    <button
                      type="button"
                      onClick={() => setShowRawCvPreview(!showRawCvPreview)}
                      className="inline-flex items-center gap-2 rounded-lg border border-emerald-300 bg-white px-3 py-1.5 text-xs font-bold text-emerald-800 transition-all hover:bg-emerald-100 active:scale-95"
                    >
                      {showRawCvPreview ? <EyeSlashIcon className="h-3.5 w-3.5" /> : <EyeIcon className="h-3.5 w-3.5" />}
                      {showRawCvPreview ? 'Hide document' : 'View document'}
                    </button>
                  )}
                  {savedRawCvLength > 0 && (
                    <button
                      type="button"
                      onClick={() => void downloadRawCv()}
                      disabled={isDownloadingRawCv}
                      className="inline-flex items-center gap-2 rounded-lg border border-emerald-300 bg-white px-3 py-1.5 text-xs font-bold text-emerald-800 transition-all hover:bg-emerald-100 active:scale-95 disabled:opacity-60"
                    >
                      {isDownloadingRawCv ? (
                        <ArrowPathIcon className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <ArrowDownTrayIcon className="h-3.5 w-3.5" />
                      )}
                      Download as text
                    </button>
                  )}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Document Preview Window */}
        {showRawCvPreview && profileData.raw_cv_text && (
          <div className="mb-8 overflow-hidden rounded-2xl border border-gray-200 bg-[#FAFAFA] shadow-[0_4px_24px_rgba(0,0,0,0.06)] animate-in fade-in slide-in-from-top-2 duration-300">
            <div className="flex items-center justify-between border-b border-gray-200 bg-gray-50/80 px-5 py-3.5">
              <div className="flex items-center gap-2">
                <DocumentTextIcon className="h-4 w-4 text-gray-500" />
                <span className="text-[11px] font-bold uppercase tracking-wider text-gray-500">Document Reader</span>
              </div>
              <button 
                onClick={() => setShowRawCvPreview(false)}
                className="text-gray-400 hover:text-gray-600"
              >
                <XMarkIcon className="h-4 w-4" />
              </button>
            </div>
            <div className="relative max-h-[600px] overflow-y-auto bg-white p-8 md:p-12">
              {/* Paper effect */}
              <div className="mx-auto max-w-[800px] font-serif text-[15px] leading-relaxed text-[#1a1a1a] whitespace-pre-wrap">
                {profileData.raw_cv_text}
              </div>
              
              {/* Decorative side margins */}
              <div className="absolute left-0 top-0 h-full w-4 bg-gray-50/30 border-r border-gray-100/50"></div>
              <div className="absolute right-0 top-0 h-full w-4 bg-gray-50/30 border-l border-gray-100/50"></div>
            </div>
          </div>
        )}
        {uploadStatus === 'success' ? (
          <div className="space-y-4">
            {/* AI-Generated Success Card */}
            <div className="relative overflow-hidden rounded-2xl border border-emerald-100 bg-white p-6 shadow-[0_4px_20px_rgba(16,185,129,0.08)] animate-in fade-in zoom-in-95 duration-500">
              {/* Subtle AI gradient background */}
              <div className="absolute -right-8 -top-8 h-32 w-32 rounded-full bg-emerald-500/5 blur-3xl" />
              <div className="absolute -left-8 -bottom-8 h-32 w-32 rounded-full bg-blue-500/5 blur-3xl" />
              
              <div className="relative flex items-center gap-4">
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-0.5">
                    <p className="text-sm font-bold text-[#1a1a1a]">File Processed Successfully</p>
                    <span className="px-2 py-0.5 rounded-full bg-emerald-100 text-[10px] font-black uppercase tracking-widest text-emerald-700">AI Verified</span>
                  </div>
                  <p className="text-xs text-emerald-700/80 truncate font-medium">{recentUploadName}</p>
                </div>
              </div>
              

              <div className="mt-4 pt-4 border-t border-emerald-50">
                <p className="text-[11px] text-[#444444] leading-relaxed">
                  Your CV has been parsed and applied to the fields below. Please review before saving.
                </p>
              </div>
            </div>

            <div className="flex justify-center">
              <button
                type="button"
                onClick={() => resetCvUploadUi()}
                className="flex items-center gap-2 text-[13px] font-bold text-[#444444] hover:text-[#1a1a1a] transition-all group"
              >
                <div className="p-1.5 rounded-lg border border-gray-200 bg-white group-hover:border-gray-300 transition-colors">
                  <DocumentArrowUpIcon className="w-3.5 h-3.5" />
                </div>
                Upload a new resume
              </button>
            </div>
          </div>
        ) : (
          <div
            role="button"
            tabIndex={0}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') fileInputRef.current?.click();
            }}
            onDragOver={(e) => {
              e.preventDefault();
              e.stopPropagation();
            }}
            onDrop={onDropZone}
            className={`border-2 border-dashed rounded-lg p-6 text-center transition-colors ${
              uploadStatus === 'error'
                ? 'border-red-300 dark:border-red-800 bg-red-50/30 dark:bg-red-950/10'
                : 'border-[var(--color-border)] hover:border-[var(--color-accent-light)]'
            }`}
          >
            {uploadStatus === 'uploading' && (
              <>
                <ArrowPathIcon className="w-10 h-10 text-[var(--color-accent)] mx-auto mb-3 animate-spin" aria-hidden />
                <p className="text-sm font-medium text-[var(--color-text-primary)] mb-1">Parsing your CV…</p>
                <p className="text-xs text-[var(--color-text-secondary)]">This usually takes a few seconds</p>
              </>
            )}

            {uploadStatus === 'error' && (
              <>
                <ExclamationTriangleIcon className="w-10 h-10 text-red-600 dark:text-red-400 mx-auto mb-3" aria-hidden />
                <p className="text-sm font-medium text-red-800 dark:text-red-200 mb-1">Could not parse this file</p>
                <p className="text-xs text-[var(--color-text-secondary)] mb-4">{uploadMessage}</p>
                <button
                  type="button"
                  onClick={() => resetCvUploadUi()}
                  className="text-sm font-medium text-[var(--color-accent)] hover:underline"
                >
                  Try again
                </button>
              </>
            )}

            {uploadStatus === 'idle' && (
              <>
                <DocumentArrowUpIcon className="w-10 h-10 text-[var(--color-text-muted)] mx-auto mb-3" aria-hidden />
                <p className="text-sm text-[var(--color-text-secondary)] mb-2">
                  Drag and drop your resume here, or choose a file
                </p>
              </>
            )}

            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              className="hidden"
              id="resume-upload"
              disabled={uploadStatus === 'uploading'}
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) void validateAndUpload(file);
                e.target.value = '';
              }}
            />
            {uploadStatus === 'idle' && (
              <label
                htmlFor="resume-upload"
                className={`inline-block mt-2 px-4 py-2 rounded-xl text-sm font-medium transition-colors ${
                  bearerToken
                    ? 'bg-[var(--color-accent)] text-white cursor-pointer hover:bg-[var(--color-accent-hover)]'
                    : 'bg-[var(--color-border)] text-[var(--color-text-muted)] cursor-not-allowed'
                }`}
              >
                Choose file
              </label>
            )}
          </div>
        )}
      </div>

      {/* Current Role */}
      <div className={sectionClass}>
        <h3 className={sectionTitleClass}>Current Role</h3>
        <div>
          <label className={labelClass}>
            Current Job Title
            <span className="text-[var(--color-text-muted)] text-xs ml-2">(Your current or most recent position)</span>
          </label>
          <input
            type="text"
            className={inputClass}
            value={profileData.current_role || ''}
            onChange={(e) => onFieldChange('current_role', e.target.value)}
            placeholder="e.g., Senior Software Engineer"
          />
        </div>
      </div>

      {/* Education */}
      <div className={sectionClass}>
        <h3 className={sectionTitleClass}>Education</h3>
        <div className="space-y-4">
          {getEducation().map((edu) => (
            <div key={edu.id} className="bg-[var(--color-background)] rounded-lg p-4 border border-[var(--color-border)]">
              <div className="flex justify-between items-start mb-4">
                <div className="text-sm font-medium text-[var(--color-text-secondary)]">
                  {edu.degree && edu.school ? `${edu.degree} from ${edu.school}` : 'New Education'}
                </div>
                <button
                  onClick={() => removeEducation(edu.id)}
                  className="text-[var(--color-error)] hover:text-[var(--color-error)] p-1"
                  title="Remove"
                >
                  <TrashIcon className="w-4 h-4" />
                </button>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div>
                  <label className={labelClass}>School</label>
                  <input
                    type="text"
                    className={inputClass}
                    value={edu.school}
                    onChange={(e) => updateEducation(edu.id, 'school', e.target.value)}
                    placeholder="University name"
                  />
                </div>
                <div>
                  <label className={labelClass}>Degree</label>
                  <select
                    className={inputClass}
                    value={edu.degree}
                    onChange={(e) => updateEducation(edu.id, 'degree', e.target.value)}
                  >
                    <option value="">Select degree</option>
                    <option value="High School">High School</option>
                    <option value="Associate">Associate</option>
                    <option value="Bachelor of Arts">Bachelor of Arts</option>
                    <option value="Bachelor of Science">Bachelor of Science</option>
                    <option value="Bachelor of Engineering">Bachelor of Engineering</option>
                    <option value="Master of Arts">Master of Arts</option>
                    <option value="Master of Science">Master of Science</option>
                    <option value="Master of Business Administration">Master of Business Administration</option>
                    <option value="Doctor of Philosophy">Doctor of Philosophy</option>
                    <option value="Other">Other</option>
                  </select>
                </div>
                <div>
                  <label className={labelClass}>Start Year</label>
                  <select
                    className={inputClass}
                    value={edu.startYear}
                    onChange={(e) => updateEducation(edu.id, 'startYear', e.target.value)}
                  >
                    {yearOptions.filter(y => y !== 'Present').map(year => (
                      <option key={year} value={year === 'Select year' ? '' : year}>{year}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className={labelClass}>End Year</label>
                  <select
                    className={inputClass}
                    value={edu.endYear}
                    onChange={(e) => updateEducation(edu.id, 'endYear', e.target.value)}
                  >
                    {yearOptions.map(year => (
                      <option key={year} value={year === 'Select year' ? '' : year}>{year}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className={labelClass}>Major</label>
                  <input
                    type="text"
                    className={inputClass}
                    value={edu.major}
                    onChange={(e) => updateEducation(edu.id, 'major', e.target.value)}
                    placeholder="Field of study"
                  />
                </div>
                <div>
                  <label className={labelClass}>GPA</label>
                  <input
                    type="text"
                    className={inputClass}
                    value={edu.gpa}
                    onChange={(e) => updateEducation(edu.id, 'gpa', e.target.value)}
                    placeholder="Ex: 3.9"
                  />
                </div>
              </div>
            </div>
          ))}
          <button
            onClick={addEducation}
            className="flex items-center gap-2 text-[var(--color-accent)] hover:text-[var(--color-accent-hover)] font-medium text-sm"
          >
            <PlusIcon className="w-4 h-4" />
            Add Education
          </button>
        </div>
      </div>

      {/* Work Experience */}
      <div className={sectionClass}>
        <h3 className={sectionTitleClass}>Work Experience</h3>
        <div className="space-y-4">
          {getWorkExperience().map((work) => (
            <div key={work.id} className="bg-[var(--color-background)] rounded-lg p-4 border border-[var(--color-border)]">
              <div className="flex justify-between items-start mb-4">
                <div className="text-sm font-medium text-[var(--color-text-secondary)]">
                  {work.role && work.company ? `${work.role} at ${work.company}` : 'New Experience'}
                </div>
                <button
                  onClick={() => removeWorkExperience(work.id)}
                  className="text-[var(--color-error)] hover:text-[var(--color-error)] p-1"
                  title="Remove"
                >
                  <TrashIcon className="w-4 h-4" />
                </button>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div>
                  <label className={labelClass}>Company</label>
                  <input
                    type="text"
                    className={inputClass}
                    value={work.company}
                    onChange={(e) => updateWorkExperience(work.id, 'company', e.target.value)}
                    placeholder="Company name"
                  />
                </div>
                <div>
                  <label className={labelClass}>Role</label>
                  <input
                    type="text"
                    className={inputClass}
                    value={work.role}
                    onChange={(e) => updateWorkExperience(work.id, 'role', e.target.value)}
                    placeholder="Job title"
                  />
                </div>
                <div>
                  <label className={labelClass}>Start Year</label>
                  <select
                    className={inputClass}
                    value={work.startYear}
                    onChange={(e) => updateWorkExperience(work.id, 'startYear', e.target.value)}
                  >
                    {yearOptions.filter(y => y !== 'Present').map(year => (
                      <option key={year} value={year === 'Select year' ? '' : year}>{year}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className={labelClass}>End Year</label>
                  <select
                    className={inputClass}
                    value={work.endYear}
                    onChange={(e) => updateWorkExperience(work.id, 'endYear', e.target.value)}
                  >
                    {yearOptions.map(year => (
                      <option key={year} value={year === 'Select year' ? '' : year}>{year}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className={labelClass}>City</label>
                  <input
                    type="text"
                    className={inputClass}
                    value={work.city}
                    onChange={(e) => updateWorkExperience(work.id, 'city', e.target.value)}
                    placeholder="City"
                  />
                </div>
                <div>
                  <label className={labelClass}>Country</label>
                  <input
                    type="text"
                    className={inputClass}
                    value={work.country}
                    onChange={(e) => updateWorkExperience(work.id, 'country', e.target.value)}
                    placeholder="Country"
                  />
                </div>
                <div className="md:col-span-2">
                  <label className={labelClass}>Description</label>
                  <textarea
                    className={`${inputClass} min-h-[100px] resize-y`}
                    value={work.description}
                    onChange={(e) => updateWorkExperience(work.id, 'description', e.target.value)}
                    placeholder="Describe your responsibilities and achievements..."
                  />
                </div>
              </div>
            </div>
          ))}
          <button
            onClick={addWorkExperience}
            className="flex items-center gap-2 text-[var(--color-accent)] hover:text-[var(--color-accent-hover)] font-medium text-sm"
          >
            <PlusIcon className="w-4 h-4" />
            Add Work Experience
          </button>
        </div>
      </div>

      {/* Quantified achievements */}
      <div className={sectionClass}>
        <h3 className={sectionTitleClass}>Quantified achievements</h3>
        <p className="text-sm text-[var(--color-text-secondary)] mb-3">e.g. &quot;17% YoY revenue increase&quot;, &quot;scaled to 2M users&quot;</p>
        <div className="space-y-3">
          {getQuantifiedAchievements().map((item, index) => (
            <div key={index} className="flex items-center gap-2">
              <input
                type="text"
                className={`${inputClass} flex-1`}
                value={item}
                onChange={(e) => updateQuantifiedAchievement(index, e.target.value)}
                placeholder="Achievement with numbers or impact"
              />
              <button
                onClick={() => removeQuantifiedAchievement(index)}
                className="text-[var(--color-error)] hover:text-[var(--color-error)] p-2"
                title="Remove"
              >
                <TrashIcon className="w-4 h-4" />
              </button>
            </div>
          ))}
          <button
            onClick={addQuantifiedAchievement}
            className="flex items-center gap-2 text-[var(--color-accent)] hover:text-[var(--color-accent-hover)] font-medium text-sm"
          >
            <PlusIcon className="w-4 h-4" />
            Add achievement
          </button>
        </div>
      </div>

      {/* Skills */}
      <div className={`${sectionClass} ${highlightSkillsRequired && getSkillsArray().length === 0 ? 'border-red-300 ring-2 ring-red-100' : ''}`}>
        <div className="mb-3 flex items-center justify-between gap-3">
          <h3 className={sectionTitleClass}>Skills</h3>
          {highlightSkillsRequired && getSkillsArray().length === 0 && (
            <span className="rounded-full bg-red-50 px-2.5 py-1 text-xs font-semibold text-red-700">
              Required for Matches
            </span>
          )}
        </div>
        <div>
          <label className={labelClass}>Enter skills separated by commas</label>
          <input
            type="text"
            className={inputClass}
            value={skillsInput}
            onChange={(e) => handleSkillsInputChange(e.target.value)}
            onBlur={handleSkillsBlur}
            placeholder="Project Management, Data Analysis, Leadership, Python..."
          />
          {getSkillsArray().length > 0 && (
            <div className="flex flex-wrap gap-2 mt-3">
              {getSkillsArray().map((skill, index) => (
                <span
                  key={index}
                  className="px-3 py-1 bg-[var(--color-accent-light)] text-[var(--color-accent)] rounded-full text-sm font-medium"
                >
                  {skill}
                </span>
              ))}
            </div>
          )}
        </div>
      </div>

    </div>
  );
};

export default ResumeTab;
