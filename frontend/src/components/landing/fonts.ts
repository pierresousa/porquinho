import { Bricolage_Grotesque } from "next/font/google";

/** Tipografia de vitrine (landing e páginas legais). O app continua com a fonte do sistema. */
export const display = Bricolage_Grotesque({
  subsets: ["latin"],
  weight: ["500", "700", "800"],
  display: "swap",
  variable: "--font-bricolage",
});
