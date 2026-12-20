import useSession, { useSessionGuard } from './hooks/authentication/useSession';
import RouteContent from './components/app-core/RouteContent';
import { CssBaseline, ThemeProvider } from '@mui/material';
import { lazy, useEffect, useRef, useState } from 'react';
import { BrowserRouter as Router, Navigate, Route, Routes, useMatch } from 'react-router';
import AppHeader from './components/app-core/AppHeader';
import AppNavigationDrawer from './components/app-core/AppNavigationDrawer';
import SettingsDialog from './components/app-core/SettingsDialog';
import AppSettings from './components/app/AppSettings';
import { SnackbarProvider, useSnackbar } from './components/app-core/AppSnackbar';
import AuthenticatedRoute from './components/app-core/AuthenticatedRoute';
import McpRouteGuard, { McpAvailabilityProvider } from './components/app-core/McpAvailability';
import NavigationBridge from './components/app-core/NavigationBridge';
import appTheme from './theme';

const DiaryPage = lazy(() => import('./pages/diary/DiaryPage'));
const MyFoodsPage = lazy(() => import('./pages/foods/MyFoodsPage'));
const ForgotPassword = lazy(() => import('./pages/authentication/ForgotPassword'));
const Login = lazy(() => import('./pages/authentication/Login'));
const Register = lazy(() => import('./pages/authentication/Register'));
const ResetPassword = lazy(() => import('./pages/authentication/ResetPassword'));
const ConnectedApps = lazy(() => import('./pages/connections/Connections'));
const OAuthConsent = lazy(() =>
  import('./pages/connections/Connections').then((module) => ({ default: module.OAuthConsent })),
);

function ApplicationSession() {
  const { showSnackbar } = useSnackbar();
  const isCurrentSession = useSessionGuard();
  const connectionsRoute = useMatch('/connections/*');
  const myFoods = useMatch('/my-foods');
  const connectionsTitle = connectionsRoute?.params['*'] ? 'Connected Apps' : 'Account';
  const [drawerOpen, setDrawerOpen] = useState(false);
  const drawerGestureRef = useRef(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const diary = (
    <AuthenticatedRoute>
      <DiaryPage
        showSnackbar={showSessionSnackbar}
        gesturesEnabled={!drawerOpen && !settingsOpen}
        onOpenDrawer={() => setDrawerOpen(true)}
        drawerGestureRef={drawerGestureRef}
      />
    </AuthenticatedRoute>
  );

  function showSessionSnackbar(severity, message) {
    if (isCurrentSession()) showSnackbar(severity, message);
  }

  useEffect(() => {
    function closeOverlays() {
      setDrawerOpen(false);
      setSettingsOpen(false);
    }
    window.addEventListener('popstate', closeOverlays);
    return () => window.removeEventListener('popstate', closeOverlays);
  }, []);

  return (
    <>
      <NavigationBridge />
      <AppHeader
        title={connectionsRoute ? connectionsTitle : myFoods ? 'My Foods' : 'Meal Diary'}
        titleComponent={connectionsRoute ? 'span' : 'h1'}
        setDrawerOpen={setDrawerOpen}
      />
      <AppNavigationDrawer
        open={drawerOpen}
        setOpen={setDrawerOpen}
        drawerGestureRef={drawerGestureRef}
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
              <McpRouteGuard>
                <AuthenticatedRoute>
                  <OAuthConsent />
                </AuthenticatedRoute>
              </McpRouteGuard>
            }
          />
          <Route
            path="/connections"
            element={
              <McpRouteGuard>
                <AuthenticatedRoute>
                  <ConnectedApps />
                </AuthenticatedRoute>
              </McpRouteGuard>
            }
          />
          <Route path="/login" element={<Login showSnackbar={showSnackbar} />} />
          <Route path="/register" element={<Register showSnackbar={showSnackbar} />} />
          <Route path="/forgot-password" element={<ForgotPassword showSnackbar={showSnackbar} />} />
          <Route path="/reset-password" element={<ResetPassword showSnackbar={showSnackbar} />} />
          <Route path="/" element={diary} />
          <Route path="/diary" element={diary} />
          <Route
            path="/my-foods"
            element={
              <AuthenticatedRoute>
                <MyFoodsPage />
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
  return (
    <ThemeProvider theme={appTheme}>
      <CssBaseline />
      <SnackbarProvider>
        <Router basename={import.meta.env.BASE_URL}>
          <McpAvailabilityProvider signedIn={Boolean(accessToken)}>
            <ApplicationSession key={version} />
          </McpAvailabilityProvider>
        </Router>
      </SnackbarProvider>
    </ThemeProvider>
  );
}
