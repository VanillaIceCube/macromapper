import { getSessionVersion } from './services/authentication/sessionState';
import useSession, { useSessionGuard } from './hooks/authentication/useSession';
import RouteContent from './components/app-core/RouteContent';
import { CssBaseline, ThemeProvider } from '@mui/material';
import { lazy, useCallback, useState } from 'react';
import { BrowserRouter as Router, Navigate, Route, Routes, useMatch } from 'react-router';
import AppHeader from './components/app-core/AppHeader';
import AppNavigationDrawer from './components/app-core/AppNavigationDrawer';
import SettingsDialog from './components/app-core/SettingsDialog';
import AppSettings from './components/app/AppSettings';
import AppSnackbar from './components/app-core/AppSnackbar';
import AuthenticatedRoute from './components/app-core/AuthenticatedRoute';
import ConnectionRoute, { McpAvailabilityProvider } from './components/app-core/ConnectionRoute';
import NavigationBridge from './components/app-core/NavigationBridge';
import appTheme from './theme';

const DiaryPage = lazy(() => import('./pages/diary/DiaryPage'));
const ForgotPassword = lazy(() => import('./pages/authentication/ForgotPassword'));
const Login = lazy(() => import('./pages/authentication/Login'));
const Register = lazy(() => import('./pages/authentication/Register'));
const ResetPassword = lazy(() => import('./pages/authentication/ResetPassword'));
const ConnectedApps = lazy(() => import('./pages/connections/Connections'));
const OAuthConsent = lazy(() =>
  import('./pages/connections/Connections').then((module) => ({ default: module.OAuthConsent })),
);

function ApplicationSession({ showSnackbar }) {
  const isCurrentSession = useSessionGuard();
  const connectionsRoute = useMatch('/connections/*');
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);

  const showSessionSnackbar = (severity, message) => {
    if (isCurrentSession()) showSnackbar(severity, message);
  };

  return (
    <>
      <NavigationBridge />
      <AppHeader
        title={connectionsRoute ? 'Connected Apps' : 'Meal Diary'}
        titleComponent={connectionsRoute ? 'span' : 'h1'}
        setDrawerOpen={setDrawerOpen}
      />
      <AppNavigationDrawer
        open={drawerOpen}
        setOpen={setDrawerOpen}
        onOpenSettings={() => {
          setDrawerOpen(false);
          setSettingsOpen(true);
        }}
      />
      <SettingsDialog open={settingsOpen} onClose={() => setSettingsOpen(false)}>
        {settingsOpen && <AppSettings />}
      </SettingsDialog>
      <RouteContent>
        <Routes>
          <Route
            path="/connections/authorize"
            element={
              <ConnectionRoute>
                <AuthenticatedRoute>
                  <OAuthConsent />
                </AuthenticatedRoute>
              </ConnectionRoute>
            }
          />
          <Route
            path="/connections"
            element={
              <ConnectionRoute>
                <AuthenticatedRoute>
                  <ConnectedApps />
                </AuthenticatedRoute>
              </ConnectionRoute>
            }
          />
          <Route path="/login" element={<Login showSnackbar={showSnackbar} />} />
          <Route path="/register" element={<Register showSnackbar={showSnackbar} />} />
          <Route path="/forgot-password" element={<ForgotPassword showSnackbar={showSnackbar} />} />
          <Route path="/reset-password" element={<ResetPassword showSnackbar={showSnackbar} />} />
          <Route
            path="/"
            element={
              <AuthenticatedRoute>
                <DiaryPage showSnackbar={showSessionSnackbar} />
              </AuthenticatedRoute>
            }
          />
          <Route
            path="/diary"
            element={
              <AuthenticatedRoute>
                <DiaryPage showSnackbar={showSessionSnackbar} />
              </AuthenticatedRoute>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </RouteContent>
    </>
  );
}

export default function App() {
  const { version, accessToken } = useSession();
  const [snackbar, setSnackbar] = useState({ open: false, severity: 'info', message: '', version });
  const showSnackbar = useCallback((severity, message) => {
    setSnackbar({ open: true, severity, message, version: getSessionVersion() });
  }, []);
  return (
    <ThemeProvider theme={appTheme}>
      <CssBaseline />
      <Router basename={import.meta.env.BASE_URL}>
        <McpAvailabilityProvider signedIn={Boolean(accessToken)}>
          <ApplicationSession key={version} showSnackbar={showSnackbar} />
        </McpAvailabilityProvider>
      </Router>
      <AppSnackbar
        open={snackbar.open && snackbar.version === version}
        severity={snackbar.severity}
        message={snackbar.message}
        onClose={(_event, reason) => {
          if (reason !== 'clickaway') setSnackbar((current) => ({ ...current, open: false }));
        }}
      />
    </ThemeProvider>
  );
}
