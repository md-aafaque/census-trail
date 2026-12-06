import type { Metadata } from "next";
import { notoSans, sourceSerif } from "./fonts";
import "./globals.css";

export const metadata: Metadata = {
  title: "pop-map",
  description: "An accuracy-first atlas of population through time.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${notoSans.variable} ${sourceSerif.variable} h-full antialiased`}>
      <body className="flex min-h-full flex-col">{children}</body>
    </html>
  );
}
