import type { Metadata } from 'next';
import AboutPage from '@/components/landing/AboutPage';

export const metadata: Metadata = {
  title: 'About Trajectry — AI-powered career discovery',
  description: 'Learn how Trajectry helps job seekers discover roles, target companies, and accelerate career moves with AI-powered guidance.',
  openGraph: {
    title: 'About Trajectry',
    description: 'Learn how Trajectry helps job seekers discover roles, target companies, and accelerate career moves with AI-powered guidance.',
    siteName: 'Trajectry',
    type: 'website',
  },
  twitter: {
    card: 'summary',
    title: 'About Trajectry',
    description: 'Learn how Trajectry helps job seekers discover roles, target companies, and accelerate career moves with AI-powered guidance.',
  },
};

export default function About() {
  return <AboutPage />;
}
