import { connectionReturnTo } from '../../services/authentication/authRedirect';
import { TextField } from '@mui/material';
import { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router';
import { login } from '../../services/authentication/authApiClient';
import { formatAuthErrorMessage } from '../../services/http/apiResponse';
import { startSession } from '../../services/authentication/sessionState';
import { useSessionGuard } from '../../hooks/authentication/useSession';
import AuthForm, { AuthLink } from '../../components/app-core/AuthForm';

export default function Login({ showSnackbar }) {
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const navigate = useNavigate();
  const isCurrentSession = useSessionGuard({ trackLocation: true });
  const location = useLocation();

  useEffect(() => {
    const raw = sessionStorage.getItem('pendingSnackbar');
    if (!raw) return;

    sessionStorage.removeItem('pendingSnackbar');
    try {
      const payload = JSON.parse(raw);
      showSnackbar(payload?.severity || 'error', payload?.message || 'Please sign in again.');
    } catch (_err) {
      showSnackbar('error', 'Please sign in again.');
    }
  }, [showSnackbar]);

  const handleLogin = async () => {
    if (isSubmitting) return;
    setIsSubmitting(true);
    let acceptedResponse = false;
    try {
      const data = await login({ email, password });
      if (!isCurrentSession()) return;
      acceptedResponse = true;
      startSession(data);
      showSnackbar('success', `Welcome ${data.username || email.split('@')[0] || 'there'}!`);
      const next = connectionReturnTo(new URLSearchParams(location.search).get('next'));
      navigate(next || '/');
    } catch (error) {
      // A session storage failure can also advance the session version.
      if (!acceptedResponse && !isCurrentSession()) return;
      showSnackbar('error', formatAuthErrorMessage(error, 'Sign-in failed.'));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthForm
      title="Sign in"
      hideTitle
      onSubmit={handleLogin}
      isSubmitting={isSubmitting}
      submitLabel={isSubmitting ? 'Signing in…' : 'Sign in'}
      footer={
        <>
          <AuthLink to="/forgot-password">Forgot password?</AuthLink>
          {' · '}
          <AuthLink to="/register">Create account</AuthLink>
        </>
      }
    >
      <TextField
        fullWidth
        label="Email"
        type="email"
        name="email"
        autoComplete="username"
        value={email}
        onChange={(event) => setEmail(event.target.value)}
      />
      <TextField
        fullWidth
        label="Password"
        type="password"
        name="password"
        autoComplete="current-password"
        value={password}
        onChange={(event) => setPassword(event.target.value)}
      />
    </AuthForm>
  );
}
