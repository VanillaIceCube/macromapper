import { useCallback, useEffect, useEffectEvent, useRef, useState } from 'react';

const MOBILE_MAX_WIDTH = 768;
const BROWSER_EDGE_PX = 24;
const INTENT_DISTANCE_PX = 6;
const TAP_TOLERANCE_PX = 10;
const DIRECTION_DECISION_PX = 24;
const DIRECTION_RATIO = 1.35;
const DRAWER_SWIPE_PX = 60;
export const REFRESH_PULL_PX = 56;

const TAP_TARGET = 'button, [role="button"], label[data-page-gesture-start]';
const BLOCKED_START = [
  'a[href]',
  'input',
  'textarea',
  'select',
  'label:not([data-page-gesture-start])',
  'summary',
  '[contenteditable]:not([contenteditable="false"])',
  '[draggable="true"]',
  '[role="alertdialog"]',
  '[role="checkbox"]',
  '[role="combobox"]',
  '[role="dialog"]',
  '[role="listbox"]',
  '[role="menu"]',
  '[role="slider"]',
  '[role="switch"]',
  '[data-page-gestures-ignore]',
].join(',');

function isMobileTouchViewport() {
  return window.innerWidth <= MOBILE_MAX_WIDTH && navigator.maxTouchPoints > 0;
}

function getScrollState(target, surface) {
  let scrolledDown = window.scrollY > 0;
  let canScrollHorizontally = false;
  for (
    let element = target;
    element && surface.contains(element);
    element = element.parentElement
  ) {
    scrolledDown ||= element.scrollTop > 0;
    if (element.scrollWidth > element.clientWidth) {
      canScrollHorizontally ||= /auto|scroll/.test(getComputedStyle(element).overflowX);
    }
  }
  return { scrolledDown, canScrollHorizontally };
}

