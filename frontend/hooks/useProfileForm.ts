// frontend/hooks/useProfileForm.ts
// All state, effects, and handlers for ProfileModal — zero JSX

import { useState, useEffect, useRef, useCallback } from 'react';
import { useRouter } from 'next/navigation';
import { useAuth } from './useAuth';
import { useProfileOptional } from '@/contexts/ProfileContext';
import { useToast } from '@/components/ui/Toast';
import { useAkira } from '@/contexts/AkiraContext';
import { debugLog, debugError } from '@/lib/debugLog';
import { trackEvent } from '@/lib/analytics';
import { apiClient, ApiError, isApiAbortError } from '@/lib/apiClient';
import {
  canProceedToMatches as canProfileProceedToMatches,
  getMissingMatchFieldDetails,
} from '@/lib/profileJourney';
import type { ProfileData, ProfileFieldValue } from '@/types';

export type TabKey = 'essential' | 'resume' | 'persona' | 'private';

export const TABS: { key: TabKey; label: string; isPrivate?: boolean }[] = [
  { key: 'essential', label: 'Goal' },
  { key: 'resume', label: 'Resume' },
  { key: 'persona', label: 'Your Persona' },
  { key: 'private', label: 'Private notes', isPrivate: true },
];

interface UseProfileFormOptions {
  isOpen: boolean;
  onClose: () => void;
  sessionId: string;
  currentProfile: ProfileData;
  onProfileUpdate?: (profile: ProfileData) => void;
  userToken?: string;
  startWithVoice: boolean;
  embedInPage?: boolean;
  highlightRequired: boolean;
}

