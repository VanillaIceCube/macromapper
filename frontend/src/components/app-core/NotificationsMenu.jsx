import { useSnackbar } from './AppSnackbar';
import RequestStatus from './RequestStatus';
import MarkEmailReadOutlined from '@mui/icons-material/MarkEmailReadOutlined';
import DeleteOutlined from '@mui/icons-material/DeleteOutlined';
import NotificationsIcon from '@mui/icons-material/Notifications';
import {
  Badge,
  Box,
  Button,
  Divider,
  IconButton,
  List,
  ListItem,
  ListItemButton,
  ListItemText,
  Popover,
  Stack,
  Tooltip,
  Typography,
} from '@mui/material';
import { useId, useState } from 'react';
import { useNavigate } from 'react-router';
import useNotifications from '../../hooks/notifications/useNotifications';
import { useSessionGuard } from '../../hooks/authentication/useSession';
import { getResponseErrorMessage } from '../../services/http/apiResponse';
import * as notificationApi from '../../services/notifications/notificationApiClient';
import styles from './NotificationsMenu.module.css';

export default function NotificationsMenu() {
  const navigate = useNavigate();
  const isCurrentSession = useSessionGuard();
  const panelId = useId();
  const { showSnackbar } = useSnackbar();
  const [failedAction, setFailedAction] = useState(null);
  const [notificationAnchorEl, setNotificationAnchorEl] = useState(null);
  const {
    notifications,
    notificationsLoading,
    notificationError,
    actionPending,
    pendingIds,
    unreadCount,
    loadNotifications,
    markRead,
    clearNotification,
    markAllRead,
    clearAll,
  } = useNotifications(notificationApi, getResponseErrorMessage);

  async function perform(action) {
    setFailedAction(null);
    const success = await action();
    if (!success && isCurrentSession()) setFailedAction(() => action);
  }

  async function openNotification(notification) {
    const success = await markRead(notification);
    if (success && isCurrentSession() && notification.target_path) {
      setNotificationAnchorEl(null);
      navigate(notification.target_path);
    }
    return success;
  }

  async function clearInbox() {
    const success = await clearAll();
    if (success && isCurrentSession()) {
      setNotificationAnchorEl(null);
      showSnackbar('success', 'Notifications cleared.');
    }
    return success;
  }

  return (
    <>
      <IconButton
        size="large"
        color="inherit"
        aria-label="notifications"
        aria-expanded={Boolean(notificationAnchorEl)}
        aria-controls={notificationAnchorEl ? panelId : undefined}
        onClick={(event) => setNotificationAnchorEl(event.currentTarget)}
        sx={{ color: 'var(--surface-text)', '&:hover': { bgcolor: 'var(--atlas-mineral-soft)' } }}
      >
        <Badge badgeContent={unreadCount} color="secondary">
          <NotificationsIcon />
        </Badge>
      </IconButton>
      <Popover
        id={panelId}
        anchorEl={notificationAnchorEl}
        open={Boolean(notificationAnchorEl)}
        onClose={() => setNotificationAnchorEl(null)}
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
              width: { xs: 320, sm: 380 },
              maxWidth: 'calc(100vw - 24px)',
            },
          },
        }}
      >
        <Box sx={{ p: 1.5 }}>
          <Stack
            direction="row"
            sx={{
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: 1,
            }}
          >
            <Typography variant="subtitle1" sx={{ fontWeight: 'bold' }}>
              Notifications
            </Typography>
            {notifications.length > 0 && (
              <Button
                size="small"
                disabled={actionPending || pendingIds.size > 0}
                sx={{ color: 'var(--atlas-forest-dark)', fontWeight: 'bold' }}
                onClick={() => perform(unreadCount > 0 ? markAllRead : clearInbox)}
              >
                {unreadCount > 0 ? 'Mark all read' : 'Clear all'}
              </Button>
            )}
          </Stack>
          <Divider sx={{ my: 1 }} />
          {notificationsLoading && <RequestStatus>Loading notifications…</RequestStatus>}
          {!notificationsLoading && notificationError && (
            <RequestStatus
              onRetry={failedAction ? () => perform(failedAction) : loadNotifications}
              disabled={actionPending || pendingIds.size > 0}
            >
              <Box sx={{ textWrap: 'balance' }}>{notificationError}</Box>
            </RequestStatus>
          )}
          {!notificationsLoading && !notificationError && notifications.length === 0 && (
            <Typography variant="body2">No notifications yet.</Typography>
          )}
          {notifications.length > 0 && (
            <List dense disablePadding sx={{ maxHeight: 360, overflowY: 'auto', mt: 1 }}>
              {notifications.map((notification, index) => (
                <ListItem
                  key={notification.id}
                  disablePadding
                  divider={index < notifications.length - 1}
                >
                  <ListItemButton
                    disabled={actionPending || pendingIds.has(notification.id)}
                    onClick={() => perform(() => openNotification(notification))}
                    className={styles.row}
                    data-unread={!notification.is_read || undefined}
                  >
                    <ListItemText
                      primary={
                        notification.is_read ? notification.title : `Unread · ${notification.title}`
                      }
                      secondary={notification.message}
                    />
                  </ListItemButton>
                  <Tooltip title={notification.is_read ? 'Delete notification' : 'Mark as read'}>
                    <IconButton
                      aria-label={
                        notification.is_read
                          ? `Delete notification: ${notification.title}`
                          : `Mark as read: ${notification.title}`
                      }
                      disabled={actionPending || pendingIds.has(notification.id)}
                      size="small"
                      onClick={() =>
                        notification.is_read
                          ? perform(() => clearNotification(notification.id))
                          : perform(() => markRead(notification))
                      }
                      className={styles.action}
                    >
                      {notification.is_read ? (
                        <DeleteOutlined fontSize="small" />
                      ) : (
                        <MarkEmailReadOutlined fontSize="small" />
                      )}
                    </IconButton>
                  </Tooltip>
                </ListItem>
              ))}
            </List>
          )}
        </Box>
      </Popover>
    </>
  );
}
