// frontend/components/portfolio/PortfolioRenderer.tsx

import React, { useEffect, useState } from 'react';
import { 
  BriefcaseIcon, 
  CodeBracketIcon,
  AcademicCapIcon,
  UserGroupIcon,
  LightBulbIcon,
  ChartBarIcon,
  BuildingOfficeIcon,
  GlobeAltIcon,
  DocumentTextIcon,
  StarIcon
} from '@heroicons/react/24/outline';
import EngineerTemplate from './templates/EngineerTemplate';
import DesignerTemplate from './templates/DesignerTemplate';
import ManagerTemplate from './templates/ManagerTemplate';
import DynamicTemplate from './templates/DynamicTemplate';
import '../../styles/Portfolio.css';

// TypeScript interfaces
export interface PortfolioSection {
  title: string;
  fields: string[];
  text?: string;
  layout: 'list' | 'grid' | 'narrative' | 'badges';
  priority: number;
  icon?: string;
  data?: {
    skill_matrix?: Array<{
      skill: string;
      proof_impact?: string;
      impact?: string;
      transferable_trait?: string;
      applies_to?: string;
    }>;
    industry_matrix?: Array<{
      industry: string;
      stars: number;
      value_prop: string;
    }>;
    hidden_assets?: Array<{
      asset: string;
      value: string;
    }>;
    personality?: string;
    superpowers?: string[];
    growth_edge?: string[];
    career_path?: string;
    accelerators?: Array<{
      status: string;
      action: string;
      note?: string;
    }>;
    [key: string]: unknown;
  };
}

export interface PortfolioData {
  template: string;
  persona: string;
  professional_summary: string;
  sections: PortfolioSection[];
  field_order: string[];
  metadata: {
    total_fields: number;
    filled_fields: number;
    completion_percentage: number;
  };
  confidence: number;
}


// Icon mapping
const iconMap: Record<string, React.ComponentType<any>> = {
  briefcase: BriefcaseIcon,
  code: CodeBracketIcon,
  graduation: AcademicCapIcon,
  users: UserGroupIcon,
  lightbulb: LightBulbIcon,
  chart: ChartBarIcon,
  building: BuildingOfficeIcon,
  globe: GlobeAltIcon,
  document: DocumentTextIcon,
  star: StarIcon,
};

// Template registry
const templateRegistry: Record<string, React.ComponentType<any>> = {
  'engineer_profile': EngineerTemplate,
  'designer_profile': DesignerTemplate,
  'manager_profile': ManagerTemplate,
  'dynamic_profile': DynamicTemplate,
};

// Profile fields list (27 total) - used for counting filled fields
// Must match backend/models/profile.py and frontend/components/profile/ProfileModal.tsx
const PROFILE_FIELDS = [
  // Essential (10)
  'target_role', 'target_industry', 'target_company_type', 'target_location',
  'min_salary_fulltime', 'min_salary_parttime', 'availability_to_start',
  'preferred_hours_per_week', 'visa_sponsorship_required', 'working_language_pref',
  // Career Priorities (6)
  'purpose_culture_priority', 'diversity_inclusion_priority', 'career_growth_priority',
  'work_life_balance_priority', 'tech_stack_priority', 'location_flexibility_priority',
  // Soft Skills (4)
  'communication_style', 'teamwork_leadership', 'adaptability_creativity', 'personality_type',
  // Resume (7)
  'current_role', 'resume_full_name', 'resume_email', 'resume_education',
  'resume_work_experience', 'resume_skills', 'resume_certifications'
];

interface PortfolioRendererProps {
  profileData: Record<string, any>;
  sessionId?: string;
  userToken?: string;
  onError?: (error: string) => void;
  manualTrigger?: boolean; // NEW: Only generate when manually triggered
  onCacheClear?: () => void; // NEW: Callback to notify when cache is cleared
}

