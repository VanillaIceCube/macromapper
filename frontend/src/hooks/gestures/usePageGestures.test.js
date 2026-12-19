import { fireEvent, renderHook, waitFor } from '@testing-library/react';
import { REFRESH_PULL_PX, usePageGestures } from './usePageGestures';

beforeEach(() => {
  vi.stubGlobal('innerWidth', 390);
  vi.stubGlobal('navigator', { maxTouchPoints: 1 });
});

afterEach(() => vi.unstubAllGlobals());

function touch(x, y) {
  return { touches: [{ identifier: 1, clientX: x, clientY: y }] };
}

test('a cancelled pull resets and a failed refresh can be retried', async () => {
  const onRefresh = vi.fn().mockRejectedValueOnce(new Error('Offline')).mockResolvedValue();
  const { result } = renderHook(() => usePageGestures({ onRefresh }));
  const surface = document.createElement('main');
  result.current.gestureRef.current = surface;
  document.body.append(surface);
  try {
    const pull = () => {
      fireEvent.touchStart(surface, touch(180, 0));
      fireEvent.touchMove(surface, touch(180, REFRESH_PULL_PX));
      expect(result.current.refreshReady).toBe(true);
    };
    pull();
    fireEvent.touchCancel(surface);
    expect(result.current.isPulling).toBe(false);
    expect(onRefresh).not.toHaveBeenCalled();
    for (const attempt of [1, 2]) {
      pull();
      fireEvent.touchEnd(surface);
      expect(onRefresh).toHaveBeenCalledTimes(attempt);
      await waitFor(() => expect(result.current.isRefreshing).toBe(false));
    }
  } finally {
    surface.remove();
  }
});

test('leaves input and edge swipes alone and opens the drawer for a left swipe inside the page', () => {
  const onOpenDrawer = vi.fn();
  const { result } = renderHook(() => usePageGestures({ onOpenDrawer }));
  const surface = document.createElement('main');
  result.current.gestureRef.current = surface;
  const input = document.createElement('input');
  surface.append(input);
  document.body.append(surface);
  try {
    const swipe = (target, x) => {
      fireEvent.touchStart(target, touch(x, 100));
      fireEvent.touchMove(target, touch(x - 90, 100));
      fireEvent.touchEnd(target);
    };
    swipe(input, 220);
    swipe(surface, 385);
    expect(onOpenDrawer).not.toHaveBeenCalled();
    swipe(surface, 220);
    expect(onOpenDrawer).toHaveBeenCalledTimes(1);
  } finally {
    surface.remove();
  }
});
