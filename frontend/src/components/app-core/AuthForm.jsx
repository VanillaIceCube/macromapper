import { Box, Button, Paper, Stack, TextField, Typography } from '@mui/material';
import { visuallyHidden } from '@mui/utils';
import { Link as RouterLink } from 'react-router';
import styles from './AuthForm.module.css';

export function AuthField(props) {
  return <TextField fullWidth variant="outlined" {...props} />;
}

export function AuthLink({ to, children }) {
  return (
    <Box component={RouterLink} className={styles.link} to={to}>
      {children}
    </Box>
  );
}

export default function AuthForm({
  title,
  hideTitle = false,
  onSubmit,
  isSubmitting,
  submitLabel,
  footer,
  children,
}) {
  return (
    <Stack
      component="main"
      className="atlas-contours"
      spacing={2}
      sx={{
        alignItems: 'center',
        px: { xs: 2, sm: 4 },
        py: { xs: 4, sm: 6 },
        justifyContent: 'center',
        minHeight: '100dvh',
      }}
    >
      <Stack spacing={1} sx={{ alignItems: 'center' }}>
        <Box
          component="img"
          src={`${import.meta.env.BASE_URL}macromapper-mark.png`}
          alt=""
          sx={{ width: 64, height: 64 }}
        />
        <Typography
          variant="h3"
          sx={{ fontSize: 'min(3rem, 12vw)', fontWeight: 650, color: 'var(--surface-text)' }}
        >
          MacroMapper
        </Typography>
      </Stack>
      <Paper
        elevation={0}
        sx={{
          p: { xs: 3, sm: 4 },
          pb: { xs: 3, sm: 4 },
          width: '100%',
          maxWidth: 520,
          border: '1px solid var(--atlas-border-strong)',
          boxShadow: '0 24px 70px rgba(23, 50, 77, 0.1)',
        }}
      >
        <Typography
          component="h1"
          variant="h4"
          sx={hideTitle ? visuallyHidden : { mb: 2, color: 'var(--surface-text)' }}
        >
          {title}
        </Typography>
        <Box
          component="form"
          aria-label={title}
          autoComplete="on"
          sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}
          onSubmit={(event) => {
            event.preventDefault();
            onSubmit();
          }}
        >
          {children}
          <Button fullWidth type="submit" disabled={isSubmitting} variant="contained">
            {submitLabel}
          </Button>
          <Typography variant="caption" sx={{ textAlign: 'center', color: 'var(--muted-text)' }}>
            {footer}
          </Typography>
        </Box>
      </Paper>
    </Stack>
  );
}
