import NavigationDrawerFooter from './NavigationDrawerFooter';
import GestureDrawer from './GestureDrawer';
import CloseIcon from '@mui/icons-material/Close';
import RestaurantMenuIcon from '@mui/icons-material/RestaurantMenu';
import BookmarksOutlinedIcon from '@mui/icons-material/BookmarksOutlined';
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
  const { accessToken } = useSession();
  const reduceMotion = useMediaQuery('(prefers-reduced-motion: reduce)');
  const { pathname } = useLocation();
  const isDiary = pathname === '/' || Boolean(matchPath('/diary', pathname));
  const isMyFoods = Boolean(matchPath('/my-foods', pathname));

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
      }}
    >
      <Box
        sx={{
          width: 'min(340px, calc(100vw - 32px))',
          height: '100%',
          px: 1.75,
          pt: 0.75,
          display: 'flex',
          flexDirection: 'column',
          '& .MuiListItemButton-root': {
            width: '100%',
            minHeight: 50,
            px: 1.5,
            borderRadius: 'var(--atlas-radius-surface)',
            '&:hover': { bgcolor: 'var(--page-background)' },
            '&.Mui-selected, &.Mui-selected:hover': {
              color: 'var(--atlas-forest)',
              bgcolor: 'var(--atlas-forest-soft)',
            },
          },
          '& .MuiListItemIcon-root': { minWidth: 34, color: 'inherit' },
          '& .MuiListItemText-primary': { typography: 'body2', fontWeight: 700 },
        }}
        component="nav"
        aria-label="Main navigation"
      >
        <Box sx={{ flex: 1, overflowY: 'auto' }}>
          <Stack direction="row" spacing={1} sx={{ minHeight: 62, alignItems: 'center' }}>
            <Box
              component="img"
              src={`${import.meta.env.BASE_URL}macromapper-mark.png`}
              alt=""
              sx={{ width: 30, height: 30 }}
            />
            <Typography
              variant="h5"
              sx={{ flex: 1, fontSize: 'clamp(1.125rem, 5.75vw, 1.4375rem)' }}
            >
              MacroMapper
            </Typography>
            <IconButton
              aria-label="close navigation"
              onClick={() => setOpen(false)}
              color="inherit"
            >
              <CloseIcon fontSize="small" />
            </IconButton>
          </Stack>
          <Divider />
          <List sx={{ pt: 1.75 }}>
            <ListItemButton
              component={Link}
              to="/diary"
              onClick={() => setOpen(false)}
              selected={isDiary}
              aria-current={isDiary ? 'page' : undefined}
            >
              <ListItemIcon>
                <RestaurantMenuIcon fontSize="small" />
              </ListItemIcon>
              <ListItemText primary="Meal Diary" />
            </ListItemButton>
            {accessToken && (
              <ListItemButton
                component={Link}
                to="/my-foods"
                onClick={() => setOpen(false)}
                selected={isMyFoods}
                aria-current={isMyFoods ? 'page' : undefined}
              >
                <ListItemIcon>
                  <BookmarksOutlinedIcon fontSize="small" />
                </ListItemIcon>
                <ListItemText primary="My Foods" />
              </ListItemButton>
            )}
          </List>
        </Box>
        {accessToken && (
          <NavigationDrawerFooter onOpenSettings={onOpenSettings} onPosted={() => setOpen(false)} />
        )}
      </Box>
    </GestureDrawer>
  );
}