export function useProfileForm({
  isOpen,
  onClose,
  sessionId,
  currentProfile,
  onProfileUpdate,
  userToken,
  startWithVoice,
  embedInPage,
  highlightRequired,
}: UseProfileFormOptions) {
  const router = useRouter();
  const toast = useToast();
  const { user } = useAuth();
  const akira = useAkira();
  const profileCtx = useProfileOptional();

  // ── State ──────────────────────────────────────────────────────────
  const [activeTab, setActiveTab] = useState<TabKey>('essential');
  const [profileData, setProfileData] = useState<ProfileData>({});
  const [isSaving, setIsSaving] = useState(false);
  const [showAssessment, setShowAssessment] = useState(false);
  const [profileComplete, setProfileComplete] = useState(false);
  const [showFormView, setShowFormView] = useState(!startWithVoice);
  const [profileCheckDone, setProfileCheckDone] = useState(!startWithVoice);

  // ── Refs ───────────────────────────────────────────────────────────
  const didAutoOpenAkiraRef = useRef(false);
  const hasShownCompleteToast = useRef(false);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const lastProfileFetchAt = useRef<number>(0);
  const PROFILE_FETCH_THROTTLE_MS = 2000;
  const portfolioCacheClearRef = useRef<{ clearCache?: () => void }>({});
  const saveControllerRef = useRef<AbortController | null>(null);
  const onProfileUpdateRef = useRef(onProfileUpdate);
  const toastRef = useRef(toast);
  onProfileUpdateRef.current = onProfileUpdate;
  toastRef.current = toast;

  useEffect(() => {
    return () => {
      saveControllerRef.current?.abort();
    };
  }, []);

  // ── Helpers ────────────────────────────────────────────────────────
  const isProfileComplete = (profile: Record<string, unknown>) =>
    canProfileProceedToMatches(profile);

  const fetchLatestProfile = async (signal?: AbortSignal): Promise<ProfileData | null> => {
    if (!userToken) return null;
    try {
      const data = await apiClient<{ profile?: ProfileData }>('/user/profile', { method: 'GET', signal });
      return data.profile || {};
    } catch (error) {
      if (isApiAbortError(error)) return null;
      debugError('Error fetching latest profile:', error);
      return null;
    }
  };

  // ── Effects ────────────────────────────────────────────────────────

  // Reset state when modal closes
  useEffect(() => {
    if (!isOpen) {
      hasShownCompleteToast.current = false;
      setShowFormView(!startWithVoice);
      setProfileCheckDone(!startWithVoice);
      didAutoOpenAkiraRef.current = false;
    }
  }, [isOpen, startWithVoice]);

  // Initialize profileData from currentProfile
  useEffect(() => {
    setProfileData({ ...currentProfile });
    if (isProfileComplete(currentProfile)) {
      hasShownCompleteToast.current = true;
    }
  }, [currentProfile]);

  // Personalize flow: on open, check if profile is already complete
  useEffect(() => {
    if (!isOpen || !startWithVoice || !userToken) return;

    const isProfileAlreadyPopulated = currentProfile && Object.keys(currentProfile).length > 0;
    if (isProfileAlreadyPopulated) {
      setProfileCheckDone(true);
      setShowFormView(true);
      return;
    }

    let cancelled = false;
    const controller = new AbortController();
    const check = async () => {
      if (Date.now() - lastProfileFetchAt.current < PROFILE_FETCH_THROTTLE_MS) return;
      lastProfileFetchAt.current = Date.now();
      try {
        const data = await apiClient<{ profile?: ProfileData }>('/user/profile', { method: 'GET', signal: controller.signal });
        if (cancelled) {
          setProfileCheckDone(true);
          return;
        }
        const profile = data.profile || {};
        if (cancelled) return;

        setProfileCheckDone(true);
        if (isProfileComplete(profile)) {
          setProfileData({ ...profile } as unknown as ProfileData);
          hasShownCompleteToast.current = true;
          onProfileUpdateRef.current?.(profile as unknown as ProfileData);
        }
        setShowFormView(true);
      } catch (e) {
        if (isApiAbortError(e)) return;
        if (!cancelled) setProfileCheckDone(true);
        debugError('Error checking profile:', e);
      }
    };
    check();
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [isOpen, startWithVoice, userToken]);

  // Fast-path: if ProfileContext already has data when we open, skip the API check entirely.
  // The effect above misses this case because currentProfile is not in its dep array.
  useEffect(() => {
    if (!isOpen || !startWithVoice || profileCheckDone) return;
    if (currentProfile && Object.keys(currentProfile).length > 0) {
      setProfileCheckDone(true);
      setShowFormView(true);
    }
  }, [isOpen, startWithVoice, profileCheckDone, currentProfile]);

  // Poll GET /user/profile while Akira is active
  useEffect(() => {
    if (!isOpen || !userToken || !startWithVoice || akira.ui === 'closed' || !profileCheckDone) return;
    const controller = new AbortController();

    const fetchAndShowForm = async () => {
      if (Date.now() - lastProfileFetchAt.current < PROFILE_FETCH_THROTTLE_MS) return;
      lastProfileFetchAt.current = Date.now();
      try {
        const data = await apiClient<{ profile?: ProfileData }>('/user/profile', { method: 'GET', signal: controller.signal });
        const profile = data.profile || {};
        if (!isProfileComplete(profile) || hasShownCompleteToast.current) return;

        hasShownCompleteToast.current = true;
        setProfileComplete(true);
        setProfileData({ ...profile } as unknown as ProfileData);
        trackEvent('profile_saved');
        onProfileUpdateRef.current?.(profile as unknown as ProfileData);
        toastRef.current?.success('Profile saved', 'Your profile has been saved. You can review or edit it below.');
      } catch (e) {
        if (isApiAbortError(e)) return;
        debugError('Error checking profile:', e);
      }
    };

    const POLL_INTERVAL_MS = 8000;
    const INITIAL_DELAY_MS = 2000;
    const startDelay = setTimeout(() => {
      fetchAndShowForm();
      const interval = setInterval(fetchAndShowForm, POLL_INTERVAL_MS);
      intervalRef.current = interval;
    }, INITIAL_DELAY_MS);
    return () => {
      clearTimeout(startDelay);
      if (intervalRef.current) clearInterval(intervalRef.current);
      controller.abort();
    };
  }, [isOpen, userToken, startWithVoice, akira.ui, profileCheckDone]);

  // Auto-open Akira overlay for voice-first flows
  useEffect(() => {
    if (!isOpen || !startWithVoice || !userToken) return;
    if (!profileCheckDone) return;
    if (didAutoOpenAkiraRef.current) return;
    const complete = isProfileComplete(currentProfile);
    if (!complete) {
      didAutoOpenAkiraRef.current = true;
      akira.open({ onClose: () => { void handleVoiceClose(); } });
    }
  }, [isOpen, startWithVoice, userToken, profileCheckDone, currentProfile, akira]);

  // Rehydrate draft from localStorage
  useEffect(() => {
    if (user?.id && isOpen) {
      const saved = localStorage.getItem(`profile_draft_${user.id}`);
      if (saved) {
        const draft = JSON.parse(saved);
        if (Object.keys(draft).length > 0) {
          setProfileData(prev => ({ ...prev, ...draft }));
          debugLog('Rehydrated profile draft from localStorage');
        }
      }
    }
  }, [user?.id, isOpen]);

  // ── Handlers ───────────────────────────────────────────────────────

  const handleFieldChange = (fieldKey: string, value: ProfileFieldValue) => {
    setProfileData(prev => {
      const next = { ...prev, [fieldKey]: value };
      if (user?.id) {
        localStorage.setItem(`profile_draft_${user.id}`, JSON.stringify(next));
      }
      return next;
    });
  };

  const persistProfile = async ({
    showSuccessToast,
    redirectOnComplete,
  }: {
    showSuccessToast: boolean;
    redirectOnComplete: boolean;
  }): Promise<boolean> => {
    setIsSaving(true);
    saveControllerRef.current?.abort();
    const controller = new AbortController();
    saveControllerRef.current = controller;
    try {
      if (userToken) {
        await apiClient('/user/profile', {
          method: 'PUT',
          signal: controller.signal,
          body: JSON.stringify({ session_id: sessionId, profile_data: profileData }),
        });

        portfolioCacheClearRef.current?.clearCache?.();

        if (profileCtx) {
          profileCtx.mergeLocal(profileData as Record<string, unknown>);
          void profileCtx.refresh();
        }

        if (onProfileUpdate) {
          onProfileUpdate(profileData);
        }

        if (redirectOnComplete && highlightRequired && canProfileProceedToMatches(profileData as Record<string, unknown>)) {
          router.replace('/app/profile');
        }

        if (showSuccessToast) {
          toast.success('Profile saved', 'Your changes have been saved.');
        }
        trackEvent('profile_saved');

        if (user?.id) {
          localStorage.removeItem(`profile_draft_${user.id}`);
        }
      } else {
        if (onProfileUpdate) {
          onProfileUpdate(profileData);
        }
      }
      return true;
    } catch (error) {
      if (isApiAbortError(error)) return false;
      debugError('Error saving profile:', error);
      toast.error('Save failed', error instanceof ApiError ? error.message : 'An unexpected error occurred. Please try again.');
      return false;
    } finally {
      if (saveControllerRef.current === controller) {
        saveControllerRef.current = null;
      }
      setIsSaving(false);
    }
  };

  const handleSave = async () => {
    await persistProfile({ showSuccessToast: true, redirectOnComplete: true });
  };

  const handleVoiceClose = async () => {
    const latestProfile = await fetchLatestProfile();
    const mergedProfile = latestProfile || profileData;

    setProfileCheckDone(true);
    setActiveTab('essential');

    if (latestProfile) {
      setProfileData({ ...latestProfile } as unknown as ProfileData);
      onProfileUpdateRef.current?.(latestProfile as unknown as ProfileData);
    }

    if (canProfileProceedToMatches(mergedProfile as Record<string, unknown>)) {
      router.push('/app/matches');
      return;
    }

    toast.info('Profile still incomplete', 'Add your target role and skills, or continue with Akira to unlock matches.');
  };

  const handleAssessmentComplete = () => {
    setShowAssessment(false);
  };

  // ── Derived values ─────────────────────────────────────────────────
  const canProceedToMatches = canProfileProceedToMatches(profileData as Record<string, unknown>);
  const isActuallyIncomplete = !canProceedToMatches;
  const effectiveHighlightRequired = highlightRequired && isActuallyIncomplete;

  const missingMatchFields = getMissingMatchFieldDetails(profileData as Record<string, unknown>);
  const missingMatchSummary = missingMatchFields
    .map((field) => `${field.label} on ${field.tab} tab`)
    .join(', ');

  const visibleTabs = (effectiveHighlightRequired && !embedInPage)
    ? TABS.filter(tab => tab.key !== 'persona' && tab.key !== 'private')
    : TABS;

  const handleNext = async () => {
    const didSave = await persistProfile({ showSuccessToast: false, redirectOnComplete: false });
    if (!didSave) return;

    const currentIndex = visibleTabs.findIndex(tab => tab.key === activeTab);
    if (currentIndex < visibleTabs.length - 1) {
      setActiveTab(visibleTabs[currentIndex + 1].key);
      const modalContent = document.querySelector('.flex-1.overflow-auto');
      if (modalContent) modalContent.scrollTo({ top: 0, behavior: 'smooth' });
    } else {
      if (highlightRequired && !canProceedToMatches) {
        setActiveTab('essential');
        const modalContent = document.querySelector('.flex-1.overflow-auto');
        if (modalContent) modalContent.scrollTo({ top: 0, behavior: 'smooth' });
        return;
      }
      onClose();
    }
  };

  const isCheckingProfile = startWithVoice && !profileCheckDone;
  const isVoiceView = profileCheckDone && startWithVoice && akira.ui !== 'closed';

  return {
    // State
    activeTab,
    setActiveTab,
    profileData,
    isSaving,
    showAssessment,
    profileComplete,
    showFormView,
    profileCheckDone,
    isCheckingProfile,
    isVoiceView,

    // Derived
    canProceedToMatches,
    effectiveHighlightRequired,
    missingMatchFields,
    missingMatchSummary,
    visibleTabs,

    // Handlers
    handleFieldChange,
    handleSave,
    handleNext,
    handleVoiceClose,
    handleAssessmentComplete,

    // Refs
    portfolioCacheClearRef,

    // Context
    akira,
    userToken,
  };
}
