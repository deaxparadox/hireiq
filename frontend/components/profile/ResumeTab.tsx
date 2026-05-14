// frontend/components/profile/ResumeTab.tsx
// Mercor-inspired resume tab with structured sections for companies to find candidates

import React from 'react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import {
  Plus,
  Trash2,
  FileUp,
  CheckCircle2,
  AlertTriangle,
  RefreshCw,
  Download,
  Eye,
  EyeOff,
  FileText,
  X,
} from 'lucide-react';
import { useToast } from '../ui/Toast';
import { useAuth } from '@/hooks/useAuth';
import { useResumeUpload } from '@/hooks/useResumeUpload';
import { getAuthHeaders } from '@/lib/authHeaders';
import { API_URL } from '@/lib/config';
import type { ProfileFieldValue } from '@/types';
import { ConfirmModal } from '../custom-ui/ConfirmModal';

// Types for resume data structures
interface Education {
  [key: string]: unknown;
  id: string;
  school: string;
  degree: string;
  major: string;
  startYear: string;
  endYear: string;
  gpa: string;
}

interface WorkExperience {
  [key: string]: unknown;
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
  profileData: Record<string, ProfileFieldValue>;
  onFieldChange: (key: string, value: ProfileFieldValue) => void;
  /** Sprint 3c Story 1: Bearer token for upload-resume (same as ProfileModal `userToken`) */
  userToken?: string | null;
  /** @deprecated use userToken */
  authToken?: string | null;
  highlightSkillsRequired?: boolean;
}

// Generate unique IDs. crypto.randomUUID() is the standard browser API for
// non-collidable IDs (avoids the Math.random hydration-risk pattern flagged
// in audit F8). Falls back if the runtime is too old.
const generateId = () => {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return Math.random().toString(36).slice(2, 11);
};

// Year options for dropdowns
const currentYear = new Date().getFullYear();
const yearOptions = ['Select year', ...Array.from({ length: 50 }, (_, i) => (currentYear - i).toString()), 'Present'];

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

const MAX_RESUME_HISTORY = 5;
const RESUME_HISTORY_STORAGE_KEY_PREFIX = 'trajectry_resume_history_v1';
const RESUME_UPLOAD_STEPS = ['Uploading…', 'Processing…', 'Finalizing…'] as const;

function DotsWave({ className = '' }: { className?: string }) {
  const dotClass = 'h-1.5 w-1.5 rounded-full bg-primary';
  return (
    <span className={`inline-flex items-center gap-1 ${className}`} aria-hidden>
      <span className={`${dotClass} animate-bounce`} style={{ animationDelay: '0ms' }} />
      <span className={`${dotClass} animate-bounce`} style={{ animationDelay: '140ms' }} />
      <span className={`${dotClass} animate-bounce`} style={{ animationDelay: '280ms' }} />
    </span>
  );
}

interface ResumeHistoryItem {
  id: string;
  filename: string;
  rawText: string;
  uploadedAt: string;
}

function createResumeHistoryId(filename: string, uploadedAt: string): string {
  return `${uploadedAt}:${filename}`;
}

function normalizeResumeHistory(raw: unknown): ResumeHistoryItem[] {
  if (!Array.isArray(raw)) return [];
  return raw
    .map((item) => {
      if (!item || typeof item !== 'object') return null;
      const record = item as Record<string, unknown>;
      const filename = typeof record.filename === 'string' ? record.filename.trim() : '';
      if (!filename) return null;
      const uploadedAt =
        typeof record.uploadedAt === 'string' && record.uploadedAt.trim()
          ? record.uploadedAt
          : new Date(0).toISOString();
      return {
        id:
          typeof record.id === 'string' && record.id.trim()
            ? record.id
            : createResumeHistoryId(filename, uploadedAt),
        filename,
        rawText: typeof record.rawText === 'string' ? record.rawText : '',
        uploadedAt,
      };
    })
    .filter((item): item is ResumeHistoryItem => item !== null);
}

function mergeResumeHistory(items: ResumeHistoryItem[]): ResumeHistoryItem[] {
  const deduped = new Map<string, ResumeHistoryItem>();
  items.forEach((item) => {
    const key = `${item.filename}::${item.rawText}`;
    const existing = deduped.get(key);
    if (!existing || new Date(item.uploadedAt).getTime() >= new Date(existing.uploadedAt).getTime()) {
      deduped.set(key, item);
    }
  });

  return Array.from(deduped.values())
    .sort((a, b) => new Date(b.uploadedAt).getTime() - new Date(a.uploadedAt).getTime())
    .slice(0, MAX_RESUME_HISTORY);
}