export function usePageGestures({
  active = true,
  enabled = true,
  refreshEnabled = true,
  onOpenDrawer,
  drawerGestureRef,
  onRefresh,
}) {
  const gestureRef = useRef(null);
  const touchRef = useRef(null);
  const refreshingRef = useRef(false);
  const [pullPhase, setPullPhase] = useState('idle');
  const [isRefreshing, setIsRefreshing] = useState(false);

  const clearTouch = useCallback(() => {
    const gesture = touchRef.current;
    touchRef.current = null;
    if (gesture?.action === 'refresh') {
      gesture.surface.style.removeProperty('--page-pull-progress');
      setPullPhase('idle');
    }
    return gesture;
  }, []);

  const cancelTouch = useCallback(() => {
    if (clearTouch()?.action === 'drawer') drawerGestureRef?.current?.settle(false);
  }, [clearTouch, drawerGestureRef]);

  const startTouch = useEffectEvent((event) => {
    cancelTouch();
    const surface = gestureRef.current;
    const target = event.target;
    if (!enabled || !surface?.contains(target) || !isMobileTouchViewport()) return;
    if (event.defaultPrevented || event.touches.length !== 1) return;
    if (target.closest?.(BLOCKED_START)) return;

    const touch = event.touches[0];
    const { scrolledDown, canScrollHorizontally } = getScrollState(target, surface);
    const withinBrowserEdge =
      touch.clientX <= BROWSER_EDGE_PX || touch.clientX >= window.innerWidth - BROWSER_EDGE_PX;
    const canOpenDrawer = Boolean(onOpenDrawer) && !withinBrowserEdge && !canScrollHorizontally;
    const canRefresh =
      Boolean(onRefresh) && refreshEnabled && !refreshingRef.current && !scrolledDown;
    if (canOpenDrawer || canRefresh) {
      touchRef.current = {
        surface,
        x: touch.clientX,
        y: touch.clientY,
        id: touch.identifier,
        startedOnTapTarget: Boolean(target.closest?.(TAP_TARGET)),
        canOpenDrawer,
        canRefresh,
        action: null,
        ready: false,
      };
    }
  });

  const moveTouch = useEffectEvent((event) => {
    const gesture = touchRef.current;
    if (!gesture) return;
    const touch = event.touches[0];
    if (
      !enabled ||
      event.defaultPrevented ||
      event.touches.length !== 1 ||
      touch.identifier !== gesture.id
    ) {
      cancelTouch();
      return;
    }
    const x = touch.clientX - gesture.x;
    const y = touch.clientY - gesture.y;
    const leftwardDistance = -x;

    if (!gesture.action) {
      const distance = Math.max(Math.abs(x), Math.abs(y));
      if (distance < INTENT_DISTANCE_PX) return;
      // Leave small movements on a control available for the browser's native click.
      if (gesture.startedOnTapTarget && distance <= TAP_TOLERANCE_PX) return;
      const horizontal = Math.abs(x) >= Math.abs(y) * DIRECTION_RATIO;
      const vertical = Math.abs(y) >= Math.abs(x) * DIRECTION_RATIO;
      if (gesture.canOpenDrawer && horizontal && leftwardDistance > 0) {
        gesture.action = 'drawer';
      } else if (gesture.canRefresh && vertical && y > 0) {
        gesture.action = 'refresh';
      } else {
        // A small diagonal start can resolve into a clear direction on the next move.
        if (horizontal || vertical || distance >= DIRECTION_DECISION_PX) cancelTouch();
        return;
      }
    }

    const pulling = gesture.action === 'refresh';
    // Chrome can take over scrolling during tap tolerance or a diagonal start.
    // At the top we can still track a pull without cancelling the native move.
    const pageScrolled = pulling && window.scrollY > 0;
    const nativeSwipe = gesture.action === 'drawer' && !event.cancelable;
    if (pageScrolled || nativeSwipe) {
      cancelTouch();
      return;
    }

    if (event.cancelable) event.preventDefault();
    if (pulling) {
      const progress = Math.min(Math.max(y / REFRESH_PULL_PX, 0), 1);
      gesture.ready = progress === 1 && y >= Math.abs(x);
      // Keep per-move updates out of React so boards and meal charts can stay still.
      gesture.surface.style.setProperty('--page-pull-progress', String(progress));
      setPullPhase(gesture.ready ? 'ready' : progress > 0 ? 'pulling' : 'idle');
    } else {
      drawerGestureRef?.current?.reveal(Math.max(0, leftwardDistance));
      gesture.ready = leftwardDistance >= DRAWER_SWIPE_PX && leftwardDistance >= Math.abs(y);
    }
  });

  const finishTouch = useEffectEvent((event) => {
    const gesture = clearTouch();
    // A claimed drag can end on its starting button after reversing direction.
    if (gesture?.action && event.cancelable) event.preventDefault();
    if (gesture?.action === 'drawer') {
      const shouldOpen = enabled && gesture.ready;
      drawerGestureRef?.current?.settle(shouldOpen);
      if (!shouldOpen) return;

      const focusedControl = document.activeElement;
      if (
        focusedControl instanceof HTMLElement &&
        focusedControl.matches('button, a[href], input[type="checkbox"], [role="button"]')
      ) {
        const { top, bottom } = focusedControl.getBoundingClientRect();
        // Restoring focus to an offscreen control would scroll the page when the drawer closes.
        if (bottom < 0 || top >= window.innerHeight) focusedControl.blur();
      }
      onOpenDrawer?.();
      return;
    }
    if (!enabled || !gesture?.ready || !onRefresh || !refreshEnabled || refreshingRef.current)
      return;

    refreshingRef.current = true;
    setIsRefreshing(true);
    async function refresh() {
      try {
        await onRefresh();
      } catch {
        // The page reports the error. The indicator settles on either outcome.
      } finally {
        refreshingRef.current = false;
        setIsRefreshing(false);
      }
    }
    void refresh();
  });

  useEffect(() => {
    if (!active || !enabled) cancelTouch();
  }, [active, cancelTouch, enabled]);

  const suppressNativeRefresh = active && Boolean(onRefresh);
  useEffect(() => {
    if (!suppressNativeRefresh) return;
    const root = document.documentElement;
    const previous = root.style.overscrollBehaviorY;
    // Only take over vertical overscroll. The browser still owns edge navigation.
    function updateOverscroll() {
      root.style.overscrollBehaviorY = isMobileTouchViewport() ? 'none' : previous;
    }
    updateOverscroll();
    window.addEventListener('resize', updateOverscroll);
    return () => {
      window.removeEventListener('resize', updateOverscroll);
      root.style.overscrollBehaviorY = previous;
    };
  }, [suppressNativeRefresh]);

  useEffect(() => {
    if (!active) return;
    const drawer = drawerGestureRef?.current;
    window.addEventListener('touchstart', startTouch, { passive: true });
    window.addEventListener('touchmove', moveTouch, { passive: false });
    window.addEventListener('touchend', finishTouch, { passive: false });
    window.addEventListener('touchcancel', cancelTouch, { passive: true });
    return () => {
      window.removeEventListener('touchstart', startTouch);
      window.removeEventListener('touchmove', moveTouch);
      window.removeEventListener('touchend', finishTouch);
      window.removeEventListener('touchcancel', cancelTouch);
      if (touchRef.current?.action === 'drawer') {
        touchRef.current = null;
        drawer?.settle(false);
      }
    };
  }, [active, cancelTouch, drawerGestureRef]);

  return {
    gestureRef,
    isPulling: pullPhase !== 'idle',
    refreshReady: pullPhase === 'ready',
    isRefreshing,
  };
}
