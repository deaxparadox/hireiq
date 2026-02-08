import Navbar from '@/components/landing/Navbar';
import HeroSection from '@/components/landing/HeroSection';
import HowItWorksSection from '@/components/landing/HowItWorksSection';
import WhyBetterSection from '@/components/landing/WhyBetterSection';
import ProductPreviewSection from '@/components/landing/ProductPreviewSection';
import SocialProofSection from '@/components/landing/SocialProofSection';
import FinalCTASection from '@/components/landing/FinalCTASection';
import ScrollAnimationObserver from '@/components/landing/ScrollAnimationObserver';

// Landing page at root URL (/)
export default function Home() {
  return (
    <main className="bg-background">
      <ScrollAnimationObserver />
      <Navbar />
      <HeroSection />
      <HowItWorksSection />
      <WhyBetterSection />
      <ProductPreviewSection />
      <SocialProofSection />
      <FinalCTASection />
    </main>
  );
}
