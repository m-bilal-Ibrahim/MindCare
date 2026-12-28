// ============================================================
// MindCare — Therapist Sign In Page ("Welcome back, therapist.")
// ============================================================

import React, { useState } from 'react';
import Panels from '../components/common/Panels';
import { Link, useNavigate } from 'react-router-dom';
import { Eye, EyeOff, ArrowRight } from 'lucide-react';
import Logo from '../components/common/Logo';
import Button from '../components/common/Button';
import { motion } from 'framer-motion';
import AuthBand, { BandAccent } from '../components/motion/AuthBand';
import { ROUTES } from '../constants';
import { validateEmail, validatePasswordForSignIn, MAX_LENGTHS } from '../utils/validation';
import { SessionEndedNotice } from '../components/console/SessionStatus';
import { useAuth, homeForRole, type SignInResult } from '../utils/auth';
import GoogleSignInButton from '../components/forms/GoogleSignInButton';
import type { TherapistLoginPayload } from '../types';

// Nothing about a therapist's own work is readable before they sign in.
const WAITING_ITEMS = [
  { title: 'Session notes', color: 'bg-rose-400' },
  { title: 'Care plan changes', color: 'bg-emerald-700' },
  { title: 'New patient requests', color: 'bg-amber-600' },
];

const TherapistLoginPage: React.FC = () => {
  const navigate = useNavigate();
  const { signIn, signInWithGoogle } = useAuth();
  const [form, setForm] = useState<TherapistLoginPayload>({
    identifier: '',
    password: '',
    keepSignedIn: false, // staying signed in must be a choice: the device may be shared
  });
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Render's free tier can take ~50s to wake up — say so instead of looking stuck.
  const [slow, setSlow] = useState(false);

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const { name, value, type, checked } = e.target;
    setForm((prev) => ({ ...prev, [name]: type === 'checkbox' ? checked : value }));
    setError(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;

    const email = form.identifier.trim().toLowerCase();
    const emailError = validateEmail(email);
    if (emailError) {
      setError(emailError);
      return;
    }
    // Length-only check — the backend owns the real credential check,
    // rate limiting (5/min) and lockout.
    const passwordError = validatePasswordForSignIn(form.password);
    if (passwordError) {
      setError(passwordError);
      return;
    }

    await enter(() => signIn(email, form.password, { remember: form.keepSignedIn }));
  };

  /** Runs a sign-in, then opens the dashboard or shows why not. */
  const enter = async (attempt: () => Promise<SignInResult>) => {
    if (loading) return;
    setLoading(true);
    setError(null);
    const slowTimer = window.setTimeout(() => setSlow(true), 6000);
    const result = await attempt();
    window.clearTimeout(slowTimer);
    setSlow(false);
    setLoading(false);

    if (result.ok) {
      navigate(homeForRole(result.session.role), { replace: true });
    } else {
      setError(result.error); // backend message as-is (e.g. "pending admin approval")
    }
  };

  return (
    <Panels gap={0} className="min-h-screen bg-[#F5F0E8] grid grid-cols-1 lg:grid-cols-2">
      {/* Left — form */}
      <div className="flex flex-col lg:min-h-dvh px-4 sm:px-10 py-8">
        <div className="flex items-center justify-between mb-10">
          <Logo />
          <Link to={ROUTES.HOME} className="text-sm text-gray-500 hover:text-gray-900 transition-colors">
            ← Back
          </Link>
        </div>

        <motion.div
          className="max-w-lg mx-auto w-full flex-1 flex flex-col justify-center"
          initial={{ opacity: 0, y: 30, scale: 0.97 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          transition={{ duration: 0.8, ease: [0.16, 1, 0.3, 1] }}
        >
          <div className="bg-white rounded-3xl shadow-xl shadow-gray-900/5 border border-gray-100">
          <AuthBand as="h1" eyebrow="Therapist · Sign in" titleKey="sign-in">
            Welcome back, <BandAccent>therapist.</BandAccent>
          </AuthBand>
          <div className="p-6 sm:p-8">
          <p className="text-gray-500 mb-8">Sign in with the email you applied with.</p>

          <SessionEndedNotice />
          <form onSubmit={handleSubmit} className="space-y-5" noValidate>
            <div>
              <label htmlFor="identifier" className="block text-xs font-semibold text-gray-700 mb-1.5">
                Email
              </label>
              <input
                id="identifier"
                name="identifier"
                type="email"
                inputMode="email"
                value={form.identifier}
                onChange={handleChange}
                placeholder="you@example.com"
                autoComplete="email"
                maxLength={MAX_LENGTHS.email}
                spellCheck={false}
                className="w-full px-4 py-3.5 text-sm border border-gray-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-gray-900 bg-white"
              />
            </div>

            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label htmlFor="password" className="text-xs font-semibold text-gray-700">
                  Password
                </label>
                <Link
                  to={ROUTES.FORGOT_PASSWORD}
                  state={{ email: form.identifier.trim() }}
                  className="text-xs text-gray-500 hover:text-gray-900 underline underline-offset-2"
                >
                  Forgot password?
                </Link>
              </div>
              <div className="relative">
                <input
                  id="password"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  value={form.password}
                  onChange={handleChange}
                  autoComplete="current-password"
                  maxLength={MAX_LENGTHS.password}
                  className="w-full px-4 py-3.5 pr-12 text-sm border border-gray-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-gray-900 bg-white"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  className="absolute right-3.5 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-700"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            {error && (
              <p role="alert" className="text-sm text-red-600 bg-red-50 border border-red-100 px-4 py-3 rounded-xl">
                {error}
              </p>
            )}

            <label className="flex items-center gap-2 text-sm text-gray-600 cursor-pointer">
              <input
                type="checkbox"
                name="keepSignedIn"
                checked={form.keepSignedIn}
                onChange={handleChange}
                className="w-4 h-4 rounded border-gray-300 accent-gray-900"
              />
              Keep me signed in on this device
            </label>
            {form.keepSignedIn && <p className="text-xs text-gray-500">Only on your own device. Anyone who opens MindCare here can see your patients.</p>}

            <Button type="submit" variant="primary" size="lg" fullWidth loading={loading}>
              Sign in <ArrowRight size={16} aria-hidden="true" />
            </Button>
            {slow && (
              <p className="text-xs text-gray-500 text-center -mt-2" aria-live="polite">
                Waking up the server, this can take up to a minute…
              </p>
            )}

            <div className="flex items-center gap-3 py-1">
              <span className="flex-1 h-px bg-gray-200" />
              <span className="text-xs text-gray-400">or</span>
              <span className="flex-1 h-px bg-gray-200" />
            </div>

            <GoogleSignInButton onCredential={(token) => enter(() => signInWithGoogle(token, { remember: form.keepSignedIn }))} />

            <div className="bg-[#EFE9DF] rounded-xl px-4 py-4 text-sm text-gray-600">
              <span className="font-semibold text-gray-900">New to MindCare?</span> If you&apos;re a
              licensed clinician,{' '}
              <Link to={ROUTES.THERAPIST_REGISTER} className="underline underline-offset-2 font-semibold text-gray-900">
                apply to practice with us
              </Link>
              . An admin checks your documents before you can sign in.
            </div>

            <p className="text-center text-xs text-gray-400 pt-2">
              Platform admin?{' '}
              <Link to="/admin/sign-in" className="underline underline-offset-2 text-gray-500 hover:text-gray-700">
                Sign in here
              </Link>
            </p>
          </form>
          </div>
          </div>
        </motion.div>
      </div>

      {/* Right — about panel */}
      <div data-fill className="hidden lg:block bg-gray-900">
      <div className="flex flex-col justify-center gap-12 min-h-dvh px-16 py-12 overflow-hidden">
        <div className="absolute -top-24 -right-24 w-96 h-96 bg-orange-600/20 rounded-full blur-3xl" aria-hidden="true" />

        <div className="relative">
          <p className="text-xs font-semibold tracking-widest text-orange-400 uppercase mb-8">Therapist console</p>
          <p className="text-3xl xl:text-4xl font-black text-white leading-tight mb-6">
            Your patients, sessions and notes in one place.
          </p>
          <p className="text-gray-400">For licensed clinicians approved by the MindCare team.</p>
        </div>

        <div className="relative">
          <p className="text-xs font-semibold tracking-widest text-orange-400 uppercase mb-4">
            Waiting for you
          </p>
          <div className="space-y-3">
            {WAITING_ITEMS.map((item) => (
              <div
                key={item.title}
                className="bg-gray-800/60 border border-gray-700/60 rounded-xl px-5 py-4 flex items-center justify-between"
              >
                <div className="flex items-center gap-4">
                  <span className={`w-3 h-3 rounded-full ${item.color}`} aria-hidden="true" />
                  <div>
                    <p className="text-white text-sm font-semibold">{item.title}</p>
                    <p className="text-xs text-gray-400">Sign in to see</p>
                  </div>
                </div>
                <ArrowRight size={16} className="text-gray-500" aria-hidden="true" />
              </div>
            ))}
          </div>
        </div>
      </div>
      </div>
    </Panels>
  );
};

export default TherapistLoginPage;