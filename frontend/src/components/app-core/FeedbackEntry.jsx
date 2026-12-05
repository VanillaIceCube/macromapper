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

export default function FeedbackEntry() {
  const [open, setOpen] = useState(false);
  const [repository, setRepository] = useState(null);
  useEffect(() => {
    let active = true;
    loadFeedbackRepository()
      .then((value) => {
        if (active) setRepository(value);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);
  const [kind, setKind] = useState('general');
  const [description, setDescription] = useState('');
  const [status, setStatus] = useState('editing');
  const [error, setError] = useState('');
  const [invalid, setInvalid] = useState(false);
  const submissionIdRef = useRef(null);
  const sendingRef = useRef(false);
  const descriptionInputRef = useRef(null);
  const [issueUrl, setIssueUrl] = useState('');

  function close() {
    if (sendingRef.current) return;
    setOpen(false);
  }

  async function send(event) {
    event.preventDefault();
    if (sendingRef.current) return;
    if (!description.trim()) {
      setInvalid(true);
      descriptionInputRef.current?.focus();
      return;
    }
    sendingRef.current = true;
    setStatus('sending');
    setError('');
    try {
      submissionIdRef.current ??= crypto.randomUUID();
      setIssueUrl(
        await submitFeedback({
          submissionId: submissionIdRef.current,
          kind,
          description,
          repository,
        }),
      );
      setStatus('sent');
    } catch (err) {
      setStatus('editing');
      setError(
        err.message === 'rate-limit'
          ? 'Feedback limit reached. Your draft is here. Try again later.'
          : 'Couldn’t send feedback. Your draft is here. Try again.',
      );
    } finally {
      sendingRef.current = false;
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
          setKind('general');
          setDescription('');
          setInvalid(false);
          setError('');
          submissionIdRef.current = null;
          setIssueUrl('');
          setStatus('editing');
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
            disabled={status === 'sending'}
          >
            <CloseIcon />
          </IconButton>
        </Box>
        {status === 'sent' ? (
          <>
            <DialogContent className={styles.content}>
              <Alert severity="success" role="status">
                Feedback posted.{' '}
                <Link href={issueUrl} target="_blank" rel="noreferrer">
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
                  disabled={status === 'sending'}
                  onChange={(event) => {
                    setKind(event.target.value);
                    submissionIdRef.current = null;
                  }}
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
                  disabled={status === 'sending'}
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
                  onChange={(event) => {
                    setDescription(event.target.value);
                    setInvalid(false);
                    submissionIdRef.current = null;
                  }}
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
                {error && <Alert severity="error">{error}</Alert>}
              </Stack>
            </DialogContent>
            <DialogActions className={styles.actions}>
              <Button onClick={close} disabled={status === 'sending'}>
                Cancel
              </Button>
              <Button
                aria-describedby="feedback-destination"
                type="submit"
                variant="contained"
                disableElevation
                disabled={status === 'sending'}
              >
                {status === 'sending' ? 'Posting…' : 'Post Feedback'}
              </Button>
            </DialogActions>
          </Box>
        )}
      </Dialog>
    </>
  );
}
