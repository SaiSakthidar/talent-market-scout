import type { Metadata, Viewport } from "next";
import { Hanken_Grotesk, Spline_Sans_Mono } from "next/font/google";
import "./globals.css";

const hanken = Hanken_Grotesk({ subsets: ["latin"], variable: "--font-hanken", display: "swap" });
const spline = Spline_Sans_Mono({ subsets: ["latin"], variable: "--font-spline", weight: ["400", "500"], display: "swap" });

export const metadata: Metadata = {
  title: "Talent Market Scout",
  description: "Turn a hiring request into an evidence-backed talent market brief: demand, pay, skills and hiring outlook.",
  icons: { icon: "/favicon.svg" },
};
export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: "#0e2740" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${hanken.variable} ${spline.variable}`} suppressHydrationWarning>
      <head>
        {/* Set the theme before first paint (saved choice, else the system setting) so there is no flash. */}
        <script dangerouslySetInnerHTML={{ __html: "(function(){try{var s=localStorage.getItem('scout-theme');var t=s==='light'||s==='dark'?s:(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light');document.documentElement.dataset.theme=t}catch(e){}})();" }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
