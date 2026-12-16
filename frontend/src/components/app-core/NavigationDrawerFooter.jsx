import SettingsIcon from '@mui/icons-material/SettingsOutlined';
import { Box, Divider, ListItemButton, ListItemIcon, ListItemText } from '@mui/material';
import FeedbackEntry from './FeedbackEntry';

export default function NavigationDrawerFooter({ onOpenSettings, lastIssue, onPosted }) {
  return (
    <Box
      sx={{
        display: 'flex',
        flexDirection: 'column',
        flexShrink: 0,
        pb: 'env(safe-area-inset-bottom)',
        color: 'var(--surface-text)',
        '& > .MuiListItemButton-root': {
          minHeight: 52,
          mx: 1.5,
          px: 2,
          borderInlineStart: '1px solid transparent',
        },
        '& .MuiListItemIcon-root': { minWidth: 38, color: 'inherit' },
      }}
    >
      <Divider />
      <FeedbackEntry lastIssue={lastIssue} onPosted={onPosted} />
      <ListItemButton
        component="button"
        type="button"
        aria-haspopup="dialog"
        onClick={onOpenSettings}
      >
        <ListItemIcon>
          <SettingsIcon fontSize="small" />
        </ListItemIcon>
        <ListItemText primary="Settings" />
      </ListItemButton>
    </Box>
  );
}
