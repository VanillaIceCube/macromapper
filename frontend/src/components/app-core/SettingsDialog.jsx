import { useEffect, useState } from 'react';
import CloseIcon from '@mui/icons-material/Close';
import {
  Box,
  Button,
  Dialog,
  DialogContent,
  DialogTitle,
  Divider,
  IconButton,
  Typography,
} from '@mui/material';

import { fetchSettings } from '../../services/settings/settingsApiClient';

function SettingsContent() {
  const [status, setStatus] = useState('loading');
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      try {
        await fetchSettings(controller.signal);
        if (!controller.signal.aborted) setStatus('ready');
      } catch {
        if (!controller.signal.aborted) setStatus('error');
      }
    }
    load();
    return () => controller.abort();
  }, [attempt]);

  if (status === 'error') {
    return (
      <Box>
        <Typography role="alert" variant="body2">
          Could not load settings.
        </Typography>
        <Button
          onClick={() => {
            setStatus('loading');
            setAttempt((value) => value + 1);
          }}
        >
          Retry
        </Button>
      </Box>
    );
  }
  return (
    <Typography role="status" variant="body2">
      {status === 'loading' ? 'Loading settings…' : 'No settings available yet.'}
    </Typography>
  );
}

export default function SettingsDialog({ open, onClose }) {
  return (
    <Dialog
      open={open}
      onClose={onClose}
      fullWidth
      maxWidth="xs"
      aria-labelledby="settings-title"
      slotProps={{
        paper: {
          sx: {
            m: 2,
            width: 'calc(100% - 32px)',
            border: '1px solid var(--atlas-border-strong)',
            borderRadius: 'var(--atlas-radius-prominent)',
            color: 'var(--surface-text)',
          },
        },
      }}
    >
      <Box
        sx={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          px: 2.5,
          py: 1.5,
        }}
      >
        <DialogTitle id="settings-title" sx={{ p: 0, fontSize: 24, fontWeight: 'bold' }}>
          Settings
        </DialogTitle>
        <IconButton aria-label="Close settings" onClick={onClose} color="inherit">
          <CloseIcon />
        </IconButton>
      </Box>
      <Divider sx={{ mx: 2.5 }} />
      <DialogContent sx={{ px: 2.5, py: 2 }}>{open && <SettingsContent />}</DialogContent>
    </Dialog>
  );
}
