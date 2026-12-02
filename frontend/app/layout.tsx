// app/layout.tsx
import type { Metadata, Viewport } from "next";
import { Marcellus, Spectral } from "next/font/google";
import { Providers } from "./providers";
import "./globals.css";

// Font variables feed the Tailwind theme (globals.css: --font-display / --font-body).
const marcellus = Marcellus({
  weight: "400",
  subsets: ["latin"],
  variable: "--font-marcellus",
  display: "swap",
});

const spectral = Spectral({
  weight: ["400", "500", "600"],
  style: ["normal", "italic"],
  subsets: ["latin"],
  variable: "--font-spectral",
  display: "swap",
});

export const metadata: Metadata = {
  title: "Elden Path",
  description: "A loremaster's guide to the Lands Between.",
};

// viewport-fit=cover lets the input bar pad itself above the iPhone home indicator
// (env(safe-area-inset-bottom)); the theme colour tints the mobile browser bar.
export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: "#0e0d0b",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className={`${marcellus.variable} ${spectral.variable}`}>
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
