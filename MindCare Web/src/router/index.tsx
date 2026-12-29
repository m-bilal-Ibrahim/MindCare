// ============================================================
// MindCare — Application Router
// The build is one single file (vite-plugin-singlefile), so pages are imported directly:
// lazy loading saved nothing and flashed a placeholder for ~0.4 s on every visit.
// ============================================================

import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { ROUTES } from '../constants';
import { CONSOLE_ROUTES } from '../constants/therapistConsole';
import { ADMIN_ROUTES } from '../constants/adminConsole';
import { RequireTherapistAuth } from '../utils/authGuard';
import { RequireAdminAuth } from '../utils/adminAuthGuard';
import { AuthProvider } from '../utils/auth';
import ScrollManager from './ScrollManager';
import EnterToSend from '../components/common/EnterToSend';
import CardTilt from '../components/motion/CardTilt';
import { SessionTabIcon } from '../components/console/SessionStatus';

import LandingPage from '../pages/LandingPage';
import ClientAppPage from '../pages/ClientAppPage';
import StoriesPage from '../pages/StoriesPage';
import ForNGOsPage from '../pages/ForNGOsPage';
import ForTherapistsPage from '../pages/ForTherapistsPage';
import ClinicalModelPage from '../pages/ClinicalModelPage';
import TherapistLoginPage from '../pages/TherapistLoginPage';
import TherapistRegisterPage from '../pages/TherapistRegisterPage';
import AboutUsPage from '../pages/AboutUsPage';
import HelpPage from '../pages/HelpPage';
import PricingPage from '../pages/PricingPage';
import PrivacyPolicyPage from '../pages/PrivacyPolicyPage';
import TermsOfServicePage from '../pages/TermsOfServicePage';
import HipaaAlignmentPage from '../pages/HipaaAlignmentPage';
import CookiePolicyPage from '../pages/CookiePolicyPage';
import TherapistTodayPage from '../pages/TherapistTodayPage';
import TherapistPatientsPage from '../pages/TherapistPatientsPage';
import PatientDetailPage from '../pages/PatientDetailPage';
import TherapistSchedulePage from '../pages/TherapistSchedulePage';
import TherapistRequestsPage from '../pages/TherapistRequestsPage';
import InSessionPage from '../pages/InSessionPage';
import CarePlanEditorPage from '../pages/CarePlanEditorPage';
import MessagesPage from '../pages/MessagesPage';
import EnquiriesPage from '../pages/EnquiriesPage';
import WeeklyReportPage from '../pages/WeeklyReportPage';
import ProfilePage from '../pages/ProfilePage';
import CirclesPage from '../pages/CirclesPage';
import AdminLoginPage from '../pages/AdminLoginPage';
import AdminOverviewPage from '../pages/AdminOverviewPage';
import AdminVerificationsPage from '../pages/AdminVerificationsPage';
import AdminUsersPage from '../pages/AdminUsersPage';
import ModerationPage from '../pages/ModerationPage';
import SafetyPage from '../pages/SafetyPage';
import TherapistsPage from '../pages/TherapistsPage';
import NgoPartnersPage from '../pages/NgoPartnersPage';
import BillingPage from '../pages/BillingPage';
import SettingsPage from '../pages/SettingsPage';
import AiAssessmentPage from '../pages/AiAssessmentPage';
import ChangePasswordPage from '../pages/ChangePasswordPage';
import ForgotPasswordPage from '../pages/ForgotPasswordPage';
import AdminAdminsPage from '../pages/AdminAdminsPage';
import TherapistAlertsPage from '../pages/TherapistAlertsPage';
import AdminCitiesPage from '../pages/AdminCitiesPage';
import AdminChatFlagsPage from '../pages/AdminChatFlagsPage';
import AdminContentPage from '../pages/AdminContentPage';
import AdminDeletionsPage from '../pages/AdminDeletionsPage';
import TherapistNotesPage from '../pages/TherapistNotesPage';
import TherapistSettingsPage from '../pages/TherapistSettingsPage';
import TherapistAiDraftPage from '../pages/TherapistAiDraftPage';
import IdleLogout from '../components/common/IdleLogout';

