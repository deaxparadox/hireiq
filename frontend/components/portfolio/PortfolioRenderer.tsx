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

interface PortfolioRendererProps {
  profileData: Record<string, any>;
  sessionId?: string;
  userToken?: string;
  onError?: (error: string) => void;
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

const PortfolioRenderer: React.FC<PortfolioRendererProps> = ({
  profileData,
  sessionId,
  userToken,
  onError
}) => {
  const [portfolioData, setPortfolioData] = useState<PortfolioData | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastProfileHash, setLastProfileHash] = useState<string>('');

  // Helper function to generate profile hash
  const generateProfileHash = (profile: Record<string, any>) => {
    const profileString = JSON.stringify(profile, Object.keys(profile).sort());
    return btoa(profileString).slice(0, 16); // Simple hash for frontend
  };

  console.log('🎨 PortfolioRenderer rendered with:', {
    profileDataKeys: Object.keys(profileData).length,
    sessionId,
    hasToken: !!userToken,
    currentState: { portfolioData: !!portfolioData, isLoading, error }
  });

  // Function to generate portfolio
  const generatePortfolio = async (forceRegenerate: boolean = false) => {
    console.log('🚀 generatePortfolio called', { forceRegenerate });
    
    // Don't generate if already loading
    if (isLoading) {
      console.log('⏸️ Already loading, skipping');
      return;
    }

    // Check if profile data has changed
    const currentProfileHash = generateProfileHash(profileData);
    
    if (!forceRegenerate && portfolioData && lastProfileHash === currentProfileHash) {
      console.log('✅ Profile unchanged and have portfolio data, skipping');
      return;
    }

    console.log('📡 Starting portfolio generation...');
    setIsLoading(true);
    setError(null);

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
      
      // Set the data and update hash
      setPortfolioData(data);
      setLastProfileHash(currentProfileHash);
      console.log('✅ Portfolio data set in state and hash updated');
      
      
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

  // Effect to trigger generation when profile changes significantly
  useEffect(() => {
    console.log('📍 useEffect triggered');
    
    // Check if we have enough profile data
    const filledFields = Object.values(profileData).filter(v => 
      v && v !== '' && (!Array.isArray(v) || v.length > 0)
    ).length;
    
    console.log('📊 Profile has', filledFields, 'filled fields');
    
    if (filledFields >= 5) {
      console.log('✅ Enough data, checking if generation needed');
      generatePortfolio(false); // Don't force, let the function decide based on hash
    } else {
      console.log('⚠️ Not enough data (need at least 5 fields)');
      // Clear portfolio if we no longer have enough data
      if (portfolioData) {
        setPortfolioData(null);
        setLastProfileHash('');
      }
    }
  }, [JSON.stringify(profileData)]); // Only trigger when actual content changes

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

  // WAITING STATE (has enough data but no portfolio yet)
  if (!portfolioData) {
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