function sameResumeHistory(a: ResumeHistoryItem[], b: ResumeHistoryItem[]): boolean {
  if (a.length !== b.length) return false;
  return a.every((item, index) => {
    const other = b[index];
    return (
      item.id === other.id &&
      item.filename === other.filename &&
      item.rawText === other.rawText &&
      item.uploadedAt === other.uploadedAt
    );
  });
}

function getResumeTextDownloadName(filename: string): string {
  const base = filename.replace(/\.[^.]+$/, '').trim() || 'resume';
  return `${base}-raw.txt`;
}

function formatResumeTimestamp(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return 'Recently uploaded';
  return date.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
}

const ResumeTab: React.FC<ResumeTabProps> = ({
  profileData,
  onFieldChange,
  userToken,
  authToken,
  highlightSkillsRequired = false,
}) => {
  const toast = useToast();
  const { user } = useAuth();
  const bearerToken = (userToken ?? authToken)?.trim() ?? '';
  // Scope localStorage to the authenticated user so different accounts on the
  // same browser never share resume history. Use null when user is not yet
  // loaded — never fall back to the old global key (which may contain another
  // user's data from before this scoping was added).
  const RESUME_HISTORY_STORAGE_KEY: string | null = user?.id
    ? `${RESUME_HISTORY_STORAGE_KEY_PREFIX}_${user.id}`
    : null;

  const [parsedFieldCount, setParsedFieldCount] = React.useState(0);
  const [recentUploadName, setRecentUploadName] = React.useState('');
  const [isDownloadingRawCv, setIsDownloadingRawCv] = React.useState(false);
  const [resumeHistory, setResumeHistory] = React.useState<ResumeHistoryItem[]>([]);
  const [activeResumeId, setActiveResumeId] = React.useState<string | null>(null);
  const [resumeDeleteTarget, setResumeDeleteTarget] = React.useState<ResumeHistoryItem | null>(null);
  const [uploadStep, setUploadStep] = React.useState<(typeof RESUME_UPLOAD_STEPS)[number]>(RESUME_UPLOAD_STEPS[0]);
  const savedResumeFilename = String(
    profileData.raw_cv_filename || profileData.resume_file_name || ''
  ).trim();
  const savedRawCvText = typeof profileData.raw_cv_text === 'string' ? profileData.raw_cv_text : '';
  const savedRawCvLength =
    savedRawCvText.trim().length;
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

  React.useEffect(() => {
    if (!RESUME_HISTORY_STORAGE_KEY || typeof window === 'undefined') return;
    try {
      const stored = window.localStorage.getItem(RESUME_HISTORY_STORAGE_KEY);
      if (!stored) return;
      const parsed = JSON.parse(stored) as unknown;
      setResumeHistory(mergeResumeHistory(normalizeResumeHistory(parsed)));
    } catch {
      // Ignore malformed local history and continue with canonical saved resume only.
    }
  }, [RESUME_HISTORY_STORAGE_KEY]);

  // Clean up the old un-scoped key once user identity is known.
  // The old key may contain another user's resume history stored before
  // user-scoped keys were introduced — delete it to prevent cross-user leakage.
  React.useEffect(() => {
    if (!user?.id || typeof window === 'undefined') return;
    window.localStorage.removeItem(RESUME_HISTORY_STORAGE_KEY_PREFIX);
  }, [user?.id]);

  React.useEffect(() => {
    if (!savedResumeFilename) return;
    const uploadedAt = new Date().toISOString();
    const canonicalResume: ResumeHistoryItem = {
      id: createResumeHistoryId(savedResumeFilename, uploadedAt),
      filename: savedResumeFilename,
      rawText: savedRawCvText,
      uploadedAt,
    };

    setResumeHistory((current) => {
      const existing = current.find(
        (item) => item.filename === savedResumeFilename && item.rawText === savedRawCvText
      );
      const next = mergeResumeHistory([
        existing
          ? { ...existing, filename: savedResumeFilename, rawText: savedRawCvText }
          : canonicalResume,
        ...current.filter((item) => !(item.filename === savedResumeFilename && item.rawText === savedRawCvText)),
      ]);
      return sameResumeHistory(current, next) ? current : next;
    });
  }, [savedResumeFilename, savedRawCvText]);

  React.useEffect(() => {
    if (!RESUME_HISTORY_STORAGE_KEY || typeof window === 'undefined') return;
    if (resumeHistory.length === 0) {
      window.localStorage.removeItem(RESUME_HISTORY_STORAGE_KEY);
      return;
    }
    window.localStorage.setItem(RESUME_HISTORY_STORAGE_KEY, JSON.stringify(resumeHistory));
  }, [resumeHistory, RESUME_HISTORY_STORAGE_KEY]);

  React.useEffect(() => {
    if (resumeHistory.length === 0) {
      if (activeResumeId !== null) setActiveResumeId(null);
      if (showRawCvPreview) setShowRawCvPreview(false);
      return;
    }
    if (!activeResumeId || !resumeHistory.some((item) => item.id === activeResumeId)) {
      setActiveResumeId(resumeHistory[0].id);
    }
  }, [activeResumeId, resumeHistory, showRawCvPreview]);

  const deleteResumeFromHistory = React.useCallback((resumeId: string) => {
    setResumeHistory((current) => {
      const next = current.filter((r) => r.id !== resumeId);
      return sameResumeHistory(current, next) ? current : next;
    });
    toast.success('Resume removed', 'Removed from your recent resumes.');
  }, [toast]);

  const asArray = (v: unknown): Record<string, unknown>[] => (Array.isArray(v) ? v : []);

  // Helper to safely coerce profile data to an array.
  // DB may store these fields as plain strings instead of object arrays.
  const safeArray = (val: unknown): Record<string, unknown>[] => {
    if (Array.isArray(val)) return val;
    return [];
  };

  // Helper to get array data with defaults - ensure IDs exist
  const getEducation = (): Education[] => {
    const education = asArray(profileData.resume_education);
    // Map entries and ensure IDs exist - don't filter here so new empty entries show
    return education.map((edu: Record<string, unknown>) => ({
      school: String(edu.school ?? ''),
      degree: String(edu.degree ?? ''),
      major: String(edu.major ?? ''),
      startYear: String(edu.startYear ?? ''),
      endYear: String(edu.endYear ?? ''),
      gpa: String(edu.gpa ?? ''),
      id: (edu.id as string) || generateId(),
    }));
  };
  const getWorkExperience = (): WorkExperience[] => {
    const work = asArray(profileData.resume_work_experience);
    return work.map((w: Record<string, unknown>) => ({
      company: String(w.company ?? ''),
      role: String(w.role ?? ''),
      startYear: String(w.startYear ?? ''),
      endYear: String(w.endYear ?? ''),
      city: String(w.city ?? ''),
      country: String(w.country ?? ''),
      description: String(w.description ?? ''),
      id: (w.id as string) || generateId(),
    }));
  };
  const getQuantifiedAchievements = (): string[] => {
    const qa = profileData.quantified_achievements;
    if (Array.isArray(qa)) return qa.map(item => String(item));
    return typeof qa === 'string' && qa ? [qa] : [];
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
  const activeResume = resumeHistory.find((item) => item.id === activeResumeId) ?? null;
  const selectedResumeText = activeResume?.rawText ?? savedRawCvText;
  const selectedResumeFilename = activeResume?.filename ?? savedResumeFilename;
  const selectedResumeUploadedAt = activeResume?.uploadedAt ?? '';
  const isCurrentResume = React.useCallback(
    (resume: ResumeHistoryItem) =>
      resume.filename === savedResumeFilename && resume.rawText === savedRawCvText,
    [savedResumeFilename, savedRawCvText]
  );
  const canPreviewResume = React.useCallback(
    (resume: ResumeHistoryItem) => {
      if (resume.rawText.trim().length > 0) return true;
      return isCurrentResume(resume) && savedRawCvLength > 0;
    },
    [isCurrentResume, savedRawCvLength]
  );
  const selectedResumePreviewAvailable = activeResume ? canPreviewResume(activeResume) : savedRawCvLength > 0;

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

      if (str(p.candidate_location)) {
        const currentLocation = str(profileData?.target_location ?? '');
        if (!currentLocation) {
          onFieldChange('target_location', str(p.candidate_location));
        }
      }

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
    [onFieldChange, profileData]
  );

  const { uploadStatus, uploadMessage, validateAndUpload, resetUpload } = useResumeUpload({
    onSuccess: (parsed, rawText, rawFilename, emailMismatch, resumeEmail) => {
      applyParsedCvToForm(parsed);
      if (rawText.trim()) onFieldChange('raw_cv_text', rawText);
      if (rawFilename.trim()) onFieldChange('raw_cv_filename', rawFilename);
      const uploadedAt = new Date().toISOString();
      const nextResume: ResumeHistoryItem = {
        id: createResumeHistoryId(rawFilename, uploadedAt),
        filename: rawFilename,
        rawText,
        uploadedAt,
      };
      setResumeHistory((current) => mergeResumeHistory([nextResume, ...current]));
      setActiveResumeId(nextResume.id);
      setShowRawCvPreview(true);
      const n = countParsedResumeFields(parsed);
      setParsedFieldCount(n);
      setRecentUploadName(rawFilename);
      if (emailMismatch) {
        toast.warning(
          'Resume email mismatch',
          `This CV contains ${resumeEmail}, which differs from your account email. Please verify this is your resume before saving.`,
        );
      } else {
        toast.success('CV parsed', 'Fields below were filled from your file. Save when ready.');
      }
    },
  });

  const resetCvUploadUi = () => {
    resetUpload();
    setParsedFieldCount(0);
  };

  React.useEffect(() => {
    if (uploadStatus !== 'uploading') {
      setUploadStep(RESUME_UPLOAD_STEPS[0]);
      return;
    }

    setUploadStep(RESUME_UPLOAD_STEPS[0]);
    let idx = 0;
    const interval = window.setInterval(() => {
      idx = Math.min(idx + 1, RESUME_UPLOAD_STEPS.length - 1);
      setUploadStep(RESUME_UPLOAD_STEPS[idx]);
    }, 1400);

    return () => window.clearInterval(interval);
  }, [uploadStatus]);

  const downloadRawCv = async (resume?: ResumeHistoryItem) => {
    const targetFilename = resume?.filename || selectedResumeFilename || savedResumeFilename;
    const targetRawText = resume?.rawText ?? selectedResumeText;

    if (targetRawText.trim()) {
      const blob = new Blob([targetRawText], { type: 'text/plain;charset=utf-8' });
      const url = window.URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = getResumeTextDownloadName(targetFilename || 'resume');
      anchor.click();
      window.URL.revokeObjectURL(url);
      return;
    }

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
      const fallback = getResumeTextDownloadName(targetFilename || savedResumeFilename || 'resume');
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
  const inputClass = "w-full px-3 py-2 rounded-sm text-sm transition-colors duration-200 border border-border focus:border-primary focus:outline-none focus:ring-2 focus:ring-ring";
  const labelClass = "block text-sm font-medium text-secondary-foreground mb-1";
  const sectionClass = "mb-8";
  const sectionTitleClass = "section-header-title mb-4";

  return (
    <div className="max-w-3xl space-y-8">
      {/* Contact Information */}
      <div className={sectionClass}>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div>
            <Label className={labelClass}>Full Name *</Label>
            <Input
              type="text"
              className={inputClass}
              value={String(profileData.resume_full_name || '')}
              onChange={(e) => onFieldChange('resume_full_name', e.target.value)}
              placeholder="Your full name"
            />
          </div>
          <div>
            <Label className={labelClass}>Email</Label>
            <Input
              type="email"
              className={inputClass}
              value={String(profileData.resume_email || '')}
              onChange={(e) => onFieldChange('resume_email', e.target.value)}
              placeholder="your@email.com"
            />
          </div>
        </div>
      </div>

        {/* Sprint 3c Story 1 + Story 15 backend: CV upload → form populate → user Save (PUT) */}
        <div className={sectionClass}>
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-bold text-foreground text-[length:var(--font-size-xl)]">Resume file</h3>
          </div>
          
          <p className="text-sm text-secondary-foreground mb-6">
            Upload your latest resume (PDF or DOCX, max 5 MB). This helps Trajectry understand your background more accurately.
          </p>

          {resumeHistory.length > 0 ? (
            <div className="mb-8 space-y-4">
              <div className="flex flex-col gap-3 rounded-sm bg-card py-4 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <p className="section-header-title">
                    Recent resumes
                  </p>
                </div>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={uploadStatus === 'uploading'}
                  className="inline-flex h-auto items-center gap-2 rounded-xl bg-card px-4 py-2 text-[13px] font-bold text-secondary-foreground shadow-sm hover:bg-background [&_svg]:size-auto"
                >
                  {uploadStatus === 'uploading' ? (
                    <DotsWave />
                  ) : (
                    <FileUp className="h-4 w-4 text-primary" />
                  )}
                  {uploadStatus === 'uploading' ? uploadStep : 'Upload Resume'}
                </Button>
              </div>

              <div className="space-y-3">
                {resumeHistory.map((resume) => {
                  const isCurrent = isCurrentResume(resume);
                  const isSelected = activeResumeId === resume.id;
                  const previewAvailable = canPreviewResume(resume);
                  return (
                    <div
                      key={resume.id}
                      className={`overflow-hidden rounded-sm border bg-card transition-all ${
                        isSelected
                          ? 'border-primary/40 shadow-md'
                          : 'border-border-light shadow-sm'
                      }`}
                    >
                      <div className="flex items-start gap-4 p-5 md:p-6">
                        <button
                          type="button"
                          onClick={() => setActiveResumeId(resume.id)}
                          className="flex min-w-0 flex-1 items-start gap-4 text-left"
                        >
                          <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-emerald-50/30 text-emerald-600">
                            <FileText className="h-6 w-6" />
                          </div>
                          <div className="min-w-0 flex-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <p className="truncate text-[15px] font-bold text-foreground">
                                {resume.filename}
                              </p>
                              {isCurrent && (
                                <span className="shrink-0 rounded-full bg-emerald-100/50 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-emerald-700">
                                  Current
                                </span>
                              )}
                              {!isCurrent && (
                                <span className="shrink-0 rounded-full bg-muted px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-muted-foreground">
                                  Stored
                                </span>
                              )}
                            </div>
                            <p className="mt-0.5 text-[13px] text-muted-foreground">
                              {previewAvailable
                                ? isCurrent
                                  ? 'Full document stored and parsed for matching.'
                                  : 'Saved locally for quick preview and download.'
                                : 'Resume details available after the latest save.'}
                            </p>
                          </div>
                        </button>

                        <div className="flex shrink-0 items-center gap-3">
                          <Button
                            type="button"
                            variant="ghost"
                            size="icon"
                            onClick={() => {
                              setActiveResumeId(resume.id);
                              setShowRawCvPreview((current) => (isSelected ? !current : true));
                            }}
                            disabled={!previewAvailable}
                            className="h-6 w-6 rounded-xl text-secondary-foreground hover:bg-muted/70 hover:text-primary [&_svg]:size-auto"
                            aria-label={isSelected && showRawCvPreview ? 'Hide resume preview' : 'View resume preview'}
                            title={isSelected && showRawCvPreview ? 'Hide preview' : 'View preview'}
                          >
                            {isSelected && showRawCvPreview ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                          </Button>
                          <Button
                            type="button"
                            variant="ghost"
                            size="icon"
                            onClick={() => void downloadRawCv(resume)}
                            disabled={!previewAvailable || isDownloadingRawCv}
                            className="h-6 w-6 rounded-xl text-secondary-foreground hover:bg-muted/70 hover:text-primary [&_svg]:size-auto"
                            aria-label="Download resume text"
                            title="Download"
                          >
                            {isDownloadingRawCv && isSelected ? (
                              <RefreshCw className="h-4 w-4 animate-spin" />
                            ) : (
                              <Download className="h-4 w-4" />
                            )}
                          </Button>
                          <Button
                            type="button"
                            variant="ghost"
                            size="icon"
                            onClick={(e) => {
                              e.stopPropagation();
                              setResumeDeleteTarget(resume);
                            }}
                            disabled={isCurrent}
                            className="h-6 w-6 rounded-xl text-secondary-foreground hover:bg-destructive-light/60 hover:text-destructive disabled:opacity-40 [&_svg]:size-auto"
                            aria-label={isCurrent ? 'Cannot delete current resume' : 'Delete resume'}
                            title={isCurrent ? 'Current resume is tied to your profile. Upload a new resume to replace it.' : 'Delete'}
                          >
                            <Trash2 className="h-4 w-4" />
                          </Button>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>

              {activeResume && (
                <div className="rounded-sm border border-border-light bg-card p-4">
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                    <div className="min-w-0">
                      <p className="text-[11px] font-bold uppercase tracking-wider text-muted-foreground">
                        Selected resume
                      </p>
                      <p className="mt-1 truncate text-[15px] font-bold text-foreground">
                        {selectedResumeFilename}
                      </p>
                      <p className="mt-1 text-[13px] text-muted-foreground">
                        {selectedResumeUploadedAt
                          ? `Uploaded ${formatResumeTimestamp(selectedResumeUploadedAt)}`
                          : 'Latest selected resume'}
                      </p>
                      
                    </div>
                    <div className="flex items-center gap-2">
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        onClick={() => setShowRawCvPreview(true)}
                        disabled={!selectedResumePreviewAvailable}
                        className="h-6 w-6 rounded-xl text-secondary-foreground hover:bg-muted/70 hover:text-primary [&_svg]:size-auto"
                        aria-label="Open selected resume preview"
                        title="Open preview"
                      >
                        <Eye className="h-4 w-4" />
                      </Button>
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        onClick={() => void downloadRawCv(activeResume)}
                        disabled={!selectedResumePreviewAvailable || isDownloadingRawCv}
                        className="h-6 w-6 rounded-xl text-secondary-foreground hover:bg-muted/70 hover:text-primary [&_svg]:size-auto"
                        aria-label="Download selected resume"
                        title="Download selected resume"
                      >
                        {isDownloadingRawCv ? (
                          <RefreshCw className="h-4 w-4 animate-spin" />
                        ) : (
                          <Download className="h-4 w-4" />
                        )}
                      </Button>
                    </div>
                  </div>
                </div>
              )}

              <ConfirmModal
                isOpen={resumeDeleteTarget != null}
                onClose={() => setResumeDeleteTarget(null)}
                title="Remove resume?"
                message={
                  <div className="space-y-2">
                    <p>This will remove the resume from your recent list on this device.</p>
                    {resumeDeleteTarget?.filename ? (
                      <p className="text-sm text-muted-foreground">
                        <span className="font-semibold text-foreground">File:</span> {resumeDeleteTarget.filename}
                      </p>
                    ) : null}
                  </div>
                }
                confirmLabel="Remove"
                cancelLabel="Cancel"
                variant="danger"
                onConfirm={() => {
                  if (!resumeDeleteTarget) return;
                  deleteResumeFromHistory(resumeDeleteTarget.id);
                  // Keep active resume valid if it was deleted (effect will also correct this)
                  if (activeResumeId === resumeDeleteTarget.id) {
                    setActiveResumeId((prev) => (prev === resumeDeleteTarget.id ? null : prev));
                  }
                  setResumeDeleteTarget(null);
                }}
              />
            </div>
          ) : (
            /* Drop zone only shows if no resume is saved */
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
              className={`border-2 border-dashed rounded-2xl p-10 text-center transition-all duration-300 ${
                uploadStatus === 'error'
                  ? 'border-destructive-light bg-red-50/30'
                  : 'border-border hover:border-primary hover:bg-accent'
              } group`}
            >
              <div className="mb-4 flex justify-center">
                <div className="rounded-2xl p-4 transition-colors group-hover:bg-card group-hover:shadow-sm bg-background">
                  {uploadStatus === 'uploading' ? (
                    <RefreshCw className="h-8 w-8 animate-spin text-primary" />
                  ) : (
                    <FileUp className="h-8 w-8 transition-colors group-hover:text-primary text-muted-foreground" />
                  )}
                </div>
              </div>
              
              {uploadStatus === 'uploading' ? (
                <div>
                  <p className="text-[15px] font-bold text-foreground">Parsing your CV…</p>
                  <p className="text-[13px] text-muted-foreground mt-1">This usually takes a few seconds</p>
                </div>
              ) : uploadStatus === 'error' ? (
                <div>
                  <p className="text-[15px] font-bold text-red-600">Could not parse this file</p>
                  <p className="text-[13px] text-muted-foreground mt-1 mb-4">{uploadMessage}</p>
                  <Button
                    type="button"
                    variant="link"
                    onClick={() => resetCvUploadUi()}
                    className="text-sm font-bold text-primary hover:underline h-auto p-0"
                  >
                    Try again
                  </Button>
                </div>
              ) : (
                <div>
                  <p className="text-[15px] font-bold text-foreground">
                    Drag and drop your resume here, or choose a file
                  </p>
                  <p className="text-[13px] text-muted-foreground mt-1 mb-6">
                    Support for PDF and DOCX files up to 5MB
                  </p>
                  <Button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    className="inline-flex items-center justify-center px-6 py-2.5 rounded-xl bg-primary text-white text-sm font-bold shadow-md hover:bg-primary-hover h-auto"
                  >
                    Choose file
                  </Button>
                </div>
              )}
            </div>
          )}

          {/* Hidden File Input */}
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

          {/* Document Preview (only shown if toggled) */}
          {showRawCvPreview && selectedResumeText && (
            <div className="fixed inset-0 z-[170] flex items-center justify-center bg-black/45 p-4">
              <div className="flex h-[85vh] w-full max-w-4xl flex-col overflow-hidden rounded-sm border border-border bg-card shadow-2xl">
                <div className="flex items-center justify-between border-b border-border-light bg-background/70 px-5 py-4">
                  <div className="min-w-0">
                    <p className="mt-1 truncate text-[15px] font-bold text-foreground">
                      {selectedResumeFilename || 'Selected resume'}
                    </p>
                    <div className="mt-1 flex items-center gap-2 text-[12px] text-muted-foreground">
                      <FileText className="h-4 w-4 shrink-0" />
                      {selectedResumeUploadedAt && (
                        <p>Uploaded {formatResumeTimestamp(selectedResumeUploadedAt)}</p>
                      )}
                    </div>
                  </div>
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() => setShowRawCvPreview(false)}
                    className="h-10 w-10 rounded-sm text-muted-foreground hover:bg-muted hover:text-foreground [&_svg]:size-auto"
                    aria-label="Close resume preview"
                  >
                    <X className="h-4 w-4" />
                  </Button>
                </div>
                
                <div className="relative flex-1 overflow-y-auto p-6">
                  <div className="mx-auto max-w-full whitespace-pre-wrap rounded-sm border border-border-light bg-background px-6 py-6 font-serif text-[15px] leading-relaxed text-foreground">
                    {selectedResumeText}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>

      {/* Current Role */}
      <div className={sectionClass}>
        <h3 className={sectionTitleClass}>Current Role</h3>
        <div>
          <Label className={labelClass}>
            Current Job Title
            <span className="text-muted-foreground text-xs ml-2">(Your current or most recent position)</span>
          </Label>
          <Input
            type="text"
            className={inputClass}
            value={String(profileData.current_role || '')}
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
            <div key={edu.id} className="bg-background rounded-lg p-4 border border-border mt-1">
              <div className="flex justify-between items-start mb-4">
                <div className="text-sm font-medium text-secondary-foreground">
                  {edu.degree && edu.school ? `${edu.degree} from ${edu.school}` : 'New Education'}
                </div>
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={() => removeEducation(edu.id)}
                  className="text-destructive hover:text-destructive p-1 h-auto w-auto [&_svg]:size-auto"
                  title="Remove"
                >
                  <Trash2 className="w-4 h-4" />
                </Button>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div>
                  <Label className={labelClass}>School</Label>
                  <Input
                    type="text"
                    className={inputClass}
                    value={edu.school}
                    onChange={(e) => updateEducation(edu.id, 'school', e.target.value)}
                    placeholder="University name"
                  />
                </div>
                <div>
                  <Label className={labelClass}>Degree</Label>
                  <Select value={edu.degree || undefined} onValueChange={(val) => updateEducation(edu.id, 'degree', val)}>
                    <SelectTrigger className={inputClass}>
                      <SelectValue placeholder="Select degree" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="High School">High School</SelectItem>
                      <SelectItem value="Associate">Associate</SelectItem>
                      <SelectItem value="Bachelor of Arts">Bachelor of Arts</SelectItem>
                      <SelectItem value="Bachelor of Science">Bachelor of Science</SelectItem>
                      <SelectItem value="Bachelor of Engineering">Bachelor of Engineering</SelectItem>
                      <SelectItem value="Master of Arts">Master of Arts</SelectItem>
                      <SelectItem value="Master of Science">Master of Science</SelectItem>
                      <SelectItem value="Master of Business Administration">Master of Business Administration</SelectItem>
                      <SelectItem value="Doctor of Philosophy">Doctor of Philosophy</SelectItem>
                      <SelectItem value="Other">Other</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div>
                  <Label className={labelClass}>Start Year</Label>
                  <Select value={edu.startYear || undefined} onValueChange={(val) => updateEducation(edu.id, 'startYear', val)}>
                    <SelectTrigger className={inputClass}>
                      <SelectValue placeholder="Select year" />
                    </SelectTrigger>
                    <SelectContent>
                      {yearOptions.filter(y => y !== 'Present' && y !== 'Select year').map(year => (
                        <SelectItem key={year} value={year}>{year}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div>
                  <Label className={labelClass}>End Year</Label>
                  <Select value={edu.endYear || undefined} onValueChange={(val) => updateEducation(edu.id, 'endYear', val)}>
                    <SelectTrigger className={inputClass}>
                      <SelectValue placeholder="Select year" />
                    </SelectTrigger>
                    <SelectContent>
                      {yearOptions.filter(y => y !== 'Select year').map(year => (
                        <SelectItem key={year} value={year}>{year}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div>
                  <Label className={labelClass}>Major</Label>
                  <Input
                    type="text"
                    className={inputClass}
                    value={edu.major}
                    onChange={(e) => updateEducation(edu.id, 'major', e.target.value)}
                    placeholder="Field of study"
                  />
                </div>
                <div>
                  <Label className={labelClass}>GPA</Label>
                  <Input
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
          <Button
            variant="ghost"
            onClick={addEducation}
            className="flex items-center gap-2 text-primary hover:text-primary-hover hover:bg-transparent font-medium text-sm h-auto p-0 [&_svg]:size-auto"
          >
            <Plus className="w-4 h-4" />
            Add Education
          </Button>
        </div>
      </div>

      {/* Work Experience */}
      <div className={sectionClass}>
        <h3 className={sectionTitleClass}>Work Experience</h3>
        <div className="space-y-4">
          {getWorkExperience().map((work) => (
            <div key={work.id} className="bg-background rounded-lg p-4 border border-border mt-1">
              <div className="flex justify-between items-start mb-4">
                <div className="text-sm font-medium text-secondary-foreground">
                  {work.role && work.company ? `${work.role} at ${work.company}` : 'New Experience'}
                </div>
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={() => removeWorkExperience(work.id)}
                  className="text-destructive hover:text-destructive p-1 h-auto w-auto [&_svg]:size-auto"
                  title="Remove"
                >
                  <Trash2 className="w-4 h-4" />
                </Button>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div>
                  <Label className={labelClass}>Company</Label>
                  <Input
                    type="text"
                    className={inputClass}
                    value={work.company}
                    onChange={(e) => updateWorkExperience(work.id, 'company', e.target.value)}
                    placeholder="Company name"
                  />
                </div>
                <div>
                  <Label className={labelClass}>Role</Label>
                  <Input
                    type="text"
                    className={inputClass}
                    value={work.role}
                    onChange={(e) => updateWorkExperience(work.id, 'role', e.target.value)}
                    placeholder="Job title"
                  />
                </div>
                <div>
                  <Label className={labelClass}>Start Year</Label>
                  <Select value={work.startYear || undefined} onValueChange={(val) => updateWorkExperience(work.id, 'startYear', val)}>
                    <SelectTrigger className={inputClass}>
                      <SelectValue placeholder="Select year" />
                    </SelectTrigger>
                    <SelectContent>
                      {yearOptions.filter(y => y !== 'Present' && y !== 'Select year').map(year => (
                        <SelectItem key={year} value={year}>{year}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div>
                  <Label className={labelClass}>End Year</Label>
                  <Select value={work.endYear || undefined} onValueChange={(val) => updateWorkExperience(work.id, 'endYear', val)}>
                    <SelectTrigger className={inputClass}>
                      <SelectValue placeholder="Select year" />
                    </SelectTrigger>
                    <SelectContent>
                      {yearOptions.filter(y => y !== 'Select year').map(year => (
                        <SelectItem key={year} value={year}>{year}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div>
                  <Label className={labelClass}>City</Label>
                  <Input
                    type="text"
                    className={inputClass}
                    value={work.city}
                    onChange={(e) => updateWorkExperience(work.id, 'city', e.target.value)}
                    placeholder="City"
                  />
                </div>
                <div>
                  <Label className={labelClass}>Country</Label>
                  <Input
                    type="text"
                    className={inputClass}
                    value={work.country}
                    onChange={(e) => updateWorkExperience(work.id, 'country', e.target.value)}
                    placeholder="Country"
                  />
                </div>
                <div className="md:col-span-2">
                  <Label className={labelClass}>Description</Label>
                  <Textarea
                    className={`${inputClass} min-h-[100px] resize-y`}
                    value={work.description}
                    onChange={(e) => updateWorkExperience(work.id, 'description', e.target.value)}
                    placeholder="Describe your responsibilities and achievements..."
                  />
                </div>
              </div>
            </div>
          ))}
          <Button
            variant="ghost"
            onClick={addWorkExperience}
            className="flex items-center gap-2 text-primary hover:text-primary-hover hover:bg-transparent font-medium text-sm h-auto p-0 [&_svg]:size-auto"
          >
            <Plus className="w-4 h-4" />
            Add Work Experience
          </Button>
        </div>
      </div>

      {/* Quantified achievements */}
      <div className={sectionClass}>
        <h3 className={sectionTitleClass}>Quantified achievements</h3>
        <p className="text-sm text-secondary-foreground mb-3">e.g. &quot;17% YoY revenue increase&quot;, &quot;scaled to 2M users&quot;</p>
        <div className="space-y-3">
          {getQuantifiedAchievements().map((item, index) => (
            <div key={index} className="flex items-center gap-2">
              <Input
                type="text"
                className={`${inputClass} flex-1`}
                value={item}
                onChange={(e) => updateQuantifiedAchievement(index, e.target.value)}
                placeholder="Achievement with numbers or impact"
              />
              <Button
                variant="ghost"
                size="icon"
                onClick={() => removeQuantifiedAchievement(index)}
                className="text-destructive hover:text-destructive p-2 h-auto w-auto [&_svg]:size-auto"
                title="Remove"
              >
                <Trash2 className="w-4 h-4" />
              </Button>
            </div>
          ))}
          <Button
            variant="ghost"
            onClick={addQuantifiedAchievement}
            className="flex items-center gap-2 text-primary hover:text-primary-hover hover:bg-transparent font-medium text-sm h-auto p-0 [&_svg]:size-auto"
          >
            <Plus className="w-4 h-4" />
            Add achievement
          </Button>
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
          <Label className={labelClass}>Enter skills separated by commas</Label>
          <Input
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
                  className="px-3 py-1 bg-primary-light text-primary rounded-full text-sm font-medium"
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