const AppRouter: React.FC = () => (
  <BrowserRouter>
    <ScrollManager />
    <CardTilt />
    <EnterToSend />
    <AuthProvider>
        <SessionTabIcon />
        <IdleLogout />
        <Routes>
          <Route path={ROUTES.HOME} element={<LandingPage />} />
          <Route path={ROUTES.CLIENT_APP} element={<ClientAppPage />} />
          <Route path={ROUTES.STORIES} element={<StoriesPage />} />
          <Route path={ROUTES.FOR_NGOS} element={<ForNGOsPage />} />
          <Route path={ROUTES.FOR_THERAPISTS} element={<ForTherapistsPage />} />
          <Route path={ROUTES.CLINICAL_MODEL} element={<ClinicalModelPage />} />
          <Route path={ROUTES.THERAPIST_LOGIN} element={<TherapistLoginPage />} />
          <Route path={ROUTES.THERAPIST_REGISTER} element={<TherapistRegisterPage />} />
          <Route path={ROUTES.ABOUT_US} element={<AboutUsPage />} />
          <Route path={ROUTES.HELP} element={<HelpPage />} />
          <Route path={ROUTES.PRICING} element={<PricingPage />} />
          <Route path={ROUTES.PRIVACY} element={<PrivacyPolicyPage />} />
          <Route path={ROUTES.TERMS} element={<TermsOfServicePage />} />
          <Route path={ROUTES.HIPAA} element={<HipaaAlignmentPage />} />
          <Route path={ROUTES.COOKIES} element={<CookiePolicyPage />} />
          <Route path={ROUTES.CHANGE_PASSWORD} element={<ChangePasswordPage />} />
          <Route path={ROUTES.FORGOT_PASSWORD} element={<ForgotPasswordPage />} />

          <Route path={CONSOLE_ROUTES.TODAY} element={<RequireTherapistAuth><TherapistTodayPage /></RequireTherapistAuth>} />
          <Route path={CONSOLE_ROUTES.PATIENTS} element={<RequireTherapistAuth><TherapistPatientsPage /></RequireTherapistAuth>} />
          <Route path={CONSOLE_ROUTES.PATIENT_DETAIL} element={<RequireTherapistAuth><PatientDetailPage /></RequireTherapistAuth>} />
          <Route path={CONSOLE_ROUTES.PATIENT_NOTES} element={<RequireTherapistAuth><TherapistNotesPage /></RequireTherapistAuth>} />
          <Route path={CONSOLE_ROUTES.PATIENT_AI_DRAFT} element={<RequireTherapistAuth><TherapistAiDraftPage /></RequireTherapistAuth>} />
          <Route path={CONSOLE_ROUTES.SCHEDULE} element={<RequireTherapistAuth><TherapistSchedulePage /></RequireTherapistAuth>} />
          <Route path={CONSOLE_ROUTES.REQUESTS} element={<RequireTherapistAuth><TherapistRequestsPage /></RequireTherapistAuth>} />
          <Route path={CONSOLE_ROUTES.IN_SESSION} element={<RequireTherapistAuth><InSessionPage /></RequireTherapistAuth>} />
          <Route path={CONSOLE_ROUTES.CARE_PLAN} element={<RequireTherapistAuth><CarePlanEditorPage /></RequireTherapistAuth>} />
          <Route path={CONSOLE_ROUTES.MESSAGES} element={<RequireTherapistAuth><MessagesPage /></RequireTherapistAuth>} />
          <Route path={CONSOLE_ROUTES.ENQUIRIES} element={<RequireTherapistAuth><EnquiriesPage /></RequireTherapistAuth>} />
          <Route path={CONSOLE_ROUTES.WEEKLY_REPORT} element={<RequireTherapistAuth><WeeklyReportPage /></RequireTherapistAuth>} />
          <Route path={CONSOLE_ROUTES.PROFILE} element={<RequireTherapistAuth><ProfilePage /></RequireTherapistAuth>} />
          <Route path={CONSOLE_ROUTES.SETTINGS} element={<RequireTherapistAuth><TherapistSettingsPage /></RequireTherapistAuth>} />
          <Route path={CONSOLE_ROUTES.CIRCLES} element={<RequireTherapistAuth><CirclesPage /></RequireTherapistAuth>} />
          <Route path={CONSOLE_ROUTES.ALERTS} element={<RequireTherapistAuth><TherapistAlertsPage /></RequireTherapistAuth>} />
          <Route path={CONSOLE_ROUTES.AI_ASSESSMENT} element={<RequireTherapistAuth><AiAssessmentPage /></RequireTherapistAuth>} />

          <Route path={ADMIN_ROUTES.SIGN_IN} element={<AdminLoginPage />} />
          <Route path={ADMIN_ROUTES.OVERVIEW} element={<RequireAdminAuth><AdminOverviewPage /></RequireAdminAuth>} />
          <Route path={ADMIN_ROUTES.VERIFICATIONS} element={<RequireAdminAuth><AdminVerificationsPage /></RequireAdminAuth>} />
          <Route path={ADMIN_ROUTES.USERS} element={<RequireAdminAuth><AdminUsersPage /></RequireAdminAuth>} />
          <Route path={ADMIN_ROUTES.MODERATION} element={<RequireAdminAuth><ModerationPage /></RequireAdminAuth>} />
          <Route path={ADMIN_ROUTES.SAFETY} element={<RequireAdminAuth><SafetyPage /></RequireAdminAuth>} />
          <Route path={ADMIN_ROUTES.THERAPISTS} element={<RequireAdminAuth><TherapistsPage /></RequireAdminAuth>} />
          <Route path={ADMIN_ROUTES.NGO_PARTNERS} element={<RequireAdminAuth><NgoPartnersPage /></RequireAdminAuth>} />
          <Route path={ADMIN_ROUTES.BILLING} element={<RequireAdminAuth><BillingPage /></RequireAdminAuth>} />
          <Route path={ADMIN_ROUTES.SETTINGS} element={<RequireAdminAuth><SettingsPage /></RequireAdminAuth>} />
          <Route path={ADMIN_ROUTES.CITIES} element={<RequireAdminAuth><AdminCitiesPage /></RequireAdminAuth>} />
          <Route path={ADMIN_ROUTES.CHAT_FLAGS} element={<RequireAdminAuth><AdminChatFlagsPage /></RequireAdminAuth>} />
          <Route path={ADMIN_ROUTES.CONTENT} element={<RequireAdminAuth><AdminContentPage /></RequireAdminAuth>} />
          <Route path={ADMIN_ROUTES.DELETIONS} element={<RequireAdminAuth><AdminDeletionsPage /></RequireAdminAuth>} />
          <Route path={ADMIN_ROUTES.ADMINS} element={<RequireAdminAuth><AdminAdminsPage /></RequireAdminAuth>} />

          <Route path="*" element={<Navigate to={ROUTES.HOME} replace />} />
        </Routes>
      </AuthProvider>
  </BrowserRouter>
);

export default AppRouter;
