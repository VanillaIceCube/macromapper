import { useCallback, useEffect, useEffectEvent, useRef, useState } from 'react';

const MOBILE_MAX_WIDTH = 768;
const BROWSER_EDGE_PX = 24;
const INTENT_DISTANCE_PX = 12;
const DIRECTION_RATIO = 1.5;
const DRAWER_SWIPE_PX = 72;
export const REFRESH_PULL_PX = 84;
const IDLE_PULL = { pullDistance: 0, refreshReady: false };

const BLOCKED_START = [
  'a[href]',
  'button',
  'input',
  'textarea',
  'select',
  'label',
  'summary',
  '[contenteditable]:not([contenteditable="false"])',
  '[draggable="true"]',
  '[role="button"]',
  '[role="checkbox"]',
  '[role="dialog"]',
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
  const [pull, setPull] = useState(IDLE_PULL);
  const [isRefreshing, setIsRefreshing] = useState(false);

  const clearTouch = useCallback(() => {
    const gesture = touchRef.current;
    touchRef.current = null;
    setPull(IDLE_PULL);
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
    const blocked = target.closest?.(BLOCKED_START);
    if (blocked && !blocked.hasAttribute('data-page-gesture-start')) return;

    const touch = event.touches[0];
    const { scrolledDown, canScrollHorizontally } = getScrollState(target, surface);
    const withinBrowserEdge =
      touch.clientX <= BROWSER_EDGE_PX || touch.clientX >= window.innerWidth - BROWSER_EDGE_PX;
    const canOpenDrawer = Boolean(onOpenDrawer) && !withinBrowserEdge && !canScrollHorizontally;
    const canRefresh =
      Boolean(onRefresh) && refreshEnabled && !refreshingRef.current && !scrolledDown;
    if (canOpenDrawer || canRefresh) {
      touchRef.current = {
        x: touch.clientX,
        y: touch.clientY,
        id: touch.identifier,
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
      if (Math.hypot(x, y) < INTENT_DISTANCE_PX) return;
      if (gesture.canOpenDrawer && leftwardDistance >= Math.abs(y) * DIRECTION_RATIO) {
        gesture.action = 'drawer';
      } else if (gesture.canRefresh && y >= Math.abs(x) * DIRECTION_RATIO) {
        gesture.action = 'refresh';
      } else {
        cancelTouch();
        return;
      }
    }

    const pulling = gesture.action === 'refresh';
    if (!event.cancelable || (pulling && window.scrollY > 0)) {
      cancelTouch();
      return;
    }

    event.preventDefault();
    if (pulling) {
      const distance = Math.min(Math.max(y, 0), REFRESH_PULL_PX);
      gesture.ready = distance === REFRESH_PULL_PX && y >= Math.abs(x) * DIRECTION_RATIO;
      setPull({ pullDistance: distance, refreshReady: gesture.ready });
    } else {
      drawerGestureRef?.current?.reveal(Math.max(0, leftwardDistance));
      gesture.ready =
        leftwardDistance >= DRAWER_SWIPE_PX && leftwardDistance >= Math.abs(y) * DIRECTION_RATIO;
    }
  });

  const finishTouch = useEffectEvent(() => {
    const gesture = clearTouch();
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
    window.addEventListener('touchend', finishTouch, { passive: true });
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

  return { gestureRef, ...pull, isRefreshing };
}
