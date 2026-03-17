// frontend/components/profile/ResumeTab.tsx
// Mercor-inspired resume tab with structured sections for companies to find candidates

import React from 'react';
import {
  PlusIcon,
  TrashIcon,
  DocumentArrowUpIcon,
  LinkIcon,
} from '@heroicons/react/24/outline';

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

interface Project {
  id: string;
  name: string;
  description: string;
  technologies: string;
  url: string;
}

interface Achievement {
  id: string;
  title: string;
  description: string;
}

interface PublishedWork {
  id: string;
  title: string;
  url: string;
}

interface ResumeTabProps {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  profileData: Record<string, any>;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  onFieldChange: (key: string, value: any) => void;
}

// Generate unique IDs
const generateId = () => Math.random().toString(36).substr(2, 9);

// Year options for dropdowns
const currentYear = new Date().getFullYear();
const yearOptions = ['Select year', ...Array.from({ length: 50 }, (_, i) => (currentYear - i).toString()), 'Present'];

const ResumeTab: React.FC<ResumeTabProps> = ({ profileData, onFieldChange }) => {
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
  const getProjects = (): Project[] => {
    const projects = asArray(profileData.resume_projects);
    return projects.map((p: any) => ({ ...p, id: p.id || generateId() }));
  };
  const getLanguages = (): string[] => asArray(profileData.resume_languages) as string[];
  const getAchievements = (): Achievement[] => {
    const achievements = asArray(profileData.resume_achievements);
    return achievements.map((a: any) => ({ ...a, id: a.id || generateId() }));
  };
  const getPublishedWorks = (): PublishedWork[] => {
    const works = asArray(profileData.resume_published_works);
    return works.map((w: any) => ({ ...w, id: w.id || generateId() }));
  };
  const getInterests = (): string[] => safeArray(profileData.resume_interests);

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

  // Project handlers
  const addProject = () => {
    const newProject: Project = {
      id: generateId(),
      name: '',
      description: '',
      technologies: '',
      url: '',
    };
    onFieldChange('resume_projects', [...getProjects(), newProject]);
  };

  const updateProject = (id: string, field: keyof Project, value: string) => {
    const updated = getProjects().map(proj =>
      proj.id === id ? { ...proj, [field]: value } : proj
    );
    onFieldChange('resume_projects', updated);
  };

  const removeProject = (id: string) => {
    onFieldChange('resume_projects', getProjects().filter(proj => proj.id !== id));
  };

  // Languages handlers
  const handleLanguagesChange = (value: string) => {
    const languages = value.split(',').map(s => s.trim()).filter(s => s);
    onFieldChange('resume_languages', languages);
  };

  // Achievement handlers
  const addAchievement = () => {
    const newAchievement: Achievement = {
      id: generateId(),
      title: '',
      description: '',
    };
    onFieldChange('resume_achievements', [...getAchievements(), newAchievement]);
  };

  const updateAchievement = (id: string, field: keyof Achievement, value: string) => {
    const updated = getAchievements().map(ach =>
      ach.id === id ? { ...ach, [field]: value } : ach
    );
    onFieldChange('resume_achievements', updated);
  };

  const removeAchievement = (id: string) => {
    onFieldChange('resume_achievements', getAchievements().filter(ach => ach.id !== id));
  };

  // Published Works handlers
  const addPublishedWork = () => {
    const newWork: PublishedWork = {
      id: generateId(),
      title: '',
      url: '',
    };
    onFieldChange('resume_published_works', [...getPublishedWorks(), newWork]);
  };

  const updatePublishedWork = (id: string, field: keyof PublishedWork, value: string) => {
    const updated = getPublishedWorks().map(work =>
      work.id === id ? { ...work, [field]: value } : work
    );
    onFieldChange('resume_published_works', updated);
  };

  const removePublishedWork = (id: string) => {
    onFieldChange('resume_published_works', getPublishedWorks().filter(work => work.id !== id));
  };

  // Interests handlers
  const handleInterestsChange = (value: string) => {
    const interests = value.split(',').map(s => s.trim()).filter(s => s);
    onFieldChange('resume_interests', interests);
  };

  // Common input styles
  const inputClass = "w-full px-3 py-2 rounded-lg text-sm transition-colors duration-200 border-2 border-[var(--color-border)] focus:border-[var(--color-accent)] focus:outline-none";
  const labelClass = "block text-sm font-medium text-[var(--color-text-secondary)] mb-1";
  const sectionClass = "mb-8";
  const sectionTitleClass = "text-lg font-semibold text-[var(--color-text-primary)] mb-4";

  return (
    <div className="max-w-3xl space-y-8">
      {/* Header */}
      <div className="bg-gradient-to-r from-[var(--color-accent-subtle)] to-[var(--color-accent-subtle)] rounded-lg p-4 border border-[var(--color-accent-light)]">
        <h3 className="text-lg font-semibold text-[var(--color-text-primary)] mb-1">Resume</h3>
        <p className="text-sm text-[var(--color-text-secondary)]">This will be shown to companies to find you opportunities</p>
      </div>

      {/* Contact Information */}
      <div className={sectionClass}>
        <h4 className={sectionTitleClass}>Contact Information</h4>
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
          <div>
            <label className={labelClass}>Phone</label>
            <input
              type="tel"
              className={inputClass}
              value={profileData.resume_phone || ''}
              onChange={(e) => onFieldChange('resume_phone', e.target.value)}
              placeholder="+1 234 567 8900"
            />
          </div>
          <div>
            <label className={labelClass}>LinkedIn URL</label>
            <input
              type="url"
              className={inputClass}
              value={profileData.resume_linkedin || ''}
              onChange={(e) => onFieldChange('resume_linkedin', e.target.value)}
              placeholder="https://linkedin.com/in/yourprofile"
            />
          </div>
        </div>
      </div>

      {/* Resume Upload */}
      <div className={sectionClass}>
        <h4 className={sectionTitleClass}>Resume File</h4>
        <div className="border-2 border-dashed border-[var(--color-border)] rounded-lg p-6 text-center hover:border-[var(--color-accent-light)] transition-colors">
          <DocumentArrowUpIcon className="w-10 h-10 text-[var(--color-text-muted)] mx-auto mb-3" />
          <p className="text-sm text-[var(--color-text-secondary)] mb-2">
            {profileData.resume_file_name ? (
              <span className="text-[var(--color-accent)] font-medium">{profileData.resume_file_name}</span>
            ) : (
              'Upload your resume (PDF, DOC, DOCX)'
            )}
          </p>
          <input
            type="file"
            accept=".pdf,.doc,.docx"
            className="hidden"
            id="resume-upload"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) {
                onFieldChange('resume_file_name', file.name);
                // Note: Actual file upload would need backend integration
              }
            }}
          />
          <label
            htmlFor="resume-upload"
            className="inline-block px-4 py-2 bg-[var(--color-accent)] text-white rounded-lg cursor-pointer hover:bg-[var(--color-accent-hover)] transition-colors text-sm font-medium"
          >
            Choose File
          </label>
        </div>
      </div>

      {/* Current Role */}
      <div className={sectionClass}>
        <h4 className={sectionTitleClass}>Current Role</h4>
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
        <h4 className={sectionTitleClass}>Education</h4>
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
        <h4 className={sectionTitleClass}>Work Experience</h4>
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
        <h4 className={sectionTitleClass}>Quantified achievements</h4>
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
      <div className={sectionClass}>
        <h4 className={sectionTitleClass}>Skills</h4>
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
