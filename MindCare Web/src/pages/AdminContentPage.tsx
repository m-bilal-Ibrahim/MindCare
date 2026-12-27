// ============================================================
// MindCare — Admin Console: content (live)
// Quotes, duas, surahs and wellness items. Helplines and hospitals
// have no admin API, so that tab links to Django admin.
// ============================================================

import React from 'react';
import { useSearchParams } from 'react-router-dom';
import { ExternalLink } from 'lucide-react';
import AdminLayout from '../components/admin/AdminLayout';
import ContentList from '../components/admin/content/ContentList';
import { CONTENT_KINDS } from '../components/admin/content/kinds';
import { DJANGO_ADMIN_URL } from '../services/content.service';

const HELP_TAB = 'helplines';
const TABS = [...CONTENT_KINDS.map((k) => ({ key: k.key, label: k.label })), { key: HELP_TAB, label: 'Helplines & hospitals' }];

const AdminContentPage: React.FC = () => {
  const [params, setParams] = useSearchParams();
  const tab = TABS.find((t) => t.key === params.get('tab'))?.key ?? TABS[0].key;
  const kind = CONTENT_KINDS.find((k) => k.key === tab);

  return (
    <AdminLayout breadcrumb={['Operations', 'Content']}>
      <h1 className="text-5xl font-black text-gray-900 mb-2">
        Content <span className="italic font-serif font-normal">in the app.</span>
      </h1>
      <p className="text-gray-500 mb-6">Quotes, duas, surahs and the wellness library.</p>

      <div className="flex flex-wrap gap-2 mb-6" role="tablist" aria-label="Content type">
        {TABS.map((t) => (
          <button
            key={t.key}
            type="button"
            role="tab"
            aria-selected={tab === t.key}
            onClick={() => setParams({ tab: t.key })}
            className={`text-sm font-semibold px-4 py-2 rounded-full ${
              tab === t.key ? 'bg-gray-900 text-white' : 'bg-white border border-gray-200 text-gray-700 hover:border-gray-400'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {kind?.key === 'wellness' && (
        <p className="text-sm text-amber-800 bg-amber-50 border border-amber-200 rounded-xl px-4 py-3 mb-4">
          A clinical advisor must review wellness items before they are published.
        </p>
      )}

      {kind ? (
        <ContentList key={kind.key} kind={kind} />
      ) : (
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-8">
          <p className="text-sm text-gray-700 mb-3">Helplines and hospitals are managed in Django admin.</p>
          <ul className="space-y-2">
            {[
              ['emergency/helpline/', 'Manage helplines'],
              ['emergency/hospital/', 'Manage hospitals'],
            ].map(([path, label]) => (
              <li key={path}>
                <a
                  href={`${DJANGO_ADMIN_URL}${path}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-2 text-sm font-semibold text-gray-900 underline"
                >
                  {label} <ExternalLink size={13} aria-hidden="true" />
                </a>
              </li>
            ))}
          </ul>
        </div>
      )}
    </AdminLayout>
  );
};

export default AdminContentPage;
