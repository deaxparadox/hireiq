'use client';

import { useReportWebVitals } from 'next/web-vitals';
import { trackWebVital } from '@/lib/analytics';

/**
 * Reports real-user Core Web Vitals after analytics consent is granted.
 * This component renders nothing and is mounted once from the root layout.
 */
export function WebVitalsReporter() {
  useReportWebVitals((metric) => {
    trackWebVital(metric);
  });

  return null;
}
