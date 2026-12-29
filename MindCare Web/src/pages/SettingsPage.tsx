// ============================================================
// MindCare — Admin Console: Settings (A09)
// The backend has no platform-settings endpoints, so every tab
// keeps its layout and says "Not available yet". The one real
// part is the admin accounts list (super-admins only).
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import Panels from '../components/common/Panels';
import { Link } from 'react-router-dom';
import { Plus } from 'lucide-react';
import AdminLayout from '../components/admin/AdminLayout';
import Avatar from '../components/common/Avatar';
import NotAvailable from '../components/common/NotAvailable';
import { ErrorPanel, LoadingPanel, relativeTime } from '../components/therapist/ApiStates';
import { SkeletonTable } from '../components/common/Skeleton';
import { ADMIN_ROUTES } from '../constants/adminConsole';
import { listAdmins, NOT_SUPER_ADMIN, type AdminAccount } from '../services/admin.service';

const SETTINGS_TABS = [
  { key: 'general', label: 'General' },
  { key: 'brand', label: 'Brand & content' },
  { key: 'roles', label: 'Roles & permissions' },
  { key: 'integrations', label: 'Integrations' },
  { key: 'pricing', label: 'Pricing & plans' },
  { key: 'privacy', label: 'Privacy & data' },
  { key: 'notifications', label: 'Notifications' },
  { key: 'flags', label: 'Feature flags' },
  { key: 'danger', label: 'Danger zone' },
] as const;
type SettingsTabKey = (typeof SETTINGS_TABS)[number]['key'];

const DANGER_ACTIONS = [
  { title: 'Put platform in maintenance mode', description: 'Disables new sessions, locks billing, shows a banner to all users. Reversible.', buttonLabel: 'Enable maintenance', tone: 'warning' },
  { title: 'Pause new signups', description: 'Existing users unaffected. Useful when scaling support.', buttonLabel: 'Pause signups', tone: 'warning' },
  { title: 'Force-rotate all admin sessions', description: 'Signs out every admin · re-prompts 2FA. Use after a suspected breach.', buttonLabel: 'Rotate now', tone: 'warning' },
  { title: 'Export full audit log', description: 'Generates a signed archive of every admin action, ever. Large file.', buttonLabel: 'Generate export', tone: 'warning' },
  { title: 'Delete a user · GDPR right-to-erase', description: 'Removes all PII while keeping anonymised clinical aggregates. Cannot be reversed.', buttonLabel: 'Open delete tool', tone: 'critical' },
  { title: 'Decommission entire instance', description: 'Wipes production. Requires written approval from 3 owners and the board.', buttonLabel: 'Begin decommission', tone: 'critical' },
];


const card = 'bg-white rounded-2xl shadow-sm border border-gray-100 p-6';
const eyebrow = 'text-xs font-semibold tracking-widest text-gray-500 uppercase';
const off = 'disabled:opacity-40 disabled:cursor-not-allowed';
const primaryBtn = `inline-flex items-center gap-2 bg-gray-900 text-white text-sm font-semibold px-4 py-2.5 rounded-xl ${off}`;
const secondaryBtn = `border border-gray-200 bg-white text-gray-700 text-sm font-semibold px-4 py-2 rounded-xl ${off}`;
const fieldClass = `w-full px-4 py-3 text-sm border border-gray-200 rounded-xl bg-white ${off}`;

const EmptyRow: React.FC<{ cols: number }> = ({ cols }) => (
  <tr>
    <td colSpan={cols}>
      <NotAvailable />
    </td>
  </tr>
);

const Head: React.FC<{ columns: string[] }> = ({ columns }) => (
  <thead>
    <tr className="text-left text-xs font-semibold tracking-widest text-gray-500 uppercase border-b border-gray-100">
      {columns.map((c) => (
        <th key={c} className="py-3 pr-3">
          {c}
        </th>
      ))}
    </tr>
  </thead>
);

