"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

/** O simulador agora fica em Planejamento → Simular compra. */
export default function SimulatorRedirect() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/planejamento?aba=simulador");
  }, [router]);
  return null;
}
