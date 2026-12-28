// ============================================================
// MindCare — Root Application Component
// ============================================================

import React from 'react';
import { MotionConfig } from 'framer-motion';
import AppRouter from './router';
import { usePreference } from './utils/preferences';

const App: React.FC = () => {
  const calm = usePreference('calm');
  return (
  <MotionConfig reducedMotion={calm ? 'always' : 'user'}>
    <AppRouter />
  </MotionConfig>
  );
};

export default App;
