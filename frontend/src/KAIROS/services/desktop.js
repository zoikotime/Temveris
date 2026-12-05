const SESSION_KEY = "zt-chatbot-session";
const PREFS_KEY = "zt-chatbot-prefs";
const DRAFT_KEY = "zt-chatbot-draft";

export function getSessionStorageKey() {
  return SESSION_KEY;
}

export async function saveSession(session) {
  if (window.temverisDesktop?.session?.save) {
    await window.temverisDesktop.session.save(session);
  }
  localStorage.setItem(SESSION_KEY, JSON.stringify(session));
}

export async function loadSession() {
  if (window.temverisDesktop?.session?.get) {
    const session = await window.temverisDesktop.session.get();
    if (session) {
      localStorage.setItem(SESSION_KEY, JSON.stringify(session));
      return session;
    }
  }

  const raw = localStorage.getItem(SESSION_KEY);
  if (!raw) return null;

  const session = JSON.parse(raw);
  if (session?.expiresAt && new Date(session.expiresAt).getTime() <= Date.now()) {
    await clearSession();
    return null;
  }

  return session;
}

export async function clearSession() {
  if (window.temverisDesktop?.session?.clear) {
    await window.temverisDesktop.session.clear();
  }
  localStorage.removeItem(SESSION_KEY);
}

export function saveDraft(draft) {
  localStorage.setItem(DRAFT_KEY, JSON.stringify(draft));
}

export function loadDraft() {
  const raw = localStorage.getItem(DRAFT_KEY);
  return raw ? JSON.parse(raw) : null;
}

export function clearDraft() {
  localStorage.removeItem(DRAFT_KEY);
}

export function loadPrefs() {
  const raw = localStorage.getItem(PREFS_KEY);
  return raw ? JSON.parse(raw) : null;
}

export function savePrefs(prefs) {
  localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));
}
