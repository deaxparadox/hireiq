// frontend/components/profile/ResumeTab.tsx
// Mercor-inspired resume tab with structured sections for companies to find candidates

import React from 'react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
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
import { useResumeUpload } from '@/hooks/useResumeUpload';
import { getAuthHeaders } from '@/lib/authHeaders';
import { API_URL } from '@/lib/config';
import type { ProfileFieldValue } from '@/types';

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

// Generate unique IDs
const generateId = () => Math.random().toString(36).substr(2, 9);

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

const ResumeTab: React.FC<ResumeTabProps> = ({
  profileData,
  onFieldChange,
  userToken,
  authToken,
  highlightSkillsRequired = false,
}) => {
  const toast = useToast();
  const bearerToken = (userToken ?? authToken)?.trim() ?? '';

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

  const { uploadStatus, uploadMessage, validateAndUpload, resetUpload } = useResumeUpload({
    onSuccess: (parsed, rawText, rawFilename) => {
      applyParsedCvToForm(parsed);
      if (rawText.trim()) onFieldChange('raw_cv_text', rawText);
      if (rawFilename.trim()) onFieldChange('raw_cv_filename', rawFilename);
      const n = countParsedResumeFields(parsed);
      setParsedFieldCount(n);
      setRecentUploadName(rawFilename);
      toast.success('CV parsed', 'Fields below were filled from your file. Save when ready.');
    },
  });

  const resetCvUploadUi = () => {
    resetUpload();
    setParsedFieldCount(0);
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
  const inputClass = "w-full px-3 py-2 rounded-lg text-sm transition-colors duration-200 border-2 border-border focus:border-primary focus:outline-none";
  const labelClass = "block text-sm font-medium text-secondary-foreground mb-1";
  const sectionClass = "mb-8";
  const sectionTitleClass = "section-header-title mb-4";

  return (
    <div className="max-w-3xl space-y-8">
      {/* Header */}
      <div className="">
        <h3 className="section-header-title mb-1">Resume</h3>
        <p className="text-sm text-secondary-foreground">This will be shown to companies to find you opportunities</p>
      </div>

      {/* Contact Information */}
      <div className={sectionClass}>
        <h3 className="section-header-title mb-1">Contact Information</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className={labelClass}>Full Name *</label>
            <Input
              type="text"
              className={inputClass}
              value={String(profileData.resume_full_name || '')}
              onChange={(e) => onFieldChange('resume_full_name', e.target.value)}
              placeholder="Your full name"
            />
          </div>
          <div>
            <label className={labelClass}>Email</label>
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

          {savedResumeFilename ? (
            <div className="mb-8 overflow-hidden rounded-2xl bg-card shadow-[0_2px_12px_rgba(0,0,0,0.04)] transition-all hover:shadow-[0_4px_20px_rgba(0,0,0,0.06)] border border-border-light">
              <div className="flex items-center gap-4 p-5 md:p-6">
                <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-emerald-50/30 text-emerald-600">
                  <FileText className="h-6 w-6" />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <p className="text-[15px] font-bold text-foreground truncate">
                      {savedResumeFilename}
                    </p>
                    <span className="shrink-0 rounded-full bg-emerald-100/50 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-emerald-700">
                      Current
                    </span>
                  </div>
                  <p className="text-[13px] text-muted-foreground mt-0.5">
                    {savedRawCvLength > 0 ? 'Full document stored and parsed for matching.' : 'Document uploaded and ready.'}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => void downloadRawCv()}
                    disabled={isDownloadingRawCv}
                    className="hidden sm:flex h-9 items-center gap-2 rounded-xl bg-card px-3.5 text-[13px] font-bold text-secondary-foreground hover:bg-background active:scale-95 shadow-sm [&_svg]:size-auto"
                  >
                    {isDownloadingRawCv ? (
                      <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Download className="h-3.5 w-3.5" />
                    )}
                    Download PDF
                  </Button>
                </div>
              </div>
              
              <div className="flex items-center justify-between border-t bg-background/50 px-5 py-3 md:px-6 border-border-light">
                <div className="flex gap-3">
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => setShowRawCvPreview(!showRawCvPreview)}
                    className="inline-flex items-center gap-2 rounded-xl bg-card px-4 py-2 text-[13px] font-bold text-secondary-foreground hover:bg-background active:scale-95 shadow-sm h-auto [&_svg]:size-auto"
                  >
                    {showRawCvPreview ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    {showRawCvPreview ? 'Hide Preview' : 'View Document'}
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => fileInputRef.current?.click()}
                    className="inline-flex items-center gap-2 rounded-xl bg-card px-4 py-2 text-[13px] font-bold text-secondary-foreground hover:bg-background active:scale-95 shadow-sm h-auto [&_svg]:size-auto"
                  >
                    <FileUp className="h-4 w-4 text-primary" />
                    Upload New
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => void downloadRawCv()}
                    className="sm:hidden inline-flex items-center gap-2 rounded-xl bg-card px-4 py-2 text-[13px] font-bold text-secondary-foreground hover:bg-background active:scale-95 shadow-sm h-auto [&_svg]:size-auto"
                  >
                    <Download className="h-4 w-4" />
                    Download
                  </Button>
                </div>
                
                {uploadStatus === 'uploading' && (
                  <div className="flex items-center gap-2 text-[12px] font-medium text-primary">
                    <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                    Processing new file...
                  </div>
                )}
              </div>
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
          {showRawCvPreview && profileData.raw_cv_text && (
            <div className="mt-6 overflow-hidden rounded-2xl bg-card shadow-[0_4px_24px_rgba(0,0,0,0.06)] animate-in fade-in slide-in-from-top-2 duration-300 border border-border-light">
              <div className="flex items-center justify-between border-b bg-background/50 px-5 py-3 border-border-light">
                <div className="flex items-center gap-2 text-muted-foreground">
                  <FileText className="h-4 w-4" />
                  <span className="text-[11px] font-bold uppercase tracking-wider">Document Reader</span>
                </div>
                <Button variant="ghost" size="icon" onClick={() => setShowRawCvPreview(false)} className="hover:opacity-80 text-muted-foreground h-auto w-auto p-1 [&_svg]:size-auto">
                  <X className="h-4 w-4" />
                </Button>
              </div>
              <div className="relative max-h-[500px] overflow-y-auto p-8 md:p-10">
                <div className="mx-auto max-w-[800px] font-serif text-[15px] leading-relaxed text-foreground whitespace-pre-wrap">
                  {typeof profileData.raw_cv_text === 'string' ? profileData.raw_cv_text : ''}
                </div>
              </div>
            </div>
          )}
        </div>

      {/* Current Role */}
      <div className={sectionClass}>
        <h3 className={sectionTitleClass}>Current Role</h3>
        <div>
          <label className={labelClass}>
            Current Job Title
            <span className="text-muted-foreground text-xs ml-2">(Your current or most recent position)</span>
          </label>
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
            <div key={edu.id} className="bg-background rounded-lg p-4 border border-border">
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
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div>
                  <label className={labelClass}>School</label>
                  <Input
                    type="text"
                    className={inputClass}
                    value={edu.school}
                    onChange={(e) => updateEducation(edu.id, 'school', e.target.value)}
                    placeholder="University name"
                  />
                </div>
                <div>
                  <label className={labelClass}>Degree</label>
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
                  <label className={labelClass}>Start Year</label>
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
                  <label className={labelClass}>End Year</label>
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
                  <label className={labelClass}>Major</label>
                  <Input
                    type="text"
                    className={inputClass}
                    value={edu.major}
                    onChange={(e) => updateEducation(edu.id, 'major', e.target.value)}
                    placeholder="Field of study"
                  />
                </div>
                <div>
                  <label className={labelClass}>GPA</label>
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
            <div key={work.id} className="bg-background rounded-lg p-4 border border-border">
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
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div>
                  <label className={labelClass}>Company</label>
                  <Input
                    type="text"
                    className={inputClass}
                    value={work.company}
                    onChange={(e) => updateWorkExperience(work.id, 'company', e.target.value)}
                    placeholder="Company name"
                  />
                </div>
                <div>
                  <label className={labelClass}>Role</label>
                  <Input
                    type="text"
                    className={inputClass}
                    value={work.role}
                    onChange={(e) => updateWorkExperience(work.id, 'role', e.target.value)}
                    placeholder="Job title"
                  />
                </div>
                <div>
                  <label className={labelClass}>Start Year</label>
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
                  <label className={labelClass}>End Year</label>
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
                  <label className={labelClass}>City</label>
                  <Input
                    type="text"
                    className={inputClass}
                    value={work.city}
                    onChange={(e) => updateWorkExperience(work.id, 'city', e.target.value)}
                    placeholder="City"
                  />
                </div>
                <div>
                  <label className={labelClass}>Country</label>
                  <Input
                    type="text"
                    className={inputClass}
                    value={work.country}
                    onChange={(e) => updateWorkExperience(work.id, 'country', e.target.value)}
                    placeholder="Country"
                  />
                </div>
                <div className="md:col-span-2">
                  <label className={labelClass}>Description</label>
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
          <label className={labelClass}>Enter skills separated by commas</label>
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
