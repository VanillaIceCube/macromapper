import { McpAvailabilityContext } from './McpAvailability';
import useSession from '../../hooks/authentication/useSession';
import AccountCircle from '@mui/icons-material/AccountCircle';
import MenuIcon from '@mui/icons-material/Menu';
import {
  AppBar,
  Box,
  Divider,
  IconButton,
  ListItemText,
  Menu,
  MenuItem,
  Stack,
  Toolbar,
  Typography,
} from '@mui/material';
import { use, useEffect, useState } from 'react';
import { Link as RouterLink, useLocation } from 'react-router';
import { logout } from '../../services/http/requestClient';
import NotificationsMenu from './NotificationsMenu';

const AUTH_PATHS = ['/login', '/register', '/forgot-password', '/reset-password'];

export default function AppHeader({ title, titleComponent = 'h1', setDrawerOpen }) {
  const connectionsEnabled = use(McpAvailabilityContext) === 'enabled';
  const location = useLocation();
  const [profileAnchorEl, setProfileAnchorEl] = useState(null);
  useEffect(() => setProfileAnchorEl(null), [location.key]);
  const session = useSession();
  const { username: profileUsername, email: profileEmail } = session;
  const profilePrimary = profileUsername || profileEmail.split?.('@')?.[0] || 'Account';
  const profileSecondary = profileEmail || null;
  if (AUTH_PATHS.includes(location.pathname)) return null;

  return (
    <Box sx={{ flexGrow: 1 }}>
      <AppBar position="sticky">
        <Toolbar
          sx={{
            width: '100%',
            maxWidth: 'lg',
            mx: 'auto',
            gap: { xs: 0, sm: 0.5 },
            '@media (max-width: 389px)': {
              '& > .MuiIconButton-root': { p: 1.25 },
            },
          }}
        >
          <Stack
            direction="row"
            sx={{
              alignItems: 'center',
              gap: 1.25,
              '@media (max-width: 389px)': { gap: 0.75 },
              flexGrow: 1,
              minWidth: 0,
            }}
          >
            <Box
              component="img"
              src={`${import.meta.env.BASE_URL}macromapper-mark.png`}
              alt=""
              aria-hidden="true"
              sx={{ width: 34, height: 34, flexShrink: 0 }}
            />
            <Typography
              variant="h5"
              component={titleComponent}
              noWrap
              sx={{
                color: 'var(--surface-text)',
                fontWeight: 650,
                letterSpacing: '-0.02em',
                transform: 'translateY(0.1em)',
                '@media (max-width: 389px)': { fontSize: '1.125rem' },
              }}
            >
              {title}
            </Typography>
          </Stack>
          <NotificationsMenu />
          <IconButton
            size="large"
            color="inherit"
            aria-label="user profile"
            onClick={(event) => setProfileAnchorEl(event.currentTarget)}
            sx={{
              color: 'var(--surface-text)',
              '&:hover': { bgcolor: 'var(--atlas-mineral-soft)' },
            }}
          >
            <AccountCircle />
          </IconButton>
          <Menu
            anchorEl={profileAnchorEl}
            open={Boolean(profileAnchorEl)}
            onClose={() => setProfileAnchorEl(null)}
            anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }}
            transformOrigin={{ vertical: 'top', horizontal: 'right' }}
            slotProps={{
              paper: {
                sx: {
                  backgroundColor: 'var(--surface-background)',
                  color: 'var(--surface-text)',
                  boxShadow: '0 18px 50px rgba(23, 50, 77, 0.14)',
                  border: '1px solid var(--atlas-border-strong)',
                  borderRadius: 'var(--atlas-radius-prominent)',
                  minWidth: 220,
                },
              },
            }}
          >
            <MenuItem
              disableRipple
              sx={{
                cursor: 'default',
                '&:hover': { backgroundColor: 'transparent' },
                py: 0.75,
              }}
            >
              <ListItemText
                primary={profilePrimary}
                secondary={profileSecondary}
                slotProps={{
                  primary: { sx: { fontWeight: 'bold', color: 'var(--surface-text)' } },
                  secondary: { sx: { color: 'var(--muted-text)', opacity: 1 } },
                }}
              />
            </MenuItem>
            <Divider
              variant="middle"
              sx={{ my: 0.25, mx: 1, borderColor: 'var(--atlas-border)' }}
            />
            {connectionsEnabled && (
              <MenuItem
                component={RouterLink}
                to="/connections"
                onClick={() => setProfileAnchorEl(null)}
              >
                Connected Apps
              </MenuItem>
            )}
            <MenuItem
              sx={{
                py: 0.5,
                px: 1.5,
                minHeight: 'auto',
                fontWeight: 'bold',
                color: 'var(--atlas-forest-dark)',
              }}
              onClick={() => {
                setProfileAnchorEl(null);
                logout();
              }}
            >
              Sign out
            </MenuItem>
          </Menu>
          <IconButton
            size="large"
            color="inherit"
            aria-label="menu"
            onClick={() => setDrawerOpen((current) => !current)}
            sx={{
              color: 'var(--surface-text)',
              '&:hover': { bgcolor: 'var(--atlas-mineral-soft)' },
            }}
          >
            <MenuIcon />
          </IconButton>
        </Toolbar>
      </AppBar>
    </Box>
  );
}
