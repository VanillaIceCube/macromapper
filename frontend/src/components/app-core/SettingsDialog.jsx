import { useId, useLayoutEffect, useRef } from 'react';
import { Dialog, DialogContent, DialogTitle, IconButton } from '@mui/material';
import ArrowBackRounded from '@mui/icons-material/ArrowBackRounded';
import Close from '@mui/icons-material/Close';
import TuneRounded from '@mui/icons-material/TuneRounded';
import styles from './SettingsDialog.module.css';

// Measure the content separately from the frame whose height animates.
function observeContent(content) {
  if (!content || typeof ResizeObserver === 'undefined') return;
  const frame = content.parentElement;
  const updateHeight = () => {
    frame.style.height = `${content.getBoundingClientRect().height}px`;
  };
  updateHeight();
  const observer = new ResizeObserver(updateHeight);
  observer.observe(content);
  return () => observer.disconnect();
}

export default function SettingsDialog({
  open,
  title = 'Settings',
  onClose,
  onBack,
  returnFocusRef,
  onTransitionExited,
  children,
}) {
  const titleId = useId();
  const backButtonRef = useRef(null);
  const scrollRef = useRef(null);
  const isSubpage = Boolean(onBack);
  const previousSubpageRef = useRef(isSubpage);

  useLayoutEffect(() => {
    if (open && previousSubpageRef.current !== isSubpage) {
      if (scrollRef.current) scrollRef.current.scrollTop = 0;
      const target = isSubpage ? backButtonRef.current : returnFocusRef?.current;
      target?.focus({ preventScroll: true });
    }
    previousSubpageRef.current = isSubpage;
  }, [open, isSubpage, returnFocusRef]);

  return (
    <Dialog
      open={open}
      onClose={onBack ?? onClose}
      onTransitionExited={onTransitionExited}
      maxWidth={false}
      aria-labelledby={titleId}
      slotProps={{ paper: { className: `app-dialog ${styles.paper}` } }}
    >
      <header className={styles.header}>
        {isSubpage ? (
          <IconButton
            ref={backButtonRef}
            className={styles.headerButton}
            aria-label="Back to Settings"
            onClick={onBack}
          >
            <ArrowBackRounded fontSize="small" />
          </IconButton>
        ) : (
          <span className={styles.titleIcon} aria-hidden="true">
            <TuneRounded fontSize="small" />
          </span>
        )}
        <DialogTitle id={titleId} className={styles.title}>
          {title}
        </DialogTitle>
        {!isSubpage && (
          <IconButton className={styles.headerButton} aria-label="Close settings" onClick={onClose}>
            <Close fontSize="small" />
          </IconButton>
        )}
      </header>
      <div ref={scrollRef} className={styles.scroll}>
        <div className={styles.frame}>
          <DialogContent ref={observeContent} className={styles.content}>
            {children}
          </DialogContent>
        </div>
      </div>
    </Dialog>
  );
}
