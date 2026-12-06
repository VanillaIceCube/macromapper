import ChatBubbleIcon from '@mui/icons-material/ChatBubbleOutlineOutlined';
import CloseIcon from '@mui/icons-material/Close';
import { useEffect, useRef, useState } from 'react';
import {
  Alert,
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
  MenuItem,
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

const emptyDraft = { kind: 'general', description: '' };

export default function FeedbackEntry() {
  const [repository, setRepository] = useState(null);
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState(emptyDraft);
  const [submission, setSubmission] = useState({ status: 'editing' });
  const submissionIdRef = useRef(null);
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
    // The backend rejects a reused submission ID if the draft has changed.
    submissionIdRef.current = null;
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
      submissionIdRef.current ??= crypto.randomUUID();
      const issueUrl = await submitFeedback({
        submissionId: submissionIdRef.current,
        kind,
        description,
        repository,
      });
      setSubmission({ status: 'sent', issueUrl });
    } catch (err) {
      const error =
        err.message === 'rate-limit'
          ? 'Feedback limit reached. Your draft is here. Try again later.'
          : 'Couldn’t send feedback. Your draft is here. Try again.';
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
        slotProps={{ paper: { className: styles.paper } }}
      >
        <Box className={styles.header}>
          <DialogTitle className={styles.title} id="feedback-title">
            Send feedback
          </DialogTitle>
          <IconButton
            className={styles.closeButton}
            aria-label="Close feedback"
            onClick={close}
            disabled={sending}
          >
            <CloseIcon />
          </IconButton>
        </Box>
        {submission.status === 'sent' ? (
          <>
            <DialogContent className={styles.content}>
              <Alert severity="success" role="status">
                Feedback posted.{' '}
                <Link href={submission.issueUrl} target="_blank" rel="noreferrer">
                  View your issue
                </Link>
              </Alert>
            </DialogContent>
            <DialogActions className={styles.actions}>
              <Button onClick={close} autoFocus>
                Done
              </Button>
            </DialogActions>
          </>
        ) : (
          <Box component="form" className={styles.form} onSubmit={send} noValidate>
            <DialogContent className={styles.content}>
              <Stack spacing={2}>
                <TextField
                  select
                  label="Feedback Type"
                  value={kind}
                  disabled={sending}
                  onChange={(event) => updateDraft({ ...draft, kind: event.target.value })}
                >
                  <MenuItem value="general">General Feedback</MenuItem>
                  <MenuItem value="bug">Bug Report</MenuItem>
                  <MenuItem value="feature">Feature Request</MenuItem>
                </TextField>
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
                {submission.error && <Alert severity="error">{submission.error}</Alert>}
              </Stack>
            </DialogContent>
            <DialogActions className={styles.actions}>
              <Button onClick={close} disabled={sending}>
                Cancel
              </Button>
              <Button
                aria-describedby="feedback-destination"
                type="submit"
                variant="contained"
                disableElevation
                disabled={sending}
              >
                {sending ? 'Posting…' : 'Post Feedback'}
              </Button>
            </DialogActions>
          </Box>
        )}
      </Dialog>
    </>
  );
}
