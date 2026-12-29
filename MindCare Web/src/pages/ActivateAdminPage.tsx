// ============================================================
// MindCare — Activate admin account (link from the invite email)
// /activate-admin#token=…  → POST /accounts/admin/activate/
// The token is one-use and lasts 48 hours. It is read once and removed from
// the address bar, and never stored.
// ============================================================

import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, CheckCircle2, Eye, EyeOff } from 'lucide-react';
import Logo from '../components/common/Logo';
import Button from '../components/common/Button';
import { TextField } from '../components/forms/Fields';
import { PASSWORD_MIN, passwordError } from '../components/forms/rules';
import AuthBand, { BandAccent } from '../components/motion/AuthBand';
import { WakingHint } from '../components/therapist/ApiStates';
import { ROUTES } from '../constants';
import { activateAdmin } from '../services/admin.service';
import { flattenFieldErrors } from '../services/api.service';
import { clearTokens } from '../services/tokens';
import { MAX_LENGTHS, validatePasswordConfirmation } from '../utils/validation';

const ActivateAdminPage: React.FC = () => {
  const [token] = useState(() => new URLSearchParams(window.location.hash.slice(1)).get('token') ?? '');
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [linkError, setLinkError] = useState(token ? null : 'Open the link from your invite email again. It is needed to set your password.');
  const [errors, setErrors] = useState<Partial<Record<'new_password' | 'confirm' | '_', string>>>({});

  useEffect(() => {
    if (window.location.hash) window.history.replaceState(window.history.state, '', window.location.pathname);
  }, []);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const found = {
      new_password: passwordError(password) ?? undefined,
      confirm: validatePasswordConfirmation(password, confirm) ?? undefined,
    };
    setErrors(found);
    if (found.new_password || found.confirm) return;
    setBusy(true);
    const res = await activateAdmin(token, password);
    setBusy(false);
    if (res.data) {
      clearTokens(); // whoever was signed in on this browser isn't the new admin
      return setDone(true);
    }
    const fe = flattenFieldErrors(res.errorBody);
    if (fe.token) return setLinkError(fe.token);
    setErrors({ new_password: fe.new_password, _: fe.new_password ? undefined : res.error ?? 'Something went wrong. Please try again.' });
  };

  return (
    <div className="min-h-screen bg-[#F5F0E8] flex flex-col px-4 sm:px-10 py-8">
      <div className="mb-10">
        <Logo />
      </div>
      <div className="max-w-lg mx-auto w-full flex-1 flex flex-col justify-center">
        <div className="bg-white rounded-3xl shadow-xl shadow-gray-900/5 border border-gray-100">
          <AuthBand as="h1" eyebrow="Admin invite" titleKey={done ? 'done' : 'activate'}>
            {done ? (
              <>
                You’re <BandAccent>in.</BandAccent>
              </>
            ) : (
              <>
                Welcome to <BandAccent>MindCare.</BandAccent>
              </>
            )}
          </AuthBand>
          <div className="p-6 sm:p-8">
            {done ? (
              <div className="text-center py-4">
                <CheckCircle2 size={52} className="inline-block text-emerald-500" aria-hidden="true" />
                <p role="status" className="mt-4 text-gray-700">
                  Your password is set. Sign in to open the admin console.
                </p>
                <Link to={ROUTES.THERAPIST_LOGIN} className="inline-block mt-6">
                  <Button variant="primary" size="md">
                    Go to sign in <ArrowRight size={14} aria-hidden="true" />
                  </Button>
                </Link>
              </div>
            ) : linkError ? (
              <div role="alert">
                <p className="font-bold text-gray-900 mb-1">This invite link can’t be used.</p>
                <p className="text-sm text-gray-600">{linkError}</p>
                <p className="text-sm text-gray-600 mt-3">
                  Links work once and expire after 48 hours. Ask the person who invited you to send a new one.
                </p>
              </div>
            ) : (
              <form onSubmit={submit} noValidate className="space-y-5">
                <p className="text-sm text-gray-500">You’ve been invited as an admin. Choose a password for your account.</p>
                {errors._ && (
                  <p role="alert" className="text-sm text-red-600 bg-red-50 border border-red-100 px-4 py-3 rounded-xl">
                    {errors._}
                  </p>
                )}
                <TextField
                  label="Password"
                  required
                  hint={`At least ${PASSWORD_MIN} characters, not only numbers.`}
                  type={show ? 'text' : 'password'}
                  value={password}
                  onValue={(v) => {
                    setPassword(v);
                    setErrors((p) => ({ ...p, new_password: undefined }));
                  }}
                  error={errors.new_password}
                  autoComplete="new-password"
                  maxLength={MAX_LENGTHS.password}
                />
                <TextField
                  label="Confirm password"
                  required
                  type={show ? 'text' : 'password'}
                  value={confirm}
                  onValue={(v) => {
                    setConfirm(v);
                    setErrors((p) => ({ ...p, confirm: undefined }));
                  }}
                  error={errors.confirm}
                  autoComplete="new-password"
                  maxLength={MAX_LENGTHS.password}
                />
                <button
                  type="button"
                  onClick={() => setShow((v) => !v)}
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-gray-500 hover:text-gray-900"
                >
                  {show ? <EyeOff size={14} /> : <Eye size={14} />} {show ? 'Hide' : 'Show'} passwords
                </button>
                <Button type="submit" variant="primary" size="lg" fullWidth loading={busy}>
                  Activate my account <ArrowRight size={16} aria-hidden="true" />
                </Button>
                <WakingHint active={busy} />
              </form>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default ActivateAdminPage;
