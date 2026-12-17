import { Snackbar, Alert } from '@mui/material';
import { createContext, use, useCallback, useState } from 'react';
import useSession from '../../hooks/authentication/useSession';
import { getSessionVersion } from '../../services/authentication/sessionState';

const SnackbarContext = createContext(null);

export function useSnackbar() {
  return use(SnackbarContext);
}

export function SnackbarProvider({ children }) {
  const { showSnackbar, hideSnackbar, snackbar } = useSnackbarState();
  return (
    <SnackbarContext value={{ showSnackbar, hideSnackbar }}>
      {children}
      {snackbar}
    </SnackbarContext>
  );
}

// Render the notice inside an open dialog or drawer so it stays in the keyboard focus order.
export function useSnackbarState() {
  const { version } = useSession();
  const hidePageSnackbar = useSnackbar()?.hideSnackbar;
  const [notice, setNotice] = useState(null);
  const showSnackbar = useCallback(
    (severity, message, duration, alertSx) => {
      // A previous page notice can cover the dialog's close button even when hidden from readers.
      hidePageSnackbar?.();
      const session = getSessionVersion();
      setNotice((previous) => ({
        key: (previous?.key ?? 0) + 1,
        severity,
        message,
        duration,
        alertSx,
        session,
        open: true,
      }));
    },
    [hidePageSnackbar],
  );
  const hideSnackbar = useCallback(() => setNotice(null), []);

  const snackbar = notice?.session === version && (
    <AppSnackbar
      key={notice.key}
      open={notice.open}
      severity={notice.severity}
      message={notice.message}
      duration={notice.duration}
      alertSx={notice.alertSx}
      onClose={(_, reason) => {
        if (reason !== 'clickaway') setNotice({ ...notice, open: false });
      }}
    />
  );
  return { showSnackbar, hideSnackbar, snackbar };
}

export default function AppSnackbar({
  open,
  severity,
  message,
  action,
  onClose,
  duration = 3600,
  alertSx,
}) {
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
          ...alertSx,
        }}
        slotProps={{ message: { sx: { overflowWrap: 'anywhere' } }, action: { sx: { pt: 0 } } }}
        onClose={onClose}
        action={action}
        severity={severity}
      >
        {message}
      </Alert>
    </Snackbar>
  );
}
