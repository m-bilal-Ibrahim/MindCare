// ============================================================
// MindCare — "Sign in with Google" (Google Identity Services)
// Google draws the button and hands back an ID token. The backend verifies it and
// decides who may enter: docs/google-sign-in-api-contract.md.
// Without VITE_GOOGLE_CLIENT_ID the button stays off.
// ============================================================

import React, { useEffect, useRef, useState } from 'react';
import Button from '../common/Button';

interface GoogleId {
  initialize: (config: { client_id: string; callback: (response: { credential: string }) => void }) => void;
  renderButton: (parent: HTMLElement, options: Record<string, string | number>) => void;
}
declare global {
  interface Window {
    google?: { accounts: { id: GoogleId } };
  }
}

const CLIENT_ID: string | undefined = import.meta.env.VITE_GOOGLE_CLIENT_ID;
const SCRIPT = 'https://accounts.google.com/gsi/client';

let loading: Promise<GoogleId> | null = null;
const loadGoogle = () =>
  (loading ??= new Promise<GoogleId>((resolve, reject) => {
    const script = document.createElement('script');
    script.src = SCRIPT;
    script.async = true;
    script.onload = () => (window.google ? resolve(window.google.accounts.id) : reject(new Error('Google did not load')));
    script.onerror = () => reject(new Error('Google did not load'));
    document.head.append(script);
  }).catch((e) => {
    loading = null; // let a later visit try again
    throw e;
  }));

const GoogleSignInButton: React.FC<{ onCredential: (idToken: string) => void }> = ({ onCredential }) => {
  const box = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState(false);
  const latest = useRef(onCredential);
  latest.current = onCredential;

  useEffect(() => {
    if (!CLIENT_ID) return;
    let alive = true;
    loadGoogle().then(
      (id) => {
        if (!alive || !box.current) return;
        id.initialize({ client_id: CLIENT_ID, callback: (r) => latest.current(r.credential) });
        // Google allows at most 400 px.
        id.renderButton(box.current, { theme: 'outline', size: 'large', shape: 'pill', text: 'signin_with', width: Math.min(400, box.current.clientWidth) });
      },
      () => alive && setFailed(true)
    );
    return () => {
      alive = false;
    };
  }, []);

  if (!CLIENT_ID)
    return (
      <Button type="button" variant="secondary" size="md" fullWidth disabled title="Not available yet">
        Google
      </Button>
    );
  if (failed) return <p className="text-sm text-gray-500 text-center">Google sign-in couldn’t load. Use your email and password.</p>;
  return <div ref={box} className="flex justify-center min-h-11" />;
};

export default GoogleSignInButton;
