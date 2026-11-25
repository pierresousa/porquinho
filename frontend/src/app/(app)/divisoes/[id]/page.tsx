"use client";

import { useParams } from "next/navigation";

import { SplitDetailView } from "@/components/splits/split-detail";

export default function SplitPage() {
  const { id } = useParams<{ id: string }>();
  return <SplitDetailView id={id} />;
}
