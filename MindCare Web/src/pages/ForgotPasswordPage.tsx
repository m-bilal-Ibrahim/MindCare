// ============================================================
// MindCare — Forgot password
// Step 1: email → POST /accounts/password/reset/ (always the same answer).
// Step 2: 6-digit code + new password → POST /accounts/password/reset/confirm/.
// Success signs out every session, so stored tokens are cleared.
// ============================================================

import React, { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import { ArrowRight, CheckCircle2, Eye, EyeOff } from 'lucide-react';
import Logo from '../components/common/Logo';
import Button from '../components/common/Button';
import { TextField } from '../components/forms/Fields';
import { PASSWORD_MIN, passwordError } from '../components/forms/rules';
import AuthBand, { BandAccent } from '../components/motion/AuthBand';
import { WakingHint } from '../components/therapist/ApiStates';
import { ROUTES } from '../constants';
import { confirmPasswordReset, flattenFieldErrors, requestPasswordReset } from '../services/api.service';
import { clearTokens } from '../services/tokens';
import { MAX_LENGTHS, validateEmail, validatePasswordConfirmation } from '../utils/validation';

type Step = 'email' | 'code' | 'done';
type Errors = Partial<Record<'email' | 'code' | 'new_password' | 'confirm' | '_', string>>;

const slide = {
  initial: { opacity: 0, x: 40 },
  animate: { opacity: 1, x: 0, transition: { duration: 0.45, ease: [0.16, 1, 0.3, 1] as const } },
  exit: { opacity: 0, x: -40, transition: { duration: 0.2 } },
};

const ForgotPasswordPage: React.FC = () => {
  // Email typed on the sign-in page, passed in navigation state (kept out of the URL).
  const typed = (useLocation().state as { email?: string } | null)?.email ?? '';
  const [step, setStep] = useState<Step>('email');
  const [email, setEmail] = useState(typed);
  const [code, setCode] = useState('');
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [errors, setErrors] = useState<Errors>({});
  const [resendIn, setResendIn] = useState(0);

  useEffect(() => {
    if (resendIn <= 0) return;
    const t = setTimeout(() => setResendIn((n) => n - 1), 1000);
    return () => clearTimeout(t);
  }, [resendIn]);

  const cleanEmail = email.trim().toLowerCase();

  const sendCode = async (e?: React.FormEvent) => {
    e?.preventDefault();
    const emailError = validateEmail(cleanEmail);
    if (emailError) return setErrors({ email: emailError });
    setBusy(true);
    setErrors({});
    const res = await requestPasswordReset(cleanEmail);
    setBusy(false);
    if (!res.data) {
      const fe = flattenFieldErrors(res.errorBody);
      return setErrors({ email: fe.email, _: fe.email ? undefined : res.error ?? 'Something went wrong. Please try again.' });
    }
    setNotice(res.data.detail);
    setResendIn(60);
    setStep('code');
  };

  const resetPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    const found: Errors = {
      code: /^\d{6}$/.test(code) ? undefined : 'Enter the 6-digit code from the email.',
      new_password: passwordError(password) ?? undefined,
      confirm: validatePasswordConfirmation(password, confirm) ?? undefined,
    };
    if (Object.values(found).some(Boolean)) return setErrors(found);
    setBusy(true);
    setErrors({});
    const res = await confirmPasswordReset(cleanEmail, code, password);
    setBusy(false);
    if (!res.data) {
      const fe = flattenFieldErrors(res.errorBody);
      // The email field isn't on this step, so its error goes on top.
      return setErrors({
        code: fe.code,
        new_password: fe.new_password,
        _: fe.code || fe.new_password ? undefined : fe.email ?? res.error ?? 'Something went wrong. Please try again.',
      });
    }
    clearTokens(); // the backend signed every session out
    setNotice(res.data.detail);
    setStep('done');
  };

  const title =
    step === 'done' ? (
      <>
        All <BandAccent>set.</BandAccent>
      </>
    ) : (
      <>
        Reset your <BandAccent>password.</BandAccent>
      </>
    );

  return (
    <div className="min-h-screen bg-[#F5F0E8] flex flex-col px-4 sm:px-10 py-8">
      <div className="flex items-center justify-between mb-10">
        <Logo />
        <Link to={ROUTES.THERAPIST_LOGIN} className="text-sm text-gray-500 hover:text-gray-900 transition-colors">
          ← Back to sign in
        </Link>
      </div>

      <motion.div
        className="max-w-lg mx-auto w-full flex-1 flex flex-col justify-center"
        initial={{ opacity: 0, y: 30, scale: 0.97 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.8, ease: [0.16, 1, 0.3, 1] }}
      >
        <div className="bg-white rounded-3xl shadow-xl shadow-gray-900/5 border border-gray-100">
          <AuthBand as="h1" eyebrow="Forgot password" titleKey={step === 'done' ? 'done' : 'reset'}>
            {title}
          </AuthBand>

          <div className="p-6 sm:p-8 overflow-hidden">
            {errors._ && (
              <p role="alert" className="mb-5 text-sm text-red-600 bg-red-50 border border-red-100 px-4 py-3 rounded-xl">
                {errors._}
              </p>
            )}

            <AnimatePresence mode="wait" initial={false}>
              {step === 'email' && (
                <motion.form key="email" {...slide} onSubmit={sendCode} noValidate className="space-y-5">
                  <p className="text-sm text-gray-500">Enter the email you sign in with. We'll send you a 6-digit code.</p>
                  <TextField
                    label="Email"
                    required
                    type="email"
                    inputMode="email"
                    value={email}
                    onValue={(v) => {
                      setEmail(v);
                      setErrors({});
                    }}
                    error={errors.email}
                    autoComplete="email"
                    maxLength={MAX_LENGTHS.email}
                  />
                  <Button type="submit" variant="primary" size="lg" fullWidth loading={busy}>
                    Send code <ArrowRight size={16} aria-hidden="true" />
                  </Button>
                  <WakingHint active={busy} />
                </motion.form>
              )}

              {step === 'code' && (
                <motion.form key="code" {...slide} onSubmit={resetPassword} noValidate className="space-y-5">
                  {notice && <p className="text-sm text-gray-600 bg-orange-50/70 border border-orange-100 rounded-xl px-4 py-3">{notice}</p>}
                  <div>
                    <label htmlFor="reset-code" className="block text-xs font-bold tracking-wide uppercase text-gray-700 mb-2">
                      6-digit code
                    </label>
                    <input
                      id="reset-code"
                      value={code}
                      onChange={(ev) => {
                        setCode(ev.target.value.replace(/\D/g, '').slice(0, 6));
                        setErrors((p) => ({ ...p, code: undefined }));
                      }}
                      inputMode="numeric"
                      autoComplete="one-time-code"
                      maxLength={6}
                      placeholder="••••••"
                      aria-invalid={!!errors.code}
                      aria-describedby={errors.code ? 'reset-code-error' : undefined}
                      className="w-full max-w-[15rem] rounded-xl border border-gray-200 bg-white px-4 py-3 text-center text-2xl font-black tracking-[0.5em] text-gray-900 focus:outline-none focus:ring-2 focus:ring-orange-400"
                    />
                    {errors.code && (
                      <p id="reset-code-error" role="alert" className="mt-2 text-xs font-semibold text-red-600">
                        {errors.code}
                      </p>
                    )}
                    <div className="mt-2 flex flex-wrap gap-4 text-xs font-semibold">
                      <button
                        type="button"
                        onClick={() => sendCode()}
                        disabled={resendIn > 0 || busy} title={(resendIn > 0 || busy) ? resendIn > 0 ? `You can resend in ${resendIn}s` : 'Please wait…' : undefined}
                        className="text-gray-700 underline underline-offset-2 disabled:text-gray-400 disabled:no-underline"
                      >
                        {resendIn > 0 ? `Send a new code in ${resendIn}s` : 'Send a new code'}
                      </button>
                      <button type="button" onClick={() => setStep('email')} className="text-gray-500 hover:text-gray-900">
                        Use a different email
                      </button>
                    </div>
                  </div>
                  <div>
                    <TextField
                      hint={`At least ${PASSWORD_MIN} characters, not only numbers.`}
                      label="New password"
                      required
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
                  </div>
                  <TextField
                    label="Confirm new password"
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
                    Reset password <ArrowRight size={16} aria-hidden="true" />
                  </Button>
                  <WakingHint active={busy} />
                </motion.form>
              )}

              {step === 'done' && (
                <motion.div key="done" {...slide} className="text-center py-4">
                  <motion.div
                    initial={{ scale: 0, rotate: -30 }}
                    animate={{ scale: 1, rotate: 0 }}
                    transition={{ type: 'spring', stiffness: 260, damping: 14, delay: 0.15 }}
                    className="inline-block"
                  >
                    <CheckCircle2 size={52} className="text-emerald-500" aria-hidden="true" />
                  </motion.div>
                  <p className="mt-4 text-gray-700">{notice}</p>
                  <Link to={ROUTES.THERAPIST_LOGIN} className="inline-block mt-6">
                    <Button variant="primary" size="md">
                      Go to sign in <ArrowRight size={14} aria-hidden="true" />
                    </Button>
                  </Link>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </div>
      </motion.div>
    </div>
  );
};

export default ForgotPasswordPage;
