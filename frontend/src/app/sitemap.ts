import type { MetadataRoute } from "next";

import { SITE_URL } from "@/lib/site";

const UPDATED = new Date("2026-11-29");

export default function sitemap(): MetadataRoute.Sitemap {
  return [
    { url: `${SITE_URL}/`, lastModified: UPDATED, changeFrequency: "monthly", priority: 1 },
    { url: `${SITE_URL}/cadastro`, lastModified: UPDATED, changeFrequency: "yearly", priority: 0.6 },
    { url: `${SITE_URL}/login`, lastModified: UPDATED, changeFrequency: "yearly", priority: 0.4 },
    { url: `${SITE_URL}/ajuda`, lastModified: UPDATED, changeFrequency: "monthly", priority: 0.7 },
    { url: `${SITE_URL}/privacidade`, lastModified: UPDATED, changeFrequency: "yearly", priority: 0.3 },
    { url: `${SITE_URL}/termos`, lastModified: UPDATED, changeFrequency: "yearly", priority: 0.3 },
  ];
}
