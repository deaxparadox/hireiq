import type { Metadata } from "next";
import { Figtree, Source_Serif_4, Manrope, DM_Sans, Playfair_Display } from "next/font/google";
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

const manrope = Manrope({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-manrope",
  weight: ["400", "500", "600", "700", "800"],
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
import { SettingsProvider } from "@/contexts/SettingsContext";
import { PostHogProvider } from "@/components/providers/PostHogProvider";
import { PostHogPageView } from "@/components/analytics/PostHogPageView";
import { AkiraFloatingVoiceButton } from "@/components/voice/AkiraFloatingVoiceButton";

export const metadata: Metadata = {
  title: "Trajectry",
  description: "AI-powered career discovery platform",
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
    <html lang="en" className={`${figtree.variable} ${sourceSerif.variable} ${manrope.variable} ${dmSans.variable} ${playfairDisplay.variable}`}>
      <body className="antialiased">
        <SettingsProvider>
          <PostHogProvider>
            <PostHogPageView />
            <ToastProvider>
              {children}
              <AkiraFloatingVoiceButton />
            </ToastProvider>
          </PostHogProvider>
        </SettingsProvider>
      </body>
    </html>
  );
}
