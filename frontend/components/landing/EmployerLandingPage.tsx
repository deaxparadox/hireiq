'use client';

import React from 'react';
import EmployerLandingLayout from './EmployerLandingLayout';
import EmployerHeroSection from './sections/employer/EmployerHeroSection';
import EmployerHowItWorksIntro from './sections/employer/EmployerHowItWorksIntro';
import EmployerStepMeetArika from './sections/employer/EmployerStepMeetArika';
import EmployerStepSmartPipeline from './sections/employer/EmployerStepSmartPipeline';
import EmployerStepOutreach from './sections/employer/EmployerStepOutreach';
import EmployerStepGrowth from './sections/employer/EmployerStepGrowth';
import EmployerShowcaseBand from './sections/employer/EmployerShowcaseBand';
import EmployerFAQSection from './sections/employer/EmployerFAQSection';
import EmployerFinalCTA from './sections/employer/EmployerFinalCTA';

export default function EmployerLandingPage() {
  return (
    <EmployerLandingLayout>
      <main>
        <EmployerHeroSection />
        <EmployerHowItWorksIntro />
        <EmployerStepMeetArika />
        <EmployerStepSmartPipeline />
        <EmployerStepOutreach />
        <EmployerStepGrowth />
        <EmployerShowcaseBand />
        <EmployerFAQSection />
        <EmployerFinalCTA />
      </main>
    </EmployerLandingLayout>
  );
}
