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

    // Original auto-generation logic (for backward compatibility)
    const filledFields = Object.values(profileData).filter(v =>
      v && v !== '' && (!Array.isArray(v) || v.length > 0)
    ).length;

    console.log('📊 Profile has', filledFields, 'filled fields');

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

  // Count filled fields for display
  const filledFieldCount = Object.values(profileData).filter(v => 
    v && v !== '' && (!Array.isArray(v) || v.length > 0)
  ).length;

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
          className="portfolio-generate-btn"
          style={{
            marginTop: '1rem',
            backgroundColor: '#2563EB',
            color: 'white',
            padding: '0.75rem 1.5rem',
            border: 'none',
            borderRadius: '0.5rem',
            cursor: 'pointer',
            fontSize: '1rem',
            fontWeight: '500'
          }}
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
            className="portfolio-error-retry"
            style={{
              marginTop: '1rem',
              backgroundColor: '#DC2626',
              color: 'white',
              padding: '0.5rem 1rem',
              border: 'none',
              borderRadius: '0.375rem',
              cursor: 'pointer'
            }}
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