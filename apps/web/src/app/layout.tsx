import type { Metadata, Viewport } from "next";
import { THEME_SCRIPT } from "@/explorer/theme-script";
import { notoSans, sourceSerif } from "./fonts";
import { InlineScript } from "./InlineScript";
import "./globals.css";

export const metadata: Metadata = {
  // Link previews need full addresses. The picture is opengraph-image.png, beside this file; each
  // page's own title and description go with it.
  metadataBase: new URL("https://census-trail.vercel.app"),
  openGraph: { type: "website", siteName: "Census Trail", locale: "en_IN" },
  title: "Census Trail: India's population by district, 1901–2011",
  description:
    "An accuracy-first atlas of population through time. Census figures for every district of India from 1901 to 2011, each traceable to its source table.",
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#ffffff" },
    { media: "(prefers-color-scheme: dark)", color: "#1a1917" },
  ],
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${notoSans.variable} ${sourceSerif.variable} h-full antialiased`}
      suppressHydrationWarning
    >
      <body className="h-full">
        <InlineScript html={THEME_SCRIPT} />
        {children}
      </body>
    </html>
  );
}
