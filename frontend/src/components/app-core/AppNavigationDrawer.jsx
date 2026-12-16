import { useState } from 'react';
import NavigationDrawerFooter from './NavigationDrawerFooter';
import GestureDrawer from './GestureDrawer';
import CloseIcon from '@mui/icons-material/Close';
import RestaurantMenuIcon from '@mui/icons-material/RestaurantMenu';
import {
  Box,
  Divider,
  IconButton,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Stack,
  Typography,
  useMediaQuery,
} from '@mui/material';
import { Link, matchPath, useLocation } from 'react-router';
import useSession from '../../hooks/authentication/useSession';

export default function AppNavigationDrawer({ open, setOpen, onOpenSettings, drawerGestureRef }) {
  const [lastIssue, setLastIssue] = useState(null);
  const { accessToken } = useSession();
  const reduceMotion = useMediaQuery('(prefers-reduced-motion: reduce)');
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
    <GestureDrawer
      gestureRef={drawerGestureRef}
      anchor="right"
      open={open}
      transitionDuration={reduceMotion ? 0 : undefined}
      onClose={() => setOpen(false)}
      onOpen={() => setOpen(true)}
      disableSwipeToOpen
      disableBackdropTransition
      hysteresis={0.08}
      minFlingVelocity={220}
      ModalProps={{ keepMounted: false }}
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
                  minWidth: 38,
                }}
              >
                <RestaurantMenuIcon fontSize="small" />
              </ListItemIcon>
              <ListItemText primary="Meal Diary" />
            </ListItemButton>
          </List>
        </Box>
        {accessToken && (
          <NavigationDrawerFooter
            onOpenSettings={onOpenSettings}
            lastIssue={lastIssue}
            onPosted={(url) => {
              setLastIssue(url);
              setOpen(false);
            }}
          />
        )}
      </Box>
    </GestureDrawer>
  );
}
