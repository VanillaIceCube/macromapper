import CloseIcon from '@mui/icons-material/Close';
import SettingsIcon from '@mui/icons-material/Settings';
import RestaurantMenuIcon from '@mui/icons-material/RestaurantMenu';
import {
  Box,
  Divider,
  Drawer,
  IconButton,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Stack,
  Typography,
} from '@mui/material';
import { Link, matchPath, useLocation } from 'react-router';
import useSession from '../../hooks/authentication/useSession';

export default function AppNavigationDrawer({ open, setOpen, onOpenSettings }) {
  const { accessToken } = useSession();
  const { pathname } = useLocation();
  const isDiary = pathname === '/' || Boolean(matchPath('/diary', pathname));

  const navigationItemStyles = (active) => ({
    color: active ? 'var(--atlas-forest-dark)' : 'var(--surface-text)',
    bgcolor: active ? 'var(--atlas-forest-soft)' : 'transparent',
    borderRadius: 'var(--atlas-radius-surface)',
    border: active ? '1px solid rgba(46, 107, 79, 0.2)' : '1px solid transparent',
    '&:hover': { bgcolor: active ? 'var(--atlas-forest-soft)' : 'var(--atlas-mineral-soft)' },
  });

  return (
    <Drawer
      anchor="right"
      open={open}
      onClose={() => setOpen(false)}
      sx={{
        '& .MuiDrawer-paper': {
          borderLeft: '1px solid var(--atlas-border-strong)',
          borderTopLeftRadius: 'var(--atlas-radius-prominent)',
          borderBottomLeftRadius: 'var(--atlas-radius-prominent)',
          boxShadow: '-18px 0 50px rgba(23, 50, 77, 0.12)',
        },
        '& .MuiListItemText-primary': { fontWeight: 'bold' },
      }}
    >
      <Box
        sx={{
          width: { xs: 280, sm: 320 },
          height: '100%',
          minHeight: 0,
          display: 'flex',
          flexDirection: 'column',
        }}
        component="nav"
        aria-label="Main navigation"
      >
        <Box sx={{ flex: 1, overflowY: 'auto' }}>
          <Stack
            direction="row"
            sx={{
              alignItems: 'center',
              justifyContent: 'space-between',
              p: 2,
            }}
          >
            <Stack
              direction="row"
              spacing={1.25}
              sx={{
                alignItems: 'center',
              }}
            >
              <Box
                component="img"
                src={`${import.meta.env.BASE_URL}macromapper-mark.png`}
                alt=""
                sx={{ width: 34, height: 34 }}
              />
              <Typography
                variant="h5"
                sx={{
                  fontWeight: 650,
                  color: 'var(--surface-text)',
                  transform: 'translateY(0.1em)',
                }}
              >
                MacroMapper
              </Typography>
            </Stack>
            <IconButton
              aria-label="close navigation"
              onClick={() => setOpen(false)}
              sx={{ color: 'var(--surface-text)' }}
            >
              <CloseIcon />
            </IconButton>
          </Stack>
          <Divider sx={{ mx: 2 }} />
          <List sx={{ px: 1.5, pt: 2 }}>
            <ListItemButton
              component={Link}
              to="/diary"
              onClick={() => setOpen(false)}
              selected={isDiary}
              aria-current={isDiary ? 'page' : undefined}
              sx={navigationItemStyles(isDiary)}
            >
              <ListItemIcon
                sx={{
                  color: isDiary ? 'var(--atlas-forest)' : 'var(--muted-text)',
                  minWidth: 40,
                }}
              >
                <RestaurantMenuIcon />
              </ListItemIcon>
              <ListItemText primary="Meal Diary" />
            </ListItemButton>
          </List>
        </Box>
        {accessToken && (
          <Box sx={{ pb: 'env(safe-area-inset-bottom)' }}>
            <Divider sx={{ mx: 2 }} />
            <ListItemButton
              component="button"
              aria-haspopup="dialog"
              onClick={onOpenSettings}
              sx={{ width: '100%', minHeight: 48, px: 2.5, color: 'var(--surface-text)' }}
            >
              <ListItemText primary="Settings" />
              <SettingsIcon fontSize="small" />
            </ListItemButton>
          </Box>
        )}
      </Box>
    </Drawer>
  );
}
