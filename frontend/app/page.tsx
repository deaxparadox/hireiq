import Navbar from '@/components/landing/Navbar';
import HeroSection from '@/components/landing/HeroSection';
import HowItWorksSection from '@/components/landing/HowItWorksSection';
import WhyBetterSection from '@/components/landing/WhyBetterSection';
import ProductPreviewSection from '@/components/landing/ProductPreviewSection';
import CtaBanner from '@/components/landing/CtaBanner';
import SocialProofSection from '@/components/landing/SocialProofSection';
import PricingSection from '@/components/landing/PricingSection';
import FinalCTASection from '@/components/landing/FinalCTASection';

// Landing page at root URL (/)
export default function Home() {
  return (
    <main className="bg-background">
      <Navbar />
      <HeroSection />
      <HowItWorksSection />
      <WhyBetterSection />
      <ProductPreviewSection />
      <CtaBanner />
      <SocialProofSection />
      <PricingSection />
      <FinalCTASection />
    </main>
  );
}
