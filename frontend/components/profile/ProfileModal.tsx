// frontend/components/profile/ProfileModal.tsx
// Slim orchestrator — composes tab components with the useProfileForm hook

import React from 'react';
import {
  X,
  UserCircle,
  Crosshair,
  ListFilter,
  FileUser,
  UserPen,
  LockKeyhole,
  type LucideIcon,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import ResumeTab from './ResumeTab';
import GoalTab from './GoalTab';
import PreferencesTab from './PreferencesTab';
import PersonaTab from './PersonaTab';
import PrivateNotesTab from './PrivateNotesTab';
import ProfileTabBar from './ProfileTabBar';
import FloatingActionButtons from './FloatingActionButtons';
import IncompleteProfileBanner from './IncompleteProfileBanner';
import { Spinner } from '../custom-ui/ios-spinner';
import MatchesEmptyState from '../custom-ui/MatchesEmptyState';
import { trackEvent } from '@/lib/analytics';
import { getEmbeddableWrapperClass } from '@/lib/embeddableModal';
import { useProfileForm, type TabKey } from '@/hooks/useProfileForm';
import type { ProfileData } from '../../types';

const PROFILE_TAB_ICONS: Record<TabKey, LucideIcon> = {
  essential: Crosshair,
  preferences: ListFilter,
  resume: FileUser,
  persona: UserPen,
  private: LockKeyhole,
};

interface ProfileModalProps {
  isOpen: boolean;
  onClose: () => void;
  sessionId: string;
  currentProfile?: ProfileData;
  onProfileUpdate?: (profile: ProfileData) => void;
  userToken?: string;
  startWithVoice?: boolean;
  embedInPage?: boolean;
  backRoute?: string;
  highlightRequired?: boolean;
}

const ProfileModal: React.FC<ProfileModalProps> = ({
  isOpen,
  onClose,
  sessionId,
  currentProfile = {},
  onProfileUpdate,
  userToken,
  startWithVoice = true,
  embedInPage,
  highlightRequired = false,
}) => {
  const state = useProfileForm({
    isOpen,
    onClose,
    sessionId,
    currentProfile,
    onProfileUpdate,
    userToken,
    startWithVoice,
    embedInPage,
    highlightRequired,
  });

  if (!isOpen) return null;

  const wrapperClass = getEmbeddableWrapperClass({
    embedInPage,
    embedExtra: 'overflow-hidden bg-background',
    modalExtra: 'bg-background',
  });

  return (
    <div className={wrapperClass}>
      <header className="section-header border-b">
        <div className="section-header-icon" aria-hidden>
          <UserCircle className="w-5 h-5" strokeWidth={1.5} />
        </div>
        <div className="section-header-text">
          <h1 className="section-header-title">
            {state.isVoiceView ? 'Complete Your Profile' : 'Your Profile'}
          </h1>
          <p className="section-header-subtitle">
            {state.isVoiceView ? 'Have a conversation with Akira to set up your profile' : 'Review and edit your profile. Changes are saved when you click Save.'}
          </p>
        </div>
        {!embedInPage && (
          <Button type="button" variant="ghost" size="icon" onClick={onClose} aria-label="Close" className="section-header-close [&_svg]:size-auto">
            <X className="w-5 h-5" />
          </Button>
        )}
      </header>

      {!userToken ? (
        <div className="flex-1 flex items-center justify-center p-6 bg-[var(--landing-bg)]">
          <div className="w-full max-w-2xl animate-fade-in-up">
            <MatchesEmptyState
              title="View your career profile"
              description="Sign up to save your resume, skills, and preferences to get better company matches and progress tracking."
              showGhostCards={false}
              onSignUp={() => { onClose(); trackEvent('profile_signup_click'); window.location.href = '/auth/signup'; }}
              onExplore={() => { onClose(); window.location.href = '/app/chat'; }}
            />
          </div>
        </div>
      ) : state.isCheckingProfile ? (
        <div className="flex-1 flex items-center justify-center p-8 bg-background">
          <div className="flex flex-col items-center gap-6 animate-fade-in text-center">
            <div className="relative mt-2 mb-4 flex justify-center">
              <Spinner size="xl" className="text-primary" />
            </div>
            <div className="space-y-2">
              <h3 className="text-lg font-bold text-foreground font-card">
                Checking your career profile
              </h3>
              <p className="text-sm text-muted-foreground max-w-[240px] leading-relaxed">
                Syncing data and preparing your personalized experience...
              </p>
            </div>
            <div className="flex gap-1.5">
              {[0, 1, 2].map(i => (
                <div
                  key={i}
                  className="w-1.5 h-1.5 rounded-full bg-primary animate-bounce"
                  style={{ animationDelay: `${i * 150}ms` }}
                />
              ))}
            </div>
          </div>
        </div>
      ) : (
        <>
          <ProfileTabBar
            visibleTabs={state.visibleTabs}
            activeTab={state.activeTab}
            onTabChange={state.setActiveTab}
            tabIcons={PROFILE_TAB_ICONS}
            effectiveHighlightRequired={state.effectiveHighlightRequired}
            missingMatchSummary={state.missingMatchSummary}
            onTalkToAkira={() => state.akira.open({ onClose: () => { void state.handleVoiceClose(); } })}
          />

          <div className="flex-1 overflow-auto p-4 sm:p-6 bg-background relative">
            <div className="absolute top-0 left-0 right-0 h-4 bg-gradient-to-b from-background to-transparent pointer-events-none z-10" aria-hidden />
            <div className="max-w-full mx-auto animate-fade-in pb-24">
              {state.effectiveHighlightRequired && (
                <IncompleteProfileBanner
                  profileData={state.profileData}
                  canProceedToMatches={state.canProceedToMatches}
                  onTabChange={state.setActiveTab}
                />
              )}
              {state.activeTab === 'resume' && (
                <div className="max-w-3xl mx-auto rounded-2xl border border-border bg-card p-5 sm:p-6 shadow-sm">
                  <ResumeTab
                    profileData={state.profileData}
                    onFieldChange={state.handleFieldChange}
                    userToken={userToken}
                    highlightSkillsRequired={highlightRequired && state.missingMatchFields.some((field) => field.key === 'resume_skills')}
                  />
                </div>
              )}
              {state.activeTab === 'essential' && (
                <GoalTab
                  profileData={state.profileData}
                  onFieldChange={state.handleFieldChange}
                  highlightRequired={state.effectiveHighlightRequired}
                />
              )}
              {state.activeTab === 'preferences' && (
                <PreferencesTab
                  profileData={state.profileData}
                  onFieldChange={state.handleFieldChange}
                  highlightRequired={state.effectiveHighlightRequired}
                />
              )}
              {state.activeTab === 'private' && (
                <PrivateNotesTab
                  profileData={state.profileData}
                  onFieldChange={state.handleFieldChange}
                  highlightRequired={state.effectiveHighlightRequired}
                />
              )}
              {state.activeTab === 'persona' && (
                <PersonaTab
                  profileData={state.profileData}
                  sessionId={sessionId}
                  userToken={userToken}
                  canProceedToMatches={state.canProceedToMatches}
                  missingMatchSummary={state.missingMatchSummary}
                  portfolioCacheClearRef={state.portfolioCacheClearRef}
                />
              )}
            </div>

            <FloatingActionButtons
              isSaving={state.isSaving}
              userToken={userToken}
              onSave={state.handleSave}
              onNext={() => { void state.handleNext(); }}
              isLastTab={state.visibleTabs.findIndex(tab => tab.key === state.activeTab) === state.visibleTabs.length - 1}
              nextDisabled={state.isSaving || (state.effectiveHighlightRequired && state.visibleTabs.findIndex(tab => tab.key === state.activeTab) === state.visibleTabs.length - 1 && !state.canProceedToMatches)}
              nextTitle={state.effectiveHighlightRequired && !state.canProceedToMatches ? 'Fill in Target Role and Skills first' : undefined}
            />
          </div>
        </>
      )}
    </div>
  );
};

export default ProfileModal;
