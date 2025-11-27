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

interface Certification {
  id: string;
  name: string;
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
  profileData: Record<string, any>;
  onFieldChange: (key: string, value: any) => void;
}

// Generate unique IDs
const generateId = () => Math.random().toString(36).substr(2, 9);

// Year options for dropdowns
const currentYear = new Date().getFullYear();
const yearOptions = ['Select year', ...Array.from({ length: 50 }, (_, i) => (currentYear - i).toString()), 'Present'];

const ResumeTab: React.FC<ResumeTabProps> = ({ profileData, onFieldChange }) => {
  // Helper to get array data with defaults
  const getEducation = (): Education[] => profileData.resume_education || [];
  const getWorkExperience = (): WorkExperience[] => profileData.resume_work_experience || [];
  const getCertifications = (): Certification[] => profileData.resume_certifications || [];
  const getSkills = (): string[] => profileData.resume_skills || [];
  const getProjects = (): Project[] => profileData.resume_projects || [];
  const getLanguages = (): string[] => profileData.resume_languages || [];
  const getAchievements = (): Achievement[] => profileData.resume_achievements || [];
  const getPublishedWorks = (): PublishedWork[] => profileData.resume_published_works || [];
  const getInterests = (): string[] => profileData.resume_interests || [];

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

  // Certification handlers
  const addCertification = () => {
    const newCert: Certification = { id: generateId(), name: '' };
    onFieldChange('resume_certifications', [...getCertifications(), newCert]);
  };

  const updateCertification = (id: string, value: string) => {
    const updated = getCertifications().map(cert =>
      cert.id === id ? { ...cert, name: value } : cert
    );
    onFieldChange('resume_certifications', updated);
  };

  const removeCertification = (id: string) => {
    onFieldChange('resume_certifications', getCertifications().filter(cert => cert.id !== id));
  };

  // Skills handlers
  const handleSkillsChange = (value: string) => {
    const skills = value.split(',').map(s => s.trim()).filter(s => s);
    onFieldChange('resume_skills', skills);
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
  const inputClass = "w-full px-3 py-2 rounded-lg text-sm transition-colors duration-200 border-2 border-gray-300 focus:border-indigo-500 focus:outline-none";
  const labelClass = "block text-sm font-medium text-gray-700 mb-1";
  const sectionClass = "mb-8";
  const sectionTitleClass = "text-lg font-semibold text-gray-900 mb-4";

  return (
    <div className="max-w-3xl space-y-8">
      {/* Header */}
      <div className="bg-gradient-to-r from-indigo-50 to-violet-50 rounded-lg p-4 border border-indigo-100">
        <h3 className="text-lg font-semibold text-gray-900 mb-1">Resume</h3>
        <p className="text-sm text-gray-600">This will be shown to companies to find you opportunities</p>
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
            <label className={labelClass}>City *</label>
            <input
              type="text"
              className={inputClass}
              value={profileData.resume_city || ''}
              onChange={(e) => onFieldChange('resume_city', e.target.value)}
              placeholder="Your city"
            />
          </div>
          <div>
            <label className={labelClass}>Country *</label>
            <input
              type="text"
              className={inputClass}
              value={profileData.resume_country || ''}
              onChange={(e) => onFieldChange('resume_country', e.target.value)}
              placeholder="Your country"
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
        <div className="border-2 border-dashed border-gray-300 rounded-lg p-6 text-center hover:border-indigo-400 transition-colors">
          <DocumentArrowUpIcon className="w-10 h-10 text-gray-400 mx-auto mb-3" />
          <p className="text-sm text-gray-600 mb-2">
            {profileData.resume_file_name ? (
              <span className="text-indigo-600 font-medium">{profileData.resume_file_name}</span>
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
            className="inline-block px-4 py-2 bg-indigo-500 text-white rounded-lg cursor-pointer hover:bg-indigo-600 transition-colors text-sm font-medium"
          >
            Choose File
          </label>
        </div>
      </div>

      {/* Education */}
      <div className={sectionClass}>
        <h4 className={sectionTitleClass}>Education</h4>
        <div className="space-y-4">
          {getEducation().map((edu) => (
            <div key={edu.id} className="bg-gray-50 rounded-lg p-4 border border-gray-200">
              <div className="flex justify-between items-start mb-4">
                <div className="text-sm font-medium text-gray-700">
                  {edu.degree && edu.school ? `${edu.degree} from ${edu.school}` : 'New Education'}
                </div>
                <button
                  onClick={() => removeEducation(edu.id)}
                  className="text-red-500 hover:text-red-700 p-1"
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
            className="flex items-center gap-2 text-indigo-600 hover:text-indigo-700 font-medium text-sm"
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
            <div key={work.id} className="bg-gray-50 rounded-lg p-4 border border-gray-200">
              <div className="flex justify-between items-start mb-4">
                <div className="text-sm font-medium text-gray-700">
                  {work.role && work.company ? `${work.role} at ${work.company}` : 'New Experience'}
                </div>
                <button
                  onClick={() => removeWorkExperience(work.id)}
                  className="text-red-500 hover:text-red-700 p-1"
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
            className="flex items-center gap-2 text-indigo-600 hover:text-indigo-700 font-medium text-sm"
          >
            <PlusIcon className="w-4 h-4" />
            Add Work Experience
          </button>
        </div>
      </div>

      {/* Certifications */}
      <div className={sectionClass}>
        <h4 className={sectionTitleClass}>Certifications</h4>
        <div className="space-y-3">
          {getCertifications().map((cert) => (
            <div key={cert.id} className="flex items-center gap-2">
              <input
                type="text"
                className={`${inputClass} flex-1`}
                value={cert.name}
                onChange={(e) => updateCertification(cert.id, e.target.value)}
                placeholder="Certification name and issuing organization"
              />
              <button
                onClick={() => removeCertification(cert.id)}
                className="text-red-500 hover:text-red-700 p-2"
                title="Remove"
              >
                <TrashIcon className="w-4 h-4" />
              </button>
            </div>
          ))}
          <button
            onClick={addCertification}
            className="flex items-center gap-2 text-indigo-600 hover:text-indigo-700 font-medium text-sm"
          >
            <PlusIcon className="w-4 h-4" />
            Add Certification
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
            value={getSkills().join(', ')}
            onChange={(e) => handleSkillsChange(e.target.value)}
            placeholder="Project Management, Data Analysis, Leadership, Python..."
          />
          {getSkills().length > 0 && (
            <div className="flex flex-wrap gap-2 mt-3">
              {getSkills().map((skill, index) => (
                <span
                  key={index}
                  className="px-3 py-1 bg-indigo-100 text-indigo-700 rounded-full text-sm font-medium"
                >
                  {skill}
                </span>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Projects */}
      <div className={sectionClass}>
        <h4 className={sectionTitleClass}>Projects</h4>
        <div className="space-y-4">
          {getProjects().map((proj) => (
            <div key={proj.id} className="bg-gray-50 rounded-lg p-4 border border-gray-200">
              <div className="flex justify-between items-start mb-4">
                <div className="text-sm font-medium text-gray-700">
                  {proj.name || 'New Project'}
                </div>
                <button
                  onClick={() => removeProject(proj.id)}
                  className="text-red-500 hover:text-red-700 p-1"
                  title="Remove"
                >
                  <TrashIcon className="w-4 h-4" />
                </button>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div>
                  <label className={labelClass}>Project Name</label>
                  <input
                    type="text"
                    className={inputClass}
                    value={proj.name}
                    onChange={(e) => updateProject(proj.id, 'name', e.target.value)}
                    placeholder="Project name"
                  />
                </div>
                <div>
                  <label className={labelClass}>Technologies Used</label>
                  <input
                    type="text"
                    className={inputClass}
                    value={proj.technologies}
                    onChange={(e) => updateProject(proj.id, 'technologies', e.target.value)}
                    placeholder="React, Node.js, PostgreSQL..."
                  />
                </div>
                <div className="md:col-span-2">
                  <label className={labelClass}>Description</label>
                  <textarea
                    className={`${inputClass} min-h-[80px] resize-y`}
                    value={proj.description}
                    onChange={(e) => updateProject(proj.id, 'description', e.target.value)}
                    placeholder="Describe the project, your role, and key achievements..."
                  />
                </div>
                <div className="md:col-span-2">
                  <label className={labelClass}>Project URL</label>
                  <div className="relative">
                    <LinkIcon className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
                    <input
                      type="url"
                      className={`${inputClass} pl-10`}
                      value={proj.url}
                      onChange={(e) => updateProject(proj.id, 'url', e.target.value)}
                      placeholder="https://github.com/username/project"
                    />
                  </div>
                </div>
              </div>
            </div>
          ))}
          <button
            onClick={addProject}
            className="flex items-center gap-2 text-indigo-600 hover:text-indigo-700 font-medium text-sm"
          >
            <PlusIcon className="w-4 h-4" />
            Add Project
          </button>
        </div>
      </div>

      {/* Languages */}
      <div className={sectionClass}>
        <h4 className={sectionTitleClass}>Languages</h4>
        <div>
          <label className={labelClass}>Enter languages you speak, separated by commas</label>
          <input
            type="text"
            className={inputClass}
            value={getLanguages().join(', ')}
            onChange={(e) => handleLanguagesChange(e.target.value)}
            placeholder="English (Native), Spanish (Fluent), French (Intermediate)..."
          />
          {getLanguages().length > 0 && (
            <div className="flex flex-wrap gap-2 mt-3">
              {getLanguages().map((lang, index) => (
                <span
                  key={index}
                  className="px-3 py-1 bg-violet-100 text-violet-700 rounded-full text-sm font-medium"
                >
                  {lang}
                </span>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Achievements */}
      <div className={sectionClass}>
        <h4 className={sectionTitleClass}>Achievements</h4>
        <div className="space-y-4">
          {getAchievements().map((ach) => (
            <div key={ach.id} className="bg-gray-50 rounded-lg p-4 border border-gray-200">
              <div className="flex justify-between items-start mb-3">
                <div className="text-sm font-medium text-gray-700">
                  {ach.title || 'New Achievement'}
                </div>
                <button
                  onClick={() => removeAchievement(ach.id)}
                  className="text-red-500 hover:text-red-700 p-1"
                  title="Remove"
                >
                  <TrashIcon className="w-4 h-4" />
                </button>
              </div>
              <div className="space-y-3">
                <div>
                  <label className={labelClass}>Title</label>
                  <input
                    type="text"
                    className={inputClass}
                    value={ach.title}
                    onChange={(e) => updateAchievement(ach.id, 'title', e.target.value)}
                    placeholder="Award name or achievement title"
                  />
                </div>
                <div>
                  <label className={labelClass}>Description</label>
                  <textarea
                    className={`${inputClass} min-h-[60px] resize-y`}
                    value={ach.description}
                    onChange={(e) => updateAchievement(ach.id, 'description', e.target.value)}
                    placeholder="Brief description of the achievement..."
                  />
                </div>
              </div>
            </div>
          ))}
          <button
            onClick={addAchievement}
            className="flex items-center gap-2 text-indigo-600 hover:text-indigo-700 font-medium text-sm"
          >
            <PlusIcon className="w-4 h-4" />
            Add Achievement
          </button>
        </div>
      </div>

      {/* Published Works */}
      <div className={sectionClass}>
        <h4 className={sectionTitleClass}>Published Works</h4>
        <p className="text-sm text-gray-500 mb-4">Articles, papers, blog posts, or other publications</p>
        <div className="space-y-3">
          {getPublishedWorks().map((work) => (
            <div key={work.id} className="bg-gray-50 rounded-lg p-4 border border-gray-200">
              <div className="flex justify-between items-start mb-3">
                <div className="text-sm font-medium text-gray-700">
                  {work.title || 'New Publication'}
                </div>
                <button
                  onClick={() => removePublishedWork(work.id)}
                  className="text-red-500 hover:text-red-700 p-1"
                  title="Remove"
                >
                  <TrashIcon className="w-4 h-4" />
                </button>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div>
                  <label className={labelClass}>Title</label>
                  <input
                    type="text"
                    className={inputClass}
                    value={work.title}
                    onChange={(e) => updatePublishedWork(work.id, 'title', e.target.value)}
                    placeholder="Publication title"
                  />
                </div>
                <div>
                  <label className={labelClass}>URL</label>
                  <div className="relative">
                    <LinkIcon className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
                    <input
                      type="url"
                      className={`${inputClass} pl-10`}
                      value={work.url}
                      onChange={(e) => updatePublishedWork(work.id, 'url', e.target.value)}
                      placeholder="https://medium.com/article"
                    />
                  </div>
                </div>
              </div>
            </div>
          ))}
          <button
            onClick={addPublishedWork}
            className="flex items-center gap-2 text-indigo-600 hover:text-indigo-700 font-medium text-sm"
          >
            <PlusIcon className="w-4 h-4" />
            Add Publication
          </button>
        </div>
      </div>

      {/* Interests & Hobbies */}
      <div className={sectionClass}>
        <h4 className={sectionTitleClass}>Interests & Hobbies</h4>
        <div>
          <label className={labelClass}>Enter your interests, separated by commas</label>
          <input
            type="text"
            className={inputClass}
            value={getInterests().join(', ')}
            onChange={(e) => handleInterestsChange(e.target.value)}
            placeholder="Photography, Chess, Open Source, Hiking..."
          />
          {getInterests().length > 0 && (
            <div className="flex flex-wrap gap-2 mt-3">
              {getInterests().map((interest, index) => (
                <span
                  key={index}
                  className="px-3 py-1 bg-emerald-100 text-emerald-700 rounded-full text-sm font-medium"
                >
                  {interest}
                </span>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Links */}
      <div className={sectionClass}>
        <h4 className={sectionTitleClass}>Links</h4>
        <div className="space-y-3">
          <div>
            <label className={labelClass}>Portfolio URL</label>
            <div className="relative">
              <LinkIcon className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
              <input
                type="url"
                className={`${inputClass} pl-10`}
                value={profileData.resume_portfolio_url || ''}
                onChange={(e) => onFieldChange('resume_portfolio_url', e.target.value)}
                placeholder="https://yourportfolio.com"
              />
            </div>
          </div>
          <div>
            <label className={labelClass}>GitHub</label>
            <div className="relative">
              <LinkIcon className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
              <input
                type="url"
                className={`${inputClass} pl-10`}
                value={profileData.resume_github || ''}
                onChange={(e) => onFieldChange('resume_github', e.target.value)}
                placeholder="https://github.com/username"
              />
            </div>
          </div>
          <div>
            <label className={labelClass}>Other Links</label>
            <div className="relative">
              <LinkIcon className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
              <input
                type="url"
                className={`${inputClass} pl-10`}
                value={profileData.resume_other_links || ''}
                onChange={(e) => onFieldChange('resume_other_links', e.target.value)}
                placeholder="https://example.com"
              />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default ResumeTab;
