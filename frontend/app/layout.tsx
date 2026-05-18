import type { Metadata, Viewport } from "next";
import { Figtree, Source_Serif_4, DM_Sans, Playfair_Display } from "next/font/google";
import "./globals.css";
import { ToastProvider } from "@/components/ui/Toast";

const figtree = Figtree({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-figtree",
  weight: ["400", "500", "600", "700"],
});

const sourceSerif = Source_Serif_4({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-serif",
  weight: ["400", "600", "700"],
});

const dmSans = DM_Sans({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-dm-sans",
  weight: ["300", "400", "500", "600"],
});

const playfairDisplay = Playfair_Display({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-playfair",
  weight: ["400", "500", "600"],
  style: ["normal", "italic"],
});
import { AuthProvider } from "@/contexts/AuthContext";
import { SettingsProvider } from "@/contexts/SettingsContext";
import { PostHogProvider } from "@/components/providers/PostHogProvider";
import { SWRProvider } from "@/components/providers/SWRProvider";
import { PostHogPageView } from "@/components/analytics/PostHogPageView";
import { WebVitalsReporter } from "@/components/analytics/WebVitalsReporter";
import { AkiraFloatingVoiceGate } from "@/components/voice/AkiraFloatingVoiceGate";
import CookieConsentBanner from "@/components/custom-ui/CookieConsentBanner";
import SubscriptionRetryBridge from "@/components/custom-ui/SubscriptionRetryBridge";
import { RootErrorBoundary } from "@/components/custom-ui/RootErrorBoundary";

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  maximumScale: 5,
};

export const metadata: Metadata = {
  title: "Trajectry",
  description: "AI-powered career discovery platform",
  openGraph: {
    title: "Trajectry",
    description: "AI-powered career discovery platform",
    siteName: "Trajectry",
    type: "website",
  },
  twitter: {
    card: "summary",
    title: "Trajectry",
    description: "AI-powered career discovery platform",
  },
  icons: {
    icon: '/Tlogo2.png',
    shortcut: '/Tlogo2.png',
    apple: '/Tlogo2.png',
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`${figtree.variable} ${sourceSerif.variable} ${dmSans.variable} ${playfairDisplay.variable}`}>
      <body className="antialiased">
        <RootErrorBoundary>
          <AuthProvider>
            <SettingsProvider>
              <SWRProvider>
                <PostHogProvider>
                  <PostHogPageView />
                  <WebVitalsReporter />
                  <ToastProvider>
                    <SubscriptionRetryBridge />
                    {children}
                    <CookieConsentBanner />
                    <AkiraFloatingVoiceGate />
                  </ToastProvider>
                </PostHogProvider>
              </SWRProvider>
            </SettingsProvider>
          </AuthProvider>
        </RootErrorBoundary>
      </body>
    </html>
  );
}
