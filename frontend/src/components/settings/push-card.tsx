"use client";

import { useEffect, useState } from "react";

import { Alert, Button, Card, SecondaryButton } from "@/components/ui";
import { api } from "@/lib/api";

function toKey(base64: string) {
  const padded = (base64 + "=".repeat((4 - (base64.length % 4)) % 4)).replace(/-/g, "+").replace(/_/g, "/");
  const raw = atob(padded);
  return Uint8Array.from([...raw].map((c) => c.charCodeAt(0)));
}

type State = "loading" | "unsupported" | "denied" | "off" | "on";

/** Notificações neste aparelho (Web Push). No iPhone, só com o app instalado na tela de início. */
export function PushCard() {
  const [state, setState] = useState<State>("loading");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  useEffect(() => {
    (async () => {
      if (!("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) {
        setState("unsupported");
        return;
      }
      if (Notification.permission === "denied") {
        setState("denied");
        return;
      }
      const reg = await navigator.serviceWorker.getRegistration("/sw.js");
      const sub = await reg?.pushManager.getSubscription();
      setState(sub ? "on" : "off");
    })().catch(() => setState("unsupported"));
  }, []);

  async function enable() {
    setBusy(true);
    setMessage(null);
    try {
      const permission = await Notification.requestPermission();
      if (permission !== "granted") {
        setState(permission === "denied" ? "denied" : "off");
        return;
      }
      const reg = await navigator.serviceWorker.register("/sw.js");
      await navigator.serviceWorker.ready;
      const { public_key } = await api<{ public_key: string }>("/push/key");
      const sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: toKey(public_key) });
      const json = sub.toJSON();
      await api<void>("/push/subscribe", {
        method: "POST",
        json: { endpoint: json.endpoint, p256dh: json.keys?.p256dh, auth: json.keys?.auth },
      });
      setState("on");
      setMessage({ ok: true, text: "Pronto! Este aparelho vai receber os avisos." });
    } catch {
      setMessage({ ok: false, text: "Não foi possível ativar as notificações neste navegador." });
    } finally {
      setBusy(false);
    }
  }

  async function disable() {
    setBusy(true);
    setMessage(null);
    try {
      const reg = await navigator.serviceWorker.getRegistration("/sw.js");
      const sub = await reg?.pushManager.getSubscription();
      if (sub) {
        await api<void>("/push/unsubscribe", { method: "POST", json: { endpoint: sub.endpoint } });
        await sub.unsubscribe();
      }
      setState("off");
    } finally {
      setBusy(false);
    }
  }

  async function test() {
    setMessage(null);
    const { sent } = await api<{ sent: number }>("/push/test", { method: "POST" });
    setMessage(sent ? { ok: true, text: "Notificação de teste enviada." } : { ok: false, text: "Nenhum aparelho recebeu." });
  }

  return (
    <Card>
      <h2 className="text-base font-semibold">Notificações neste aparelho</h2>
      <p className="mt-0.5 text-sm text-zinc-500">
        Fatura fechando, orçamento passando de 80% e despesas novas nas suas divisões.
      </p>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        {state === "loading" && <span className="text-sm text-zinc-400">Verificando…</span>}
        {state === "unsupported" && (
          <p className="text-sm text-zinc-600">
            Este navegador não aceita notificações. No iPhone, adicione o Porquinho à tela de início (Compartilhar →
            Adicionar à Tela de Início) e abra por lá.
          </p>
        )}
        {state === "denied" && (
          <p className="text-sm text-zinc-600">
            As notificações estão bloqueadas para este site. Libere nas configurações do navegador e volte aqui.
          </p>
        )}
        {state === "off" && <Button loading={busy} onClick={enable}>Ativar notificações</Button>}
        {state === "on" && (
          <>
            <span className="text-sm font-medium text-emerald-700">✓ Ativadas</span>
            <SecondaryButton onClick={test}>Enviar teste</SecondaryButton>
            <SecondaryButton onClick={disable} disabled={busy}>Desativar</SecondaryButton>
          </>
        )}
      </div>
      {message && <div className="mt-3">{message.ok ? <p className="text-sm text-emerald-700">{message.text}</p> : <Alert>{message.text}</Alert>}</div>}
    </Card>
  );
}
