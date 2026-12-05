/** Abre o widget oficial do Pluggy (carregado do CDN deles só quando a pessoa clica). */

const SCRIPT_URL = "https://cdn.pluggy.ai/pluggy-connect/v2.7.0/pluggy-connect.js";

interface PluggyConnectOptions {
  connectToken: string;
  includeSandbox?: boolean;
  updateItem?: string;
  onSuccess?: (data: { item: { id: string } }) => void;
  onError?: (error: { message?: string; data?: { item?: { id?: string } } }) => void;
  onClose?: () => void;
}

type PluggyConnectCtor = new (options: PluggyConnectOptions) => { init: () => Promise<void> };

declare global {
  interface Window {
    PluggyConnect?: PluggyConnectCtor;
  }
}

let loading: Promise<PluggyConnectCtor> | null = null;

function load(): Promise<PluggyConnectCtor> {
  if (window.PluggyConnect) return Promise.resolve(window.PluggyConnect);
  loading ??= new Promise<PluggyConnectCtor>((resolve, reject) => {
    const script = document.createElement("script");
    script.src = SCRIPT_URL;
    script.async = true;
    script.onload = () => (window.PluggyConnect ? resolve(window.PluggyConnect) : reject(new Error("widget")));
    script.onerror = () => {
      loading = null;
      reject(new Error("widget"));
    };
    document.head.appendChild(script);
  });
  return loading;
}

export async function openPluggyConnect(options: PluggyConnectOptions): Promise<void> {
  const PluggyConnect = await load();
  await new PluggyConnect(options).init();
}