const initialsOf = (name: string) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join('') || '?';

/** Roles and admin accounts from GET /accounts/admin/admins/ (super-admins only). */
const RolesTab: React.FC = () => {
  const [admins, setAdmins] = useState<AdminAccount[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [forbidden, setForbidden] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    const res = await listAdmins();
    if (res.data) setAdmins(res.data);
    else if (res.status === 403) setForbidden(true);
    else setError(res.error ?? 'Couldn’t load admin accounts.');
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const countOf = (isSuper: boolean) => (admins ? admins.filter((a) => a.is_super_admin === isSuper).length : '—');

  return (
    <>
      <div className={card}>
        <div className="flex items-center justify-between mb-1">
          <p className={eyebrow}>Roles</p>
          <button type="button" disabled title="Not available yet" className={primaryBtn}>
            <Plus size={14} aria-hidden="true" /> New role
          </button>
        </div>
        <h2 className="text-2xl font-black text-gray-900 mb-5">Who can do what</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <Head columns={['Role', 'Users', 'Verify', 'Refund', 'Moderate', 'Unmask PII', 'Settings', 'Audit']} />
            <tbody className="divide-y divide-gray-100">
              {[
                { role: 'Super-admin', users: countOf(true) },
                { role: 'Admin', users: countOf(false) },
              ].map((r) => (
                <tr key={r.role}>
                  <td className="py-3.5 font-bold text-gray-900">{r.role}</td>
                  <td className="py-3.5 text-gray-700">{r.users}</td>
                  {Array.from({ length: 6 }, (_, i) => (
                    <td key={i} className="py-3.5 text-gray-300" title="Not available yet">
                      —
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-xs text-gray-400 mt-3">Per-role permissions: Not available yet.</p>
      </div>

      <div className={card}>
        <div className="flex items-center justify-between mb-1">
          <p className={eyebrow}>Admin users</p>
          {admins ? (
            <Link to={ADMIN_ROUTES.ADMINS} className={primaryBtn}>
              Invite admin
            </Link>
          ) : (
            <button type="button" disabled title={forbidden ? NOT_SUPER_ADMIN : 'Invite admin'} className={primaryBtn}>
              Invite admin
            </button>
          )}
        </div>
        <h3 className="text-xl font-black text-gray-900 mb-5">
          {admins ? `${admins.length} admins · ${admins.filter((a) => a.is_active).length} active accounts` : 'Admin accounts'}
        </h3>

        {forbidden ? (
          <p className="text-sm text-gray-500">{NOT_SUPER_ADMIN}</p>
        ) : error ? (
          <ErrorPanel message={error} onRetry={load} />
        ) : !admins ? (
          <LoadingPanel label="Loading admins…">
            <SkeletonTable cols={5} rows={4} avatar bare />
          </LoadingPanel>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <Head columns={['Name', 'Role', 'Last sign-in', '2FA', 'Status']} />
              <tbody className="divide-y divide-gray-100">
                {admins.map((a) => (
                  <tr key={a.id}>
                    <td className="py-3.5">
                      <div className="flex items-center gap-3">
                        <Avatar initials={initialsOf(a.full_name)} color="bg-gray-700" size="sm" />
                        <div>
                          <p className="font-bold text-gray-900">{a.full_name}</p>
                          <p className="text-xs text-gray-500">{a.email}</p>
                        </div>
                      </div>
                    </td>
                    <td className="py-3.5">
                      <span className="text-xs font-semibold border border-gray-200 px-2.5 py-1 rounded-full text-gray-700">
                        {a.is_super_admin ? 'Super-admin' : 'Admin'}
                      </span>
                    </td>
                    <td className="py-3.5 text-gray-700">{a.last_login ? relativeTime(a.last_login) : 'Never'}</td>
                    <td className="py-3.5 text-gray-300" title="Not available yet">
                      —
                    </td>
                    <td className="py-3.5">
                      <span
                        className={`text-xs font-semibold px-2.5 py-1 rounded-full ${a.is_active ? 'bg-emerald-100 text-emerald-700' : 'bg-gray-100 text-gray-500'}`}
                      >
                        ● {a.is_active ? 'Active' : 'Inactive'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  );
};

/** A setting with no backend: the value is unknown, so the knob sits in the middle and can't move. */
const Toggle: React.FC<{ label: string }> = ({ label }) => (
  <button
    type="button"
    role="switch"
    aria-checked="mixed"
    aria-label={label}
    disabled
    title="Not available yet"
    className="relative w-11 h-6 rounded-full bg-gray-200 shrink-0 opacity-70 cursor-not-allowed"
  >
    <span className="absolute top-0.5 w-5 h-5 rounded-full bg-white shadow translate-x-[12px] left-0" />
  </button>
);

const SettingsPage: React.FC = () => {
  const [activeTab, setActiveTab] = useState<SettingsTabKey>('general');

  return (
    <AdminLayout
      breadcrumb={['Platform', 'Settings', SETTINGS_TABS.find((t) => t.key === activeTab)?.label ?? '']}
      headerAction={
        <div className="flex items-center gap-2 shrink-0">
          <span className="text-xs text-gray-500 border border-gray-200 bg-white px-3 py-2 rounded-xl">
            Last change · Not available yet
          </span>
          <button type="button" disabled title="Not available yet" className={secondaryBtn}>
            Audit log
          </button>
        </div>
      }
    >
      <h1 className="text-5xl font-black text-gray-900 mb-2">
        Platform <span className="italic font-serif font-normal">settings.</span>
      </h1>
      <p className="text-gray-500 mb-4 max-w-5xl">The knobs that affect every user, every therapist, every session.</p>

      <Panels className="grid grid-cols-1 xl:grid-cols-[240px_1fr] gap-6">
        {/* Tab rail */}
        <nav className="space-y-1">
          {SETTINGS_TABS.map((tab) => (
            <button
              key={tab.key}
              type="button"
              onClick={() => setActiveTab(tab.key)}
              className={`w-full text-left px-4 py-3 rounded-xl text-sm font-semibold transition-colors ${
                activeTab === tab.key ? 'bg-white shadow-sm border border-gray-100 text-gray-900' : 'text-gray-500 hover:text-gray-800'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </nav>

        {/* Panel */}
        <div className="space-y-6">
          {/* ——— General ——— */}
          {activeTab === 'general' && (
            <div className={card}>
              <div className="flex items-center justify-between mb-1">
                <p className={eyebrow}>General</p>
                <button type="button" disabled title="Not available yet" className={primaryBtn}>
                  Save changes
                </button>
              </div>
              <h2 className="text-2xl font-black text-gray-900 mb-6">The basics</h2>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
                <div>
                  <label className="block text-xs font-semibold tracking-widest text-gray-500 uppercase mb-2">Platform name</label>
                  <input aria-label="Platform name" placeholder="Not available yet" disabled title="Not available yet" className={fieldClass} />
                </div>
                <div>
                  <label className="block text-xs font-semibold tracking-widest text-gray-500 uppercase mb-2">Support email</label>
                  <input aria-label="Support email" placeholder="Not available yet" disabled title="Not available yet" className={fieldClass} />
                </div>
                <div>
                  <label className="block text-xs font-semibold tracking-widest text-gray-500 uppercase mb-2">Default region</label>
                  <input aria-label="Default region" placeholder="Not available yet" disabled title="Not available yet" className={fieldClass} />
                </div>
                <div>
                  <label className="block text-xs font-semibold tracking-widest text-gray-500 uppercase mb-2">Default language</label>
                  <input aria-label="Default language" placeholder="Not available yet" disabled title="Not available yet" className={fieldClass} />
                </div>
                <div>
                  <label className="block text-xs font-semibold tracking-widest text-gray-500 uppercase mb-2">Currency</label>
                  <input aria-label="Currency" placeholder="Not available yet" disabled title="Not available yet" className={fieldClass} />
                </div>
                <div>
                  <label className="block text-xs font-semibold tracking-widest text-gray-500 uppercase mb-2">Tax ID</label>
                  <input aria-label="Tax ID" placeholder="Not available yet" disabled title="Not available yet" className={fieldClass} />
                </div>
              </div>
            </div>
          )}

          {/* ——— Brand & content ——— */}
          {activeTab === 'brand' && (
            <>
              <div className={card}>
                <div className="flex items-center justify-between mb-1">
                  <p className={eyebrow}>Brand identity</p>
                  <button type="button" disabled title="Not available yet" className={primaryBtn}>
                    Save changes
                  </button>
                </div>
                <h2 className="text-2xl font-black text-gray-900 mb-6">The visible bits</h2>

                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
                  <div className="space-y-4">
                    <div>
                      <p className={`${eyebrow} mb-2`}>Wordmark</p>
                      <div className="border-2 border-dashed border-gray-200 rounded-xl p-8 text-center">
                        <p className="text-3xl font-black text-gray-900 mb-3">
                          MindCare<span className="text-orange-500">.</span>
                        </p>
                        <button type="button" disabled title="Not available yet" className={secondaryBtn}>
                          Replace
                        </button>
                      </div>
                    </div>
                    <div>
                      <p className={`${eyebrow} mb-2`}>App icon</p>
                      <div className="border border-gray-200 rounded-xl p-4 flex items-center gap-4">
                        <span className="w-14 h-14 rounded-2xl bg-gray-900 text-white flex items-center justify-center text-xl font-black shrink-0">
                          M.
                        </span>
                        <p className="flex-1 text-sm text-gray-500">Not available yet</p>
                        <button type="button" disabled title="Not available yet" className={secondaryBtn}>
                          Replace
                        </button>
                      </div>
                    </div>
                  </div>

                  <div>
                    <p className={`${eyebrow} mb-2`}>Palette · locked to design system</p>
                    <div className="border border-gray-200 rounded-xl mb-4">
                      <NotAvailable />
                    </div>
                    <p className={`${eyebrow} mb-2`}>Typography</p>
                    <div className="border border-gray-200 rounded-xl">
                      <NotAvailable />
                    </div>
                  </div>
                </div>
              </div>

              <div className={card}>
                <p className={`${eyebrow} mb-1`}>Voice & microcopy</p>
                <h3 className="text-xl font-black text-gray-900 mb-4">What MindCare sounds like</h3>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  {['Empty inbox', 'Welcome (client)', 'SOS confirm', 'Subscription end'].map((label) => (
                    <div key={label} className="border border-gray-100 rounded-xl p-4">
                      <p className={`${eyebrow} mb-2`}>{label}</p>
                      <p className="text-sm text-gray-500 bg-[#F5F0E8] rounded-lg px-3 py-2.5">Not available yet</p>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}

          {/* ——— Roles & permissions ——— */}
          {activeTab === 'roles' && <RolesTab />}

          {/* ——— Integrations ——— */}
          {activeTab === 'integrations' && (
            <div className={card}>
              <div className="flex items-center justify-between mb-1">
                <p className={eyebrow}>Connected services</p>
                <div className="flex gap-1">
                  <span className="text-xs font-semibold px-3 py-1.5 rounded-full bg-gray-900 text-white">All · —</span>
                  <span className="text-xs font-semibold px-3 py-1.5 rounded-full bg-gray-100 text-gray-600">Connected · —</span>
                  <span className="text-xs font-semibold px-3 py-1.5 rounded-full bg-gray-100 text-gray-600">Not connected · —</span>
                </div>
              </div>
              <h2 className="text-2xl font-black text-gray-900 mb-6">The other systems we plug into</h2>
              <NotAvailable />
            </div>
          )}

          {/* ——— Pricing & plans ——— */}
          {activeTab === 'pricing' && (
            <>
              <div className={card}>
                <div className="flex items-center justify-between mb-1">
                  <p className={eyebrow}>Client plans</p>
                  <button type="button" disabled title="Not available yet" className={primaryBtn}>
                    Save & publish
                  </button>
                </div>
                <h2 className="text-2xl font-black text-gray-900 mb-6">What people pay</h2>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  {['Monthly', 'Yearly'].map((label) => (
                    <div key={label} className="border border-gray-100 rounded-xl p-5">
                      <p className={`${eyebrow} mb-3`}>{label}</p>
                      <div className="border border-gray-200 rounded-lg px-3 py-3 mb-2">
                        <p className="text-2xl font-black text-gray-900">—</p>
                      </div>
                      <p className="text-xs text-gray-500 mb-4">Not available yet</p>
                      <div className="flex items-center justify-between">
                        <span className="flex items-center gap-2 text-sm text-gray-700">
                          <Toggle label={`${label} plan visible`} /> Visible
                        </span>
                        <button type="button" disabled title="Not available yet" className={secondaryBtn}>
                          Edit features
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className={card}>
                <div className="flex items-center justify-between mb-1">
                  <p className={eyebrow}>Discounts & scholarships</p>
                  <button type="button" disabled title="Not available yet" className={primaryBtn}>
                    <Plus size={14} aria-hidden="true" /> New code
                  </button>
                </div>
                <h3 className="text-xl font-black text-gray-900 mb-5">Code-based and NGO-funded</h3>
                <table className="w-full text-sm">
                  <Head columns={['Code', 'Discount', 'Cohort', 'Used', 'Expires', 'Status']} />
                  <tbody>
                    <EmptyRow cols={6} />
                  </tbody>
                </table>
              </div>
            </>
          )}

          {/* ——— Privacy & data ——— */}
          {activeTab === 'privacy' && (
            <div className={card}>
              <div className="flex items-center justify-between mb-1">
                <p className={eyebrow}>Defaults · what every new user gets</p>
                <button type="button" disabled title="Not available yet" className={primaryBtn}>
                  Save changes
                </button>
              </div>
              <h2 className="text-2xl font-black text-gray-900 mb-6">Privacy by default, not by opt-in</h2>

              <ul className="divide-y divide-gray-100 mb-6">
                {[
                  'HIPAA-aligned voice masking in peer talk',
                  'End-to-end encrypted DMs',
                  'Journal entries retention',
                  'Default profile visibility',
                  'AI training on user data',
                  'Admin PII unmask requires 2-eyes',
                  'Cross-border data transfer',
                ].map((label) => (
                  <li key={label} className="py-4 flex items-center justify-between gap-4">
                    <div>
                      <p className="font-bold text-gray-900">{label}</p>
                      <p className="text-sm text-gray-500">Not available yet</p>
                    </div>
                    <Toggle label={label} />
                  </li>
                ))}
                <li className="py-4 flex items-center justify-between gap-4">
                  <div>
                    <p className="font-bold text-gray-900">Sensor data retention</p>
                    <p className="text-sm text-gray-500">Not available yet</p>
                  </div>
                  <input
                    aria-label="Sensor data retention"
                    value="—"
                    readOnly
                    disabled title="Not available yet"
                    className="w-24 px-3 py-2 text-sm border border-gray-200 rounded-lg text-center disabled:opacity-40"
                  />
                </li>
              </ul>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="border border-gray-100 rounded-xl p-5">
                  <p className={`${eyebrow} mb-3`}>Data storage · regions</p>
                  <p className="font-bold text-gray-900 mb-1">Where the data sits</p>
                  <p className="text-sm text-gray-500">Not available yet</p>
                </div>
                <div className="border border-gray-100 rounded-xl p-5">
                  <p className={`${eyebrow} mb-3`}>Right-to-erase queue</p>
                  <p className="font-bold text-gray-900 mb-1">— active · — closed YTD</p>
                  <p className="text-sm text-gray-500">Not available yet</p>
                </div>
              </div>
            </div>
          )}

          {/* ——— Notifications ——— */}
          {activeTab === 'notifications' && (
            <>
              <div className={card}>
                <p className={`${eyebrow} mb-1`}>Notification matrix</p>
                <h2 className="text-2xl font-black text-gray-900 mb-5">Who hears what, where</h2>
                <table className="w-full text-sm">
                  <Head columns={['Event', 'Audience', 'In-app', 'Email', 'SMS', 'Push', 'Slack']} />
                  <tbody>
                    <EmptyRow cols={7} />
                  </tbody>
                </table>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className={card}>
                  <p className={`${eyebrow} mb-4`}>Rate limits · anti-fatigue</p>
                  <div className="flex items-center justify-between">
                    <p className="text-sm text-gray-700">Max push per client per day</p>
                    <input
                      aria-label="Max push per client per day"
                      value="—"
                      readOnly
                      disabled title="Not available yet"
                      className="w-16 px-3 py-2 text-sm border border-gray-200 rounded-lg text-center disabled:opacity-40"
                    />
                  </div>
                  <p className="text-xs text-gray-400 mt-2">Not available yet</p>
                </div>
                <div className={card}>
                  <p className={`${eyebrow} mb-2`}>Templates</p>
                  <NotAvailable />
                </div>
              </div>
            </>
          )}

          {/* ——— Feature flags ——— */}
          {activeTab === 'flags' && (
            <div className={card}>
              <div className="flex items-center justify-between mb-1">
                <p className={eyebrow}>Active flags</p>
                <div className="flex items-center gap-2">
                  <input
                    aria-label="Filter flags"
                    placeholder="Filter flags…"
                    disabled title="Not available yet"
                    className="px-3 py-2 text-sm border border-gray-200 rounded-xl disabled:opacity-40 disabled:cursor-not-allowed"
                  />
                  <button type="button" disabled title="Not available yet" className={primaryBtn}>
                    <Plus size={14} aria-hidden="true" /> New flag
                  </button>
                </div>
              </div>
              <h2 className="text-2xl font-black text-gray-900 mb-5">Roll things out, slowly</h2>
              <table className="w-full text-sm">
                <Head columns={['Flag', 'Description', 'Cohort', 'Rollout', 'Owner', 'Status', 'Since']} />
                <tbody>
                  <EmptyRow cols={7} />
                </tbody>
              </table>
            </div>
          )}

          {/* ——— Danger zone ——— */}
          {activeTab === 'danger' && (
            <div className="space-y-4">
              <div className="bg-amber-50 border border-amber-200 rounded-2xl p-6">
                <p className="font-black text-gray-900 text-lg mb-1">⚠ Operations that <span className="italic text-orange-700">cannot</span> be undone.</p>
                <p className="text-sm text-gray-600">None of these are available yet.</p>
              </div>

              {DANGER_ACTIONS.map((action) => (
                <div
                  key={action.title}
                  className={`bg-white rounded-2xl shadow-sm border p-6 flex items-center justify-between gap-4 ${
                    action.tone === 'critical' ? 'border-red-200' : 'border-gray-100'
                  }`}
                >
                  <div>
                    <p className="font-bold text-gray-900 mb-1">{action.title}</p>
                    <p className="text-sm text-gray-500">{action.description}</p>
                  </div>
                  <button
                    type="button"
                    disabled title="Not available yet"
                    className={`text-sm font-semibold px-4 py-2.5 rounded-xl shrink-0 ${off} ${
                      action.tone === 'critical' ? 'bg-red-600 text-white' : 'border border-amber-300 text-amber-700'
                    }`}
                  >
                    {action.buttonLabel}
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </Panels>
    </AdminLayout>
  );
};

export default SettingsPage;