'use client';

import React from 'react';
import { useAuth } from '@/hooks/useAuth';
import LandingLayout from './LandingLayout';
import HeroSection from './sections/HeroSection';
import HowItWorksIntro from './sections/HowItWorksIntro';
import StepMeetAkira from './sections/StepMeetAkira';
import StepSmartPipeline from './sections/StepSmartPipeline';
import StepOutreach from './sections/StepOutreach';
import StepGrowth from './sections/StepGrowth';
import ShowcaseBand from './sections/ShowcaseBand';
import FAQSection from './sections/FAQSection';
import FinalCTA from './sections/FinalCTA';

export default function LandingPage() {
  const { user } = useAuth();
  const isAuthenticated = !!user;

  return (
    <LandingLayout currentPage="home">
      <main className="landing-main">
        <HeroSection isAuthenticated={isAuthenticated} />
        <HowItWorksIntro />
        <StepMeetAkira />
        <StepSmartPipeline />
        <StepOutreach />
        <StepGrowth />
        <ShowcaseBand />
        <FAQSection />
        <FinalCTA isAuthenticated={isAuthenticated} />
      </main>
    </LandingLayout>
  );
}
