// ============================================================
// MindCare — Admin Console: content (live)
// Quotes, duas, surahs, wellness items, SOS helplines and hospitals.
// ============================================================

import React from 'react';
import { useSearchParams } from 'react-router-dom';
import AdminLayout from '../components/admin/AdminLayout';
import ContentList from '../components/admin/content/ContentList';
import DirectoryList from '../components/admin/content/DirectoryList';
import { CONTENT_KINDS } from '../components/admin/content/kinds';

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
        <div className="space-y-10">
          <DirectoryList kind="helplines" />
          <DirectoryList kind="hospitals" />
        </div>
      )}
    </AdminLayout>
  );
};

export default AdminContentPage;
