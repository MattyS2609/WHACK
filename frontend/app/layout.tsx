import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Scoutly — Football recruitment intelligence",
  description: "A focused recruitment workspace for football clubs."
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
