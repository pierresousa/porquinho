"use client";

import { useState, type FormEvent } from "react";

import { ApiError } from "@/lib/api";

/** Estado de envio de formulário: loading, erro e aviso de servidor lento. */
export function useSubmit(action: () => Promise<void>) {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [slow, setSlow] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    const timer = setTimeout(() => setSlow(true), 5000);
    try {
      await action();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Algo deu errado. Tente novamente.");
    } finally {
      clearTimeout(timer);
      setSlow(false);
      setSubmitting(false);
    }
  }

  return { submitting, error, slow, onSubmit };
}
