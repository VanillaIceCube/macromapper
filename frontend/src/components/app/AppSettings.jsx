import { useEffect, useRef, useState } from 'react';
import { Button, Typography } from '@mui/material';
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

  return (
    <>
      <Typography
        ref={messageRef}
        tabIndex={-1}
        role={status === 'error' ? 'alert' : 'status'}
        variant="body2"
      >
        {messages[status]}
      </Typography>
      {status === 'error' && <Button onClick={retry}>Retry</Button>}
    </>
  );
}
