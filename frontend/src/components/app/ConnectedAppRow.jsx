import LinkOffOutlined from '@mui/icons-material/LinkOffOutlined';
import { Box, Button, Stack, Typography } from '@mui/material';
import { alpha } from '@mui/material/styles';

export default function ConnectedAppRow({ name, clientId, disabled, onRevoke }) {
  return (
    <Stack spacing={0.5}>
      <Stack direction="row" sx={{ alignItems: 'center', gap: 1 }}>
        <Typography
          component="h2"
          variant="h6"
          sx={{ flex: 1, fontWeight: 700, overflowWrap: 'anywhere' }}
        >
          {name}
        </Typography>
        <Button
          color="error"
          startIcon={<LinkOffOutlined />}
          disabled={disabled}
          onClick={onRevoke}
          aria-label={`Revoke ${name}`}
          sx={{ flexShrink: 0, minHeight: 44, px: 1, textTransform: 'none', fontWeight: 600 }}
        >
          Revoke
        </Button>
      </Stack>
      <Box
        component="dl"
        sx={{
          m: 0,
          py: 1,
          px: 1.5,
          borderRadius: '6px',
          bgcolor: (theme) => alpha(theme.palette.primary.main, 0.07),
        }}
      >
        <Typography component="dt" variant="caption" color="primary" sx={{ fontWeight: 700 }}>
          Client ID
        </Typography>
        <Typography
          component="dd"
          variant="body2"
          sx={{
            m: 0,
            fontFamily: 'monospace',
            fontSize: '0.8125rem',
            overflowWrap: 'anywhere',
            textWrap: 'balance',
            userSelect: 'all',
          }}
        >
          {clientId}
        </Typography>
      </Box>
    </Stack>
  );
}
