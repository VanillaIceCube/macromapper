import { Snackbar, Alert } from '@mui/material';
import { createContext, use, useCallback, useState } from 'react';
import useSession from '../../hooks/authentication/useSession';
import { getSessionVersion } from '../../services/authentication/sessionState';

const SnackbarContext = createContext(null);

export function useSnackbar() {
  return use(SnackbarContext);
}

export function SnackbarProvider({ children }) {
  const { version } = useSession();
  const [notice, setNotice] = useState(null);
  const showSnackbar = useCallback((severity, message, duration) => {
    const session = getSessionVersion();
    setNotice((previous) => ({
      key: (previous?.key ?? 0) + 1,
      severity,
      message,
      duration,
      session,
      open: true,
    }));
  }, []);
  const hideSnackbar = useCallback(() => setNotice(null), []);

  const snackbar = notice?.session === version && (
    <AppSnackbar
      key={notice.key}
      open={notice.open}
      severity={notice.severity}
      message={notice.message}
      duration={notice.duration}
      onClose={(_, reason) => {
        if (reason !== 'clickaway') setNotice({ ...notice, open: false });
      }}
    />
  );
  return (
    <SnackbarContext value={{ showSnackbar, hideSnackbar }}>
      {children}
      {snackbar}
    </SnackbarContext>
  );
}

export default function AppSnackbar({ open, severity, message, onClose, duration = 3600 }) {
  return (
    <Snackbar
      open={open}
      autoHideDuration={duration}
      onClose={onClose}
      anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }}
    >
      <Alert
        sx={{
          width: '100%',
          alignItems: 'center',
          py: 0,
          boxShadow: '0 12px 32px rgba(23, 50, 77, 0.14)',
        }}
        slotProps={{ message: { sx: { overflowWrap: 'anywhere' } }, action: { sx: { pt: 0 } } }}
        onClose={onClose}
        severity={severity}
      >
        {message}
      </Alert>
    </Snackbar>
  );
}
