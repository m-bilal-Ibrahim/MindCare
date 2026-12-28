// ============================================================
// MindCare — Session (real backend auth)
// One session for the whole web app, backed by the JWT pair from
// POST /accounts/login/. The "role" claim in the access token decides
// which console the user may enter:
//   admin → admin console · psychologist → therapist console.
// Patients use the mobile app and NGOs have no web console yet, so
// those roles are signed straight back out with an explanation.
//
// The console guards are a UI convenience only — every API call is
// authorised server-side by the backend from the token itself.
// ============================================================

import React, { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import {
  PASSWORD_CHANGE_REQUIRED_EVENT,
  SESSION_ENDED_EVENT,
  login as loginRequest,
  loginWithGoogle,
  logoutRequest,
  refreshTokens,
} from '../services/api.service';
import { getMyProfile } from '../services/psychologist.service';
import {
  clearTokens,
  decodeClaims,
  emailInToken,
  getAccessToken,
  getRefreshToken,
  getMustChangePassword,
  getSessionEmail,
  isExpired,
  saveTokens,
  setMustChangePassword,
  type Role,
} from '../services/tokens';
import { ADMIN_ROUTES } from '../constants/adminConsole';
import { CONSOLE_ROUTES } from '../constants/therapistConsole';

export interface Session {
  userId: string;
  role: Role;
  email: string;
  /** Display name. The token has no name: a psychologist's comes from their profile, otherwise it is derived from the email. */
  name: string;
  initials: string;
  /** Signed in with a temporary password: must choose a new one before anything else. */
  mustChangePassword: boolean;
}

export type SignInResult = { ok: true; session: Session } | { ok: false; error: string };

interface AuthContextValue {
  session: Session | null;
  /** The last session expired or was revoked (not a deliberate sign-out). */
  sessionEnded: boolean;
  signIn: (email: string, password: string, opts?: { remember?: boolean }) => Promise<SignInResult>;
  /** With a Google ID token. Approved psychologists only. */
  signInWithGoogle: (credential: string, opts?: { remember?: boolean }) => Promise<SignInResult>;
  /** `idle` = signed out for inactivity (the session shows as ended). */
  signOut: (opts?: { idle?: boolean }) => void;
  /** After POST /accounts/password/change/: store the new token pair and clear the flag. */
  passwordChanged: (access: string, refresh: string) => void;
}

const AuthContext = createContext<AuthContextValue>({
  session: null,
  sessionEnded: false,
  signIn: async () => ({ ok: false, error: 'Not ready' }),
  signInWithGoogle: async () => ({ ok: false, error: 'Not ready' }),
  signOut: () => {},
  passwordChanged: () => {},
});

/** localStorage: "userId:time" of the last activity in any tab. */
export const IDLE_KEY = 'mc.activity';

export const useAuth = () => useContext(AuthContext);

const WEB_ROLES: Role[] = ['admin', 'psychologist'];

const ROLE_NOT_ON_WEB: Partial<Record<Role, string>> = {
  patient: 'Patient accounts use the MindCare mobile app. Download it from the Get started page and sign in there.',
  ngo: 'NGO accounts don’t have a web dashboard yet. Please contact the MindCare team.',
};

function nameFromEmail(email: string) {
  const local = email.split('@')[0] ?? '';
  const words = local.split(/[._-]+/).filter(Boolean);
  const name = words.map((w) => w[0].toUpperCase() + w.slice(1)).join(' ') || email;
  const initials = (words.length > 1 ? words[0][0] + words[1][0] : local.slice(0, 2)).toUpperCase();
  return { name, initials };
}

function initialsOf(fullName: string) {
  const words = fullName.replace(/^dr\.?\s+/i, '').split(/\s+/).filter(Boolean);
  return words.slice(0, 2).map((w) => w[0].toUpperCase()).join('');
}

/** Build the session from stored tokens, if the refresh token is still valid. */
function readSession(): Session | null {
  const refresh = getRefreshToken();
  if (!refresh || isExpired(refresh, 0)) return null;
  const claims = decodeClaims(getAccessToken()) ?? decodeClaims(refresh);
  if (!claims || !WEB_ROLES.includes(claims.role)) return null;
  const email = getSessionEmail() ?? '';
  return { userId: claims.userId, role: claims.role, email, ...nameFromEmail(email), mustChangePassword: getMustChangePassword() };
}

/** Where each role lands after signing in. */
export const homeForRole = (role: Role) => (role === 'admin' ? ADMIN_ROUTES.OVERVIEW : CONSOLE_ROUTES.TODAY);

export const AuthProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [session, setSession] = useState<Session | null>(readSession);

  const [sessionEnded, setSessionEnded] = useState(() => {
    const refresh = getRefreshToken();
    return !!refresh && isExpired(refresh, 0);
  });
  const sessionRef = useRef(session);
  sessionRef.current = session;

  // Notice the end of a session as it happens, also in a tab nobody is using.
  useEffect(() => {
    const onEnded = () => {
      if (!sessionRef.current) return; // already signed out
      clearTokens();
      setSessionEnded(true);
      setSession(null);
    };
    // Refreshing asks the backend; it reports an ended session through the event above.
    const check = () => {
      if (sessionRef.current && isExpired(getAccessToken())) refreshTokens();
    };
    const onVisible = () => document.visibilityState === 'visible' && check();
    // Signed in or out in another tab ("Keep me signed in" sessions are shared between tabs).
    const onStorage = (e: StorageEvent) => {
      if (e.storageArea !== window.localStorage) return;
      const next = readSession();
      const now = sessionRef.current;
      if (next?.userId === now?.userId && next?.mustChangePassword === now?.mustChangePassword) return;
      if (next) setSessionEnded(false);
      setSession(next);
    };
    check();
    const timer = window.setInterval(check, 60_000);
    window.addEventListener(SESSION_ENDED_EVENT, onEnded);
    window.addEventListener('storage', onStorage);
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener(SESSION_ENDED_EVENT, onEnded);
      window.removeEventListener('storage', onStorage);
      document.removeEventListener('visibilitychange', onVisible);
    };
  }, []);

  /** Keep the tokens of a successful sign-in, if this role may use the web. */
  const start = useCallback(
    (tokens: { access: string; refresh: string; must_change_password?: boolean }, email: string, remember: boolean, roles: Role[]): SignInResult => {
      const claims = decodeClaims(tokens.access);
      if (!claims) return { ok: false, error: 'Signed in, but the account role couldn’t be read. Please contact support.' };
      if (!roles.includes(claims.role)) {
        return { ok: false, error: ROLE_NOT_ON_WEB[claims.role] ?? 'This account can’t use the web dashboard this way.' };
      }

      localStorage.removeItem(IDLE_KEY);
      saveTokens(tokens.access, tokens.refresh, { remember: claims.role === 'admin' ? false : remember, email });
      setMustChangePassword(tokens.must_change_password === true);
      const next = readSession();
      if (!next) return { ok: false, error: 'Sign-in failed. Please try again.' };
      setSessionEnded(false);
      setSession(next);
      return { ok: true, session: next };
    },
    []
  );

  const signIn = useCallback<AuthContextValue['signIn']>(async (email, password, opts) => {
    const res = await loginRequest(email, password);
    if (!res.data) {
      // Shown as-is: wrong credentials, "pending admin approval", rate limit…
      // The backend gives one answer for a wrong password and an unknown email, on purpose.
      if (res.status === 401 && res.error?.startsWith('No active account')) {
        return { ok: false, error: 'Wrong password. Please try again. If it still doesn’t work, check that your email is right.' };
      }
      return { ok: false, error: res.error ?? 'Sign-in failed. Please try again.' };
    }

    return start(res.data, email, !!opts?.remember, WEB_ROLES);
  }, [start]);

  const signInWithGoogle = useCallback<AuthContextValue['signInWithGoogle']>(async (credential, opts) => {
    const res = await loginWithGoogle(credential);
    if (!res.data) {
      if (res.status === 404) return { ok: false, error: 'Google sign-in isn’t ready yet. Use your email and password.' };
      return { ok: false, error: res.error ?? 'Google sign-in failed. Please try again.' };
    }
    return start(res.data, emailInToken(credential), !!opts?.remember, ['psychologist']);
  }, [start]);

  // The backend refused a call because the password is still temporary.
  useEffect(() => {
    const onRequired = () => setSession(readSession());
    window.addEventListener(PASSWORD_CHANGE_REQUIRED_EVENT, onRequired);
    return () => window.removeEventListener(PASSWORD_CHANGE_REQUIRED_EVENT, onRequired);
  }, []);

  const [profile, setProfile] = useState<{ userId: string; name: string } | null>(null);
  const psychologistId = session?.role === 'psychologist' && !session.mustChangePassword ? session.userId : null;
  useEffect(() => {
    if (!psychologistId) return;
    getMyProfile().then((res) => {
      if (res.data?.full_name) setProfile({ userId: psychologistId, name: res.data.full_name });
    });
  }, [psychologistId]);
  const shown = session && profile?.userId === session.userId ? { ...session, name: profile.name, initials: initialsOf(profile.name) } : session;

  const passwordChanged = useCallback((access: string, refresh: string) => {
    saveTokens(access, refresh); // same store as the current session
    setMustChangePassword(false);
    setSession(readSession());
  }, []);

  const signOut = useCallback((opts?: { idle?: boolean }) => {
    logoutRequest().finally(clearTokens); // tell the backend, but never block the user
    localStorage.removeItem(IDLE_KEY);
    setSessionEnded(!!opts?.idle);
    setSession(null);
  }, []);

  return <AuthContext.Provider value={{ session: shown, sessionEnded, signIn, signInWithGoogle, signOut, passwordChanged }}>{children}</AuthContext.Provider>;
};
