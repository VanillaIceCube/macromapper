import { SwipeableDrawer, useMediaQuery } from '@mui/material';
import { useCallback, useEffect, useImperativeHandle, useRef, useState } from 'react';
import styles from './GestureDrawer.module.css';

const SETTLE_DURATION_MS = 180;

export default function GestureDrawer({
  gestureRef,
  open,
  ModalProps,
  transitionDuration,
  className,
  ...props
}) {
  const reduceMotion = useMediaQuery('(prefers-reduced-motion: reduce)');
  const rootRef = useRef(null);
  const dragRef = useRef(null);
  const settleTimerRef = useRef(null);
  const [previewActive, setPreviewActive] = useState(false);

  const positionDrawer = useCallback(() => {
    const root = rootRef.current;
    const drag = dragRef.current;
    if (!root || !drag) return;

    root.style.setProperty('--drawer-reveal-distance', `${drag.distance}px`);
    root.dataset.drawerReveal = drag.phase;
  }, []);

  const attachRoot = useCallback(
    (root) => {
      rootRef.current = root;
      positionDrawer();
    },
    [positionDrawer],
  );

  const clearPreview = useCallback(() => {
    window.clearTimeout(settleTimerRef.current);
    const root = rootRef.current;
    if (root) {
      delete root.dataset.drawerReveal;
      root.style.removeProperty('--drawer-reveal-distance');
      root.style.removeProperty('--drawer-reveal-duration');
    }
    dragRef.current = null;
    setPreviewActive(false);
  }, []);

  useImperativeHandle(
    gestureRef,
    () => ({
      reveal(distance) {
        if (open) return;
        if (dragRef.current?.phase !== 'tracking') {
          window.clearTimeout(settleTimerRef.current);
          setPreviewActive(true);
        }
        dragRef.current = { phase: 'tracking', distance };
        positionDrawer();
      },
      settle(shouldOpen) {
        const drag = dragRef.current;
        if (drag?.phase !== 'tracking') return;
        if (reduceMotion || !rootRef.current || (!shouldOpen && !drag.distance)) {
          clearPreview();
          return;
        }

        rootRef.current.style.setProperty('--drawer-reveal-duration', `${SETTLE_DURATION_MS}ms`);
        drag.phase = shouldOpen ? 'opening' : 'cancelling';
        positionDrawer();
        settleTimerRef.current = window.setTimeout(clearPreview, SETTLE_DURATION_MS + 32);
      },
    }),
    [clearPreview, open, positionDrawer, reduceMotion],
  );

  useEffect(() => () => window.clearTimeout(settleTimerRef.current), []);

  return (
    <SwipeableDrawer
      {...props}
      className={[styles.drawer, className].filter(Boolean).join(' ')}
      ref={attachRoot}
      open={open}
      inert={previewActive && !open ? true : undefined}
      ModalProps={{ ...ModalProps, keepMounted: previewActive || ModalProps?.keepMounted }}
      transitionDuration={previewActive ? 0 : transitionDuration}
    />
  );
}
