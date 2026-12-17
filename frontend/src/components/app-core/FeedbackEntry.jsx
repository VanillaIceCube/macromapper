import { useSessionGuard } from '../../hooks/authentication/useSession';
import { useSnackbar } from './AppSnackbar';
import RequestStatus from './RequestStatus';
import ChatBubbleIcon from '@mui/icons-material/ChatBubbleOutlineOutlined';
import CloseIcon from '@mui/icons-material/Close';
import { useEffect, useRef, useState } from 'react';
import {
  Box,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  IconButton,
  Link,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import {
  submitFeedback,
  loadFeedbackRepository,
  feedbackBoardUrl,
} from '../../services/feedback/feedbackClient';
import styles from './FeedbackEntry.module.css';

const descriptionLimit = 2000;
const counterThreshold = 1500;
const feedbackTypes = { general: 'General', bug: 'Bug', feature: 'Feature' };
const emptyDraft = { kind: 'general', description: '' };

const confirmationSx = {
  bgcolor: 'background.paper',
  color: 'text.primary',
  typography: 'body2',
  border: 1,
  borderColor: 'divider',
  borderRadius: '10px',
  boxShadow: 3,
  padding: '6px 6px 6px 16px',
  gap: '10px',
  '& .MuiAlert-icon': { color: 'primary.main', opacity: 1, m: 0, p: 0 },
  '& .MuiAlert-message': {
    display: 'flex',
    flexWrap: 'wrap',
    alignItems: 'center',
    columnGap: 1,
    overflow: 'visible',
    p: 0,
  },
  '& .MuiAlert-action': { p: 0, mr: 0 },
  '& .MuiIconButton-root': { width: 44, height: 44 },
  '& .MuiLink-root': {
    display: 'inline-flex',
    alignItems: 'center',
    minHeight: 44,
    color: 'primary.main',
    fontWeight: 600,
    textUnderlineOffset: '3px',
  },
};

export default function FeedbackEntry({ onPosted }) {
  const { showSnackbar, hideSnackbar } = useSnackbar();
  const isCurrentSession = useSessionGuard();
  const [repository, setRepository] = useState(null);
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState(emptyDraft);
  const [submission, setSubmission] = useState({ status: 'editing' });
  const descriptionInputRef = useRef(null);
  const { kind, description } = draft;
  const sending = submission.status === 'sending';
  const invalid = submission.status === 'invalid';

  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      const destination = await loadFeedbackRepository(controller.signal).catch(() => null);
      if (!controller.signal.aborted) setRepository(destination);
    }
    load();
    return () => controller.abort();
  }, []);

  function updateDraft(nextDraft) {
    setDraft(nextDraft);
    setSubmission({ status: 'editing' });
  }

  function close() {
    if (!sending) setOpen(false);
  }

  async function send(event) {
    event.preventDefault();
    if (sending) return;
    if (!description.trim()) {
      setSubmission({ status: 'invalid' });
      descriptionInputRef.current?.focus();
      return;
    }
    setSubmission({ status: 'sending' });
    try {
      const issueUrl = await submitFeedback({ kind, description, repository });
      if (!isCurrentSession()) return;
      setOpen(false);
      onPosted?.();
      showSnackbar(
        'success',
        <>
          Feedback posted.{' '}
          <Link href={issueUrl} target="_blank" rel="noreferrer">
            View issue
          </Link>
        </>,
        12000,
        confirmationSx,
      );
    } catch (err) {
      const error =
        err.message === 'rate-limit'
          ? 'Feedback limit reached. Your draft is here. Try again later.'
          : 'Couldn’t confirm the post. Your draft is here. Check GitHub before posting again.';
      setSubmission({ status: 'failed', error });
    }
  }

  if (!repository) return null;

  const remaining = descriptionLimit - description.length;
  const counter =
    description.length >= counterThreshold
      ? `${remaining} ${remaining === 1 ? 'character' : 'characters'} left`
      : undefined;

  return (
    <>
      <ListItemButton
        component="button"
        type="button"
        aria-haspopup="dialog"
        onClick={() => {
          hideSnackbar();
          updateDraft(emptyDraft);
          setOpen(true);
        }}
      >
        <ListItemIcon aria-hidden="true">
          <ChatBubbleIcon fontSize="small" />
        </ListItemIcon>
        <ListItemText primary="Send feedback" />
      </ListItemButton>
      <Dialog
        open={open}
        onClose={close}
        maxWidth={false}
        aria-labelledby="feedback-title"
        slotProps={{ paper: { className: `app-dialog ${styles.paper}` } }}
      >
        <header>
          <ChatBubbleIcon fontSize="small" />
          <DialogTitle id="feedback-title">Send feedback</DialogTitle>
          <IconButton
            color="inherit"
            aria-label="Close feedback"
            onClick={close}
            disabled={sending}
          >
            <CloseIcon fontSize="small" />
          </IconButton>
        </header>
        <Box component="form" className={styles.form} onSubmit={send} noValidate>
          <DialogContent className={styles.content}>
            <Stack spacing={2}>
              <Box role="group" aria-label="Feedback type" className={styles.kinds}>
                {Object.entries(feedbackTypes).map(([value, label]) => (
                  <Button
                    key={value}
                    type="button"
                    disableRipple
                    aria-pressed={kind === value}
                    disabled={sending}
                    onClick={() => updateDraft({ ...draft, kind: value })}
                  >
                    {label}
                  </Button>
                ))}
                {/* Clip the selected colors and labels together as the pill moves. */}
                <Box
                  aria-hidden="true"
                  className={styles.selection}
                  sx={{ typography: 'button' }}
                  style={{ '--index': Object.keys(feedbackTypes).indexOf(kind) }}
                >
                  {Object.values(feedbackTypes).map((label) => (
                    <span key={label}>{label}</span>
                  ))}
                </Box>
              </Box>
              <TextField
                label="Description"
                multiline
                minRows={3}
                maxRows={7}
                inputRef={descriptionInputRef}
                value={description}
                error={invalid}
                disabled={sending}
                helperText={invalid ? 'Enter a description.' : counter}
                slotProps={{
                  htmlInput: {
                    maxLength: descriptionLimit,
                    required: true,
                    'aria-description': 'Maximum 2,000 characters.',
                  },
                  formHelperText: {
                    sx: invalid
                      ? undefined
                      : { textAlign: 'end', fontVariantNumeric: 'tabular-nums' },
                  },
                }}
                onChange={(event) => updateDraft({ ...draft, description: event.target.value })}
              />
              <Typography
                id="feedback-destination"
                component="p"
                variant="caption"
                color="text.secondary"
              >
                Your feedback will be posted publicly on{' '}
                <Link href={feedbackBoardUrl(repository)} target="_blank" rel="noreferrer">
                  GitHub Issues
                </Link>
                .
              </Typography>
              {submission.error && <RequestStatus error>{submission.error}</RequestStatus>}
            </Stack>
          </DialogContent>
          <DialogActions className={styles.actions}>
            <Button
              aria-describedby="feedback-destination"
              type="submit"
              variant="contained"
              fullWidth
              disabled={sending}
            >
              {sending ? 'Posting…' : 'Post feedback'}
            </Button>
          </DialogActions>
        </Box>
      </Dialog>
    </>
  );
}