const PortfolioRenderer: React.FC<PortfolioRendererProps> = ({
  profileData,
  sessionId,
  userToken,
  onError,
  manualTrigger = true, // NEW: Default to manual trigger only
  onCacheClear // NEW: Callback to notify when cache is cleared
}) => {
  const [portfolioData, setPortfolioData] = useState<PortfolioData | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastProfileHash, setLastProfileHash] = useState<string>('');
  const [hasTriggered, setHasTriggered] = useState(false); // NEW: Track if user has clicked to generate

  // Helper function to generate profile hash
  const generateProfileHash = (profile: Record<string, any>) => {
    const profileString = JSON.stringify(profile, Object.keys(profile).sort());
    return btoa(profileString).slice(0, 16); // Simple hash for frontend
  };

  // NEW: Cache key for localStorage
  const getCacheKey = (sessionId?: string, userToken?: string) => {
    const identifier = userToken ? `user_${userToken.slice(-8)}` : `session_${sessionId}`;
    return `portfolio_cache_${identifier}`;
  };

  // NEW: Save portfolio to localStorage
  const saveToCache = (data: PortfolioData, hash: string) => {
    try {
      const cacheData = {
        portfolio: data,
        hash: hash,
        timestamp: Date.now(),
        sessionId: sessionId
      };
      localStorage.setItem(getCacheKey(sessionId, userToken), JSON.stringify(cacheData));
      console.log('💾 Portfolio saved to cache with hash:', hash);
    } catch (error) {
      console.warn('⚠️ Failed to save portfolio to cache:', error);
    }
  };

  // NEW: Load portfolio from localStorage
  const loadFromCache = (currentHash: string) => {
    try {
      const cached = localStorage.getItem(getCacheKey(sessionId, userToken));
      if (!cached) return null;

      const cacheData = JSON.parse(cached);

      // Check if hash matches (profile hasn't changed)
      if (cacheData.hash === currentHash) {
        console.log('✅ Portfolio loaded from cache with matching hash:', currentHash);
        return cacheData.portfolio;
      } else {
        console.log('❌ Cache hash mismatch, will regenerate. Cached:', cacheData.hash, 'Current:', currentHash);
        // Clear outdated cache
        localStorage.removeItem(getCacheKey(sessionId, userToken));
        return null;
      }
    } catch (error) {
      console.warn('⚠️ Failed to load portfolio from cache:', error);
      return null;
    }
  };

  // NEW: Clear cache (called when profile is saved)
  const clearCache = () => {
    try {
      localStorage.removeItem(getCacheKey(sessionId, userToken));
      console.log('🗑️ Portfolio cache cleared');
    } catch (error) {
      console.warn('⚠️ Failed to clear portfolio cache:', error);
    }
  };

  console.log('🎨 PortfolioRenderer rendered with:', {
    profileDataKeys: Object.keys(profileData).length,
    sessionId,
    hasToken: !!userToken,
    currentState: { portfolioData: !!portfolioData, isLoading, error }
  });

  // Function to generate portfolio with caching
  const generatePortfolio = async (forceRegenerate: boolean = false) => {
    console.log('🚀 generatePortfolio called', { forceRegenerate, manualTrigger, hasTriggered });

    // Don't generate if already loading
    if (isLoading) {
      console.log('⏸️ Already loading, skipping');
      return;
    }

    // Check if profile data has changed
    const currentProfileHash = generateProfileHash(profileData);

    // First, try to load from cache if not forcing regeneration
    if (!forceRegenerate) {
      const cachedPortfolio = loadFromCache(currentProfileHash);
      if (cachedPortfolio) {
        console.log('🎯 Using cached portfolio');
        setPortfolioData(cachedPortfolio);
        setLastProfileHash(currentProfileHash);
        setHasTriggered(true);
        return;
      }
    }

    // Check if we already have current data and hash matches
    if (!forceRegenerate && portfolioData && lastProfileHash === currentProfileHash) {
      console.log('✅ Profile unchanged and have portfolio data, skipping');
      return;
    }

    console.log('📡 Starting portfolio generation...');
    setIsLoading(true);
    setError(null);
    setHasTriggered(true);

    try {
      const requestBody = {
        profile_data: profileData,
        session_id: sessionId,
        include_narrative: true
      };

      console.log('📡 Sending POST to /portfolio/generate');
      console.log('📡 Request body:', JSON.stringify(requestBody).substring(0, 200) + '...');

      const response = await fetch('http://localhost:8000/portfolio/generate', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(userToken && { 'Authorization': `Bearer ${userToken}` })
        },
        body: JSON.stringify(requestBody)
      });

      console.log('📡 Response status:', response.status);

      if (!response.ok) {
        const errorText = await response.text();
        console.error('❌ Error response:', errorText);
        throw new Error(`Server error: ${response.status}`);
      }

      const data = await response.json();
      console.log('✅ Portfolio data received:', data);

      // Set the data, update hash, and save to cache
      setPortfolioData(data);
      setLastProfileHash(currentProfileHash);
      saveToCache(data, currentProfileHash);
      console.log('✅ Portfolio data set in state, hash updated, and saved to cache');


    } catch (err: any) {
      console.error('❌ Portfolio generation failed:', err);
      const errorMsg = err.message || 'Failed to generate portfolio';
      setError(errorMsg);
      if (onError) {
        onError(errorMsg);
      }
    } finally {
      setIsLoading(false);
      console.log('🏁 Generation complete, isLoading set to false');
    }
  };

  // Effect to check cache on component mount and when profile data changes
  useEffect(() => {
    console.log('📍 useEffect triggered - checking cache');

    // Only try to load from cache on mount or when user has already triggered generation once
    if (!hasTriggered) {
      console.log('🔍 User has not triggered generation yet, checking cache for existing data...');

      const currentProfileHash = generateProfileHash(profileData);
      const cachedPortfolio = loadFromCache(currentProfileHash);

      if (cachedPortfolio) {
        console.log('✅ Found cached portfolio, loading it');
        setPortfolioData(cachedPortfolio);
        setLastProfileHash(currentProfileHash);
        setHasTriggered(true);
      } else {
        console.log('❌ No cached portfolio found');
      }
    }

    // For manual trigger mode, don't auto-generate - user must click Persona tab
    if (manualTrigger) {
      console.log('🔒 Manual trigger mode: waiting for user to click Persona tab');
      return;
    }

    // Count only the 27 actual profile fields (not system fields like id, user_id, etc.)
    const filledFields = PROFILE_FIELDS.filter(field => {
      const value = profileData[field];
      return value && value !== '' && (!Array.isArray(value) || value.length > 0);
    }).length;

    console.log('📊 Profile has', filledFields, 'filled fields out of 27');

    if (filledFields >= 5 && hasTriggered) {
      console.log('✅ Enough data and user has triggered, checking if generation needed');
      generatePortfolio(false);
    } else {
      console.log('⚠️ Not enough data or user has not triggered generation');
      // Clear portfolio if we no longer have enough data
      if (filledFields < 5 && portfolioData) {
        setPortfolioData(null);
        setLastProfileHash('');
      }
    }
  }, [JSON.stringify(profileData), hasTriggered]); // Depend on profile data and trigger state

  // Expose clearCache function to parent through callback
  useEffect(() => {
    if (onCacheClear) {
      // Store clearCache function reference in parent
      (onCacheClear as any).clearCache = clearCache;
    }
  }, [onCacheClear]);

  // Manual retry button handler
  const handleRetry = () => {
    console.log('🔄 Manual retry triggered');
    setPortfolioData(null); // Clear existing data
    setError(null); // Clear error
    setLastProfileHash(''); // Reset hash to force regeneration
    generatePortfolio(true); // Force regeneration
  };

  // Count filled fields for display - uses PROFILE_FIELDS constant defined at top of file
  const filledFieldCount = PROFILE_FIELDS.filter(field => {
    const value = profileData[field];
    return value && value !== '' && (!Array.isArray(value) || value.length > 0);
  }).length;

  // LOADING STATE
  if (isLoading) {
    console.log('🔄 Rendering loading state');
    return (
      <div className="portfolio-loading">
        <div className="portfolio-loading-content">
          <div className="portfolio-loading-spinner"></div>
          <p className="portfolio-loading-text">Generating your professional portfolio...</p>
          <p className="portfolio-loading-subtext">This may take a few moments...</p>
        </div>
      </div>
    );
  }

  // ERROR STATE
  if (error) {
    console.log('❌ Rendering error state:', error);
    return (
      <div className="portfolio-error">
        <p className="portfolio-error-text">Error: {error}</p>
        <button 
          onClick={handleRetry}
          className="portfolio-error-retry"
        >
          Try Again
        </button>
      </div>
    );
  }

  // NOT ENOUGH DATA STATE
  if (filledFieldCount < 5) {
    console.log('⚠️ Rendering not enough data state');
    return (
      <div className="portfolio-empty">
        <DocumentTextIcon className="portfolio-empty-icon" />
        <h3 className="portfolio-empty-title">
          Complete your profile to generate a professional portfolio
        </h3>
        <p className="portfolio-empty-text">
          You have filled <strong>{filledFieldCount} fields</strong>
        </p>
        <p className="portfolio-empty-hint">
          Fill in at least 5 fields to see your portfolio
        </p>
      </div>
    );
  }

  // MANUAL TRIGGER STATE (has enough data but user hasn't clicked yet)
  if (manualTrigger && !hasTriggered && !portfolioData) {
    console.log('👆 Rendering manual trigger state');
    return (
      <div className="portfolio-empty">
        <DocumentTextIcon className="portfolio-empty-icon" />
        <h3 className="portfolio-empty-title">
          Generate Your Professional Portfolio
        </h3>
        <p className="portfolio-empty-text">
          You have filled <strong>{filledFieldCount} fields</strong> - ready to create your portfolio!
        </p>
        <button
          onClick={() => generatePortfolio(false)}
          className="portfolio-generate-btn mt-4 bg-gradient-to-r from-indigo-500 to-violet-500 hover:from-indigo-600 hover:to-violet-600 text-white px-6 py-3 rounded-lg cursor-pointer text-base font-medium transition-colors"
        >
          Generate My Portfolio
        </button>
      </div>
    );
  }

  // WAITING STATE (has enough data but no portfolio yet after triggering)
  if (!portfolioData && hasTriggered) {
    console.log('⏳ Rendering waiting state');
    return (
      <div className="portfolio-loading">
        <div className="portfolio-loading-content">
          <div className="portfolio-loading-spinner"></div>
          <p className="portfolio-loading-text">Preparing your portfolio...</p>
          <button
            onClick={handleRetry}
            className="portfolio-error-retry mt-4 bg-red-600 hover:bg-red-700 text-white px-4 py-2 rounded-md cursor-pointer transition-colors"
          >
            Click here if it's taking too long
          </button>
        </div>
      </div>
    );
  }

  // SUCCESS STATE - Portfolio ready
  console.log('✅ Rendering portfolio');

  // Guard against null portfolioData (TypeScript safety)
  if (!portfolioData) {
    return null;
  }

  // Select appropriate template
  const TemplateComponent = templateRegistry[portfolioData.template] || DynamicTemplate;
  

  return (
    <div className="portfolio-container">
      <div className={`${portfolioData.template.replace('_profile', '')}-portfolio`}>
        <TemplateComponent
          portfolioData={portfolioData}
          profileData={profileData}
          iconMap={iconMap}
        />
      </div>

      {/* Debug Info */}
      {process.env.NODE_ENV === 'development' && (
        <details className="portfolio-debug">
          <summary className="portfolio-debug-summary">
            Debug: Portfolio Data
          </summary>
          <pre className="portfolio-debug-content">
            {JSON.stringify(portfolioData, null, 2)}
          </pre>
        </details>
      )}
    </div>
  );
};

export default PortfolioRenderer;