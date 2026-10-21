import "@/styles/globals.css";
import "@/styles/index.css";
import "@/styles/checkout.css";

import type { AppProps } from "next/app";
import { Archivo, Caprasimo } from "next/font/google";

const caprasimo = Caprasimo({
  subsets: ["latin"],
  weight: "400",
  variable: "--font-caprasimo",
  display: "swap",
});

const archivo = Archivo({
  subsets: ["latin"],
  variable: "--font-archivo",
  display: "swap",
});

export default function App({ Component, pageProps }: AppProps) {
  return (
    <div
      className={`app-root ${caprasimo.variable} ${archivo.variable}`}
    >
      <Component {...pageProps} />
    </div>
  );
}
