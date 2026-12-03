import { Snackbar, Alert } from '@mui/material';

export default function AppSnackbar({ open, severity, message, onClose }) {
  return (
    <Snackbar
      open={open}
      autoHideDuration={3600}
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
        slotProps={{
          action: { sx: { pt: 0 } },
          message: { sx: { overflowWrap: 'anywhere' } },
        }}
        onClose={onClose}
        severity={severity}
      >
        {message}
      </Alert>
    </Snackbar>
  );
}
