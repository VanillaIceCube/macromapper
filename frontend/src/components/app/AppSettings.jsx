import { useEffect, useRef, useState } from 'react';
import ErrorOutline from '@mui/icons-material/ErrorOutlineRounded';
import InfoOutlined from '@mui/icons-material/InfoOutlined';
import { Button, CircularProgress, Stack, Typography } from '@mui/material';
import { fetchSettings } from '../../services/settings/settingsApiClient';

const messages = {
  loading: 'Loading settings…',
  ready: 'No settings available yet.',
  error: 'Could not load settings.',
};

export default function AppSettings() {
  const [status, setStatus] = useState('loading');
  const messageRef = useRef(null);

  useEffect(() => {
    if (status !== 'loading') return;
    const controller = new AbortController();
    fetchSettings(controller.signal).then(
      () => {
        if (!controller.signal.aborted) setStatus('ready');
      },
      () => {
        if (!controller.signal.aborted) setStatus('error');
      },
    );
    return () => controller.abort();
  }, [status]);

  function retry() {
    messageRef.current.focus();
    setStatus('loading');
  }

  const failed = status === 'error';
  return (
    <Stack direction="row" spacing={1.25} sx={{ alignItems: 'center', minHeight: 48 }}>
      {status === 'loading' && <CircularProgress size={18} aria-hidden="true" />}
      {status === 'ready' && <InfoOutlined fontSize="small" />}
      {failed && <ErrorOutline fontSize="small" sx={{ color: 'var(--atlas-persimmon-dark)' }} />}
      <Typography
        ref={messageRef}
        tabIndex={-1}
        sx={{ flex: 1 }}
        role={failed ? 'alert' : 'status'}
        variant="body2"
      >
        {messages[status]}
      </Typography>
      {failed && (
        <Button onClick={retry} sx={{ px: 0, minWidth: 44 }}>
          Retry
        </Button>
      )}
    </Stack>
  );
}
