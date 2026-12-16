import SettingsIcon from '@mui/icons-material/TuneRounded';
import { Box, Divider, ListItemButton, ListItemIcon, ListItemText } from '@mui/material';
import FeedbackEntry from './FeedbackEntry';

export default function NavigationDrawerFooter({ onOpenSettings, lastIssue, onPosted }) {
  return (
    <Box sx={{ pb: 'max(14px, env(safe-area-inset-bottom))' }}>
      <Divider sx={{ mb: 1.25 }} />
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
