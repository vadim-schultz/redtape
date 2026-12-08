/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_URL?: string;
  /** Which documents list the web reads; unset means `candidates`. */
  readonly VITE_DOCUMENTS_SOURCE?: "candidates" | "resolved";
  readonly VITE_SUPABASE_URL?: string;
  readonly VITE_SUPABASE_ANON_KEY?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}

interface Window {
  /** Injected by the Worker (`worker/runtimeEnv.ts`) from its own deploy-time bindings. */
  __RUNTIME_ENV__?: {
    VITE_SUPABASE_URL?: string;
    VITE_SUPABASE_ANON_KEY?: string;
  };
}
