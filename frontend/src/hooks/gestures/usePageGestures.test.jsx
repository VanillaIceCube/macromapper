import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { REFRESH_PULL_PX, usePageGestures } from './usePageGestures';
function setTouchViewport({ width = 375, maxTouchPoints = 1, scrollY = 0 } = {}) {
  Object.defineProperty(window, 'innerWidth', {
    configurable: true,
    value: width,
  });
  Object.defineProperty(navigator, 'maxTouchPoints', {
    configurable: true,
    value: maxTouchPoints,
  });
  Object.defineProperty(window, 'scrollY', {
    configurable: true,
    value: scrollY,
  });
}
function touchEvent(type, { target = screen.getByTestId('gesture-surface'), x = 100, y = 0 } = {}) {
  const event = new Event(type, {
    bubbles: true,
    cancelable: true,
  });
  Object.defineProperty(event, 'target', {
    configurable: true,
    value: target,
  });
  Object.defineProperty(event, 'touches', {
    configurable: true,
    value:
      type === 'touchend' || type === 'touchcancel'
        ? []
        : [
            {
              clientX: x,
              clientY: y,
            },
          ],
  });
  vi.spyOn(event, 'preventDefault');
  return event;
}
function PullHarness({
  enabled = true,
  active = true,
  onRefresh,
  onOpenDrawer,
  drawerGestureRef,
  onActivate,
}) {
  const { gestureRef, isRefreshing, isPulling, refreshReady } = usePageGestures({
    enabled,
    active,
    onRefresh,
    onOpenDrawer,
    drawerGestureRef,
  });
  return (
    <div ref={gestureRef} data-testid="gesture-surface">
      <span data-testid="pulling">{isPulling ? 'pulling' : 'idle'}</span>
      <span data-testid="ready">{refreshReady ? 'ready' : 'idle'}</span>
      <span data-testid="refreshing">{isRefreshing ? 'refreshing' : 'idle'}</span>
      <input aria-label="name" />
      <button type="button" onClick={onActivate}>
        <svg data-testid="action-icon" aria-hidden="true" />
        Open item
      </button>
      <div role="button" tabIndex={0}>
        Custom action
      </div>
      <label htmlFor="checklist-item" data-page-gesture-start>
        Checklist item
      </label>
      <input id="checklist-item" type="checkbox" />
      <div data-page-gestures-ignore>
        <button type="button">Drag handle</button>
      </div>
      <div draggable="true">
        <button type="button">Draggable action</button>
      </div>
      <div role="menu">
        <button type="button">Menu action</button>
      </div>
      <div role="dialog">
        <button type="button">Dialog action</button>
      </div>
    </div>
  );
}
describe('usePageGestures', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    setTouchViewport();
  });
  function pull(type = 'touchend') {
    window.dispatchEvent(touchEvent('touchstart'));
    window.dispatchEvent(touchEvent('touchmove', { y: 90 }));
    window.dispatchEvent(touchEvent(type));
  }

  test('cancelled gestures never refresh and restore the indicator', () => {
    const onRefresh = vi.fn();
    render(<PullHarness onRefresh={onRefresh} />);
    act(() => pull('touchcancel'));
    expect(onRefresh).not.toHaveBeenCalled();
    expect(screen.getByTestId('pulling')).toHaveTextContent('idle');
    expect(
      screen.getByTestId('gesture-surface').style.getPropertyValue('--page-pull-progress'),
    ).toBe('');
  });

  test.each(['reject', 'throw'])(
    'settles a refresh that fails via %s, and allows retry',
    async (failure) => {
      const onRefresh = vi.fn(() => {
        if (failure === 'throw') throw new Error('fixture');
        return Promise.reject(new Error('fixture'));
      });
      render(<PullHarness onRefresh={onRefresh} />);
      await act(async () => pull());
      expect(screen.getByTestId('refreshing')).toHaveTextContent('idle');
      await act(async () => pull());
      expect(onRefresh).toHaveBeenCalledTimes(2);
    },
  );

  test('ignores another pull while a refresh is pending', async () => {
    let resolve;
    const onRefresh = vi.fn(
      () =>
        new Promise((done) => {
          resolve = done;
        }),
    );
    render(<PullHarness onRefresh={onRefresh} />);
    act(() => {
      pull();
      pull();
    });
    expect(onRefresh).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId('pulling')).toHaveTextContent('idle');
    await act(async () => resolve());
  });

  test('an active gesture surface keeps native overscroll suppressed during a refresh', async () => {
    let resolve;
    const onRefresh = vi.fn(
      () =>
        new Promise((done) => {
          resolve = done;
        }),
    );
    const previous = document.documentElement.style.overscrollBehaviorY;
    const view = render(<PullHarness onRefresh={onRefresh} />);
    act(() => pull());
    view.rerender(<PullHarness enabled={false} onRefresh={onRefresh} />);
    expect(document.documentElement.style.overscrollBehaviorY).toBe('none');
    await act(async () => resolve());
    expect(document.documentElement.style.overscrollBehaviorY).toBe('none');
    view.unmount();
    expect(document.documentElement.style.overscrollBehaviorY).toBe(previous);
  });

  test('leaving a route restores overscroll even if its refresh is pending', async () => {
    let resolve;
    const onRefresh = vi.fn(
      () =>
        new Promise((done) => {
          resolve = done;
        }),
    );
    const previous = document.documentElement.style.overscrollBehaviorY;
    const view = render(<PullHarness onRefresh={onRefresh} />);
    act(() => pull());
    view.rerender(<PullHarness active={false} onRefresh={onRefresh} />);
    expect(document.documentElement.style.overscrollBehaviorY).toBe(previous);
    act(() => pull());
    expect(onRefresh).toHaveBeenCalledTimes(1);
    await act(async () => resolve());
  });

  test('leaves regular scrolling in a nested scroller alone', () => {
    const onRefresh = vi.fn();
    render(<PullHarness onRefresh={onRefresh} />);
    const target = screen.getByTestId('pulling');
    target.scrollTop = 10;
    const move = touchEvent('touchmove', { target, y: 90 });
    act(() => {
      window.dispatchEvent(touchEvent('touchstart', { target }));
      window.dispatchEvent(move);
      window.dispatchEvent(touchEvent('touchend'));
    });
    expect(move.preventDefault).not.toHaveBeenCalled();
    expect(onRefresh).not.toHaveBeenCalled();
  });

  test('disabling mid-gesture cancels it and blocks competing native refresh', () => {
    const onRefresh = vi.fn();
    const previous = document.documentElement.style.overscrollBehaviorY;
    const view = render(<PullHarness onRefresh={onRefresh} />);
    expect(document.documentElement.style.overscrollBehaviorY).toBe('none');
    act(() => {
      window.dispatchEvent(touchEvent('touchstart'));
      window.dispatchEvent(touchEvent('touchmove', { y: 90 }));
    });
    view.rerender(<PullHarness enabled={false} onRefresh={onRefresh} />);
    act(() => window.dispatchEvent(touchEvent('touchend')));
    expect(onRefresh).not.toHaveBeenCalled();
    expect(screen.getByTestId('pulling')).toHaveTextContent('idle');
    expect(document.documentElement.style.overscrollBehaviorY).toBe('none');
    view.unmount();
    expect(document.documentElement.style.overscrollBehaviorY).toBe(previous);
  });
  test('tracks pull distance and refreshes after the threshold is reached', async () => {
    let resolveRefresh;
    const onRefresh = vi.fn(
      () =>
        new Promise((resolve) => {
          resolveRefresh = resolve;
        }),
    );
    render(<PullHarness onRefresh={onRefresh} />);
    act(() => {
      window.dispatchEvent(
        touchEvent('touchstart', {
          y: 0,
        }),
      );
      window.dispatchEvent(
        touchEvent('touchmove', {
          y: 90,
        }),
      );
      window.dispatchEvent(touchEvent('touchend'));
    });
    expect(screen.getByTestId('pulling')).toHaveTextContent('idle');
    expect(onRefresh).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId('refreshing')).toHaveTextContent('refreshing');
    await act(async () => {
      resolveRefresh();
    });
    await waitFor(() => {
      expect(screen.getByTestId('refreshing')).toHaveTextContent('idle');
    });
  });
  test('does not refresh below the threshold', () => {
    const onRefresh = vi.fn();
    render(<PullHarness onRefresh={onRefresh} />);
    act(() => {
      window.dispatchEvent(
        touchEvent('touchstart', {
          y: 0,
        }),
      );
      window.dispatchEvent(
        touchEvent('touchmove', {
          y: 40,
        }),
      );
      window.dispatchEvent(touchEvent('touchend'));
    });
    expect(onRefresh).not.toHaveBeenCalled();
  });
  test('ignores gestures from interactive controls', () => {
    const onRefresh = vi.fn();
    render(<PullHarness onRefresh={onRefresh} />);
    const input = screen.getByLabelText('name');
    act(() => {
      input.dispatchEvent(
        touchEvent('touchstart', {
          target: input,
          y: 0,
        }),
      );
      window.dispatchEvent(
        touchEvent('touchmove', {
          y: 90,
        }),
      );
      window.dispatchEvent(touchEvent('touchend'));
    });
    expect(onRefresh).not.toHaveBeenCalled();
  });
  test.each(['Open item', 'action-icon', 'Custom action'])(
    'claims drawer swipes and refresh pulls starting on %s',
    async (name) => {
      const onRefresh = vi.fn();
      const onOpenDrawer = vi.fn();
      render(<PullHarness onRefresh={onRefresh} onOpenDrawer={onOpenDrawer} />);
      const target =
        name === 'action-icon' ? screen.getByTestId(name) : screen.getByRole('button', { name });

      for (const movement of [{ x: 30 }, { y: REFRESH_PULL_PX }]) {
        const move = touchEvent('touchmove', { ...movement, target });
        const release = touchEvent('touchend', { target });
        await act(async () => {
          target.dispatchEvent(touchEvent('touchstart', { target }));
          target.dispatchEvent(move);
          target.dispatchEvent(release);
        });
        expect(move.defaultPrevented).toBe(true);
        expect(release.defaultPrevented).toBe(true);
      }

      expect(onOpenDrawer).toHaveBeenCalledOnce();
      expect(onRefresh).toHaveBeenCalledOnce();
    },
  );

  test.each([
    ['button', () => screen.getByRole('button', { name: 'Open item' })],
    ['nested icon', () => screen.getByTestId('action-icon')],
    ['ARIA button', () => screen.getByRole('button', { name: 'Custom action' })],
    ['opted-in checkbox label', () => screen.getByText('Checklist item')],
  ])('keeps moves and releases native within 10 pixels of a %s', (_name, getTarget) => {
    const onRefresh = vi.fn();
    const onOpenDrawer = vi.fn();
    const drawer = { reveal: vi.fn(), settle: vi.fn() };
    render(
      <PullHarness
        onRefresh={onRefresh}
        onOpenDrawer={onOpenDrawer}
        drawerGestureRef={{ current: drawer }}
      />,
    );
    const target = getTarget();

    for (const movement of [{ x: 90 }, { y: 10 }]) {
      const move = touchEvent('touchmove', { ...movement, target });
      const release = touchEvent('touchend', { target });
      act(() => {
        target.dispatchEvent(touchEvent('touchstart', { target }));
        target.dispatchEvent(move);
        target.dispatchEvent(release);
      });
      expect(move.defaultPrevented).toBe(false);
      expect(release.defaultPrevented).toBe(false);
    }

    expect(screen.getByTestId('pulling')).toHaveTextContent('idle');
    expect(drawer.reveal).not.toHaveBeenCalled();
    expect(onOpenDrawer).not.toHaveBeenCalled();
    expect(onRefresh).not.toHaveBeenCalled();
  });

  test('allows touch taps and keyboard activation on an ordinary button', async () => {
    const onActivate = vi.fn();
    const onRefresh = vi.fn();
    const onOpenDrawer = vi.fn();
    const user = userEvent.setup();
    render(
      <PullHarness onActivate={onActivate} onRefresh={onRefresh} onOpenDrawer={onOpenDrawer} />,
    );
    const target = screen.getByRole('button', { name: 'Open item' });
    const release = touchEvent('touchend', { target });
    act(() => {
      target.dispatchEvent(touchEvent('touchstart', { target }));
      target.dispatchEvent(touchEvent('touchmove', { x: 90, target }));
      target.dispatchEvent(release);
    });
    expect(release.defaultPrevented).toBe(false);
    await user.click(target);
    await user.keyboard('{Enter}');
    expect(onActivate).toHaveBeenCalledTimes(2);
    expect(onOpenDrawer).not.toHaveBeenCalled();
    expect(onRefresh).not.toHaveBeenCalled();
  });

  test.each(['Drag handle', 'Draggable action', 'Menu action', 'Dialog action'])(
    'respects a blocked ancestor of %s',
    (name) => {
      const onRefresh = vi.fn();
      const onOpenDrawer = vi.fn();
      render(<PullHarness onRefresh={onRefresh} onOpenDrawer={onOpenDrawer} />);
      const target = screen.getByRole('button', { name });

      for (const movement of [{ x: 30 }, { y: REFRESH_PULL_PX }]) {
        const move = touchEvent('touchmove', { ...movement, target });
        const release = touchEvent('touchend', { target });
        act(() => {
          target.dispatchEvent(touchEvent('touchstart', { target }));
          target.dispatchEvent(move);
          target.dispatchEvent(release);
        });
        expect(move.defaultPrevented).toBe(false);
        expect(release.defaultPrevented).toBe(false);
      }
      expect(onOpenDrawer).not.toHaveBeenCalled();
      expect(onRefresh).not.toHaveBeenCalled();
    },
  );

  test.each([
    ['left swipe', { x: 89 }],
    ['downward pull', { y: 11 }],
  ])('suppresses activation when a claimed %s reverses back to its button', (_name, movement) => {
    const onOpenDrawer = vi.fn();
    const onRefresh = vi.fn();
    render(<PullHarness onOpenDrawer={onOpenDrawer} onRefresh={onRefresh} />);
    const target = screen.getByRole('button', { name: 'Open item' });
    const move = touchEvent('touchmove', { ...movement, target });
    const release = touchEvent('touchend', { target });
    act(() => {
      target.dispatchEvent(touchEvent('touchstart', { target }));
      target.dispatchEvent(move);
      target.dispatchEvent(touchEvent('touchmove', { target }));
      target.dispatchEvent(release);
    });
    expect(move.defaultPrevented).toBe(true);
    expect(release.defaultPrevented).toBe(true);
    expect(onOpenDrawer).not.toHaveBeenCalled();
    expect(onRefresh).not.toHaveBeenCalled();
  });

  test.each([
    [REFRESH_PULL_PX - 1, false],
    [REFRESH_PULL_PX, true],
    [REFRESH_PULL_PX + 1, true],
  ])(
    'a pull of %i CSS pixels uses the same decision for readiness and release',
    async (y, ready) => {
      const onRefresh = vi.fn();
      render(<PullHarness onRefresh={onRefresh} />);
      act(() => {
        window.dispatchEvent(touchEvent('touchstart'));
        window.dispatchEvent(touchEvent('touchmove', { y }));
      });
      expect(screen.getByTestId('ready')).toHaveTextContent(ready ? 'ready' : 'idle');
      await act(async () => window.dispatchEvent(touchEvent('touchend')));
      expect(onRefresh).toHaveBeenCalledTimes(Number(ready));
    },
  );

  test('backing below the threshold removes readiness and cancels the refresh', () => {
    const onRefresh = vi.fn();
    render(<PullHarness onRefresh={onRefresh} />);
    act(() => {
      window.dispatchEvent(touchEvent('touchstart'));
      window.dispatchEvent(touchEvent('touchmove', { y: 90 }));
    });
    expect(screen.getByTestId('ready')).toHaveTextContent('ready');
    act(() => window.dispatchEvent(touchEvent('touchmove', { y: REFRESH_PULL_PX - 1 })));
    expect(screen.getByTestId('ready')).toHaveTextContent('idle');
    act(() => window.dispatchEvent(touchEvent('touchend')));
    expect(onRefresh).not.toHaveBeenCalled();
  });

  test('continues a slow pull after Chrome takes over scrolling at the top', async () => {
    const onRefresh = vi.fn();
    render(<PullHarness onRefresh={onRefresh} />);
    const target = screen.getByRole('button', { name: 'Open item' });
    const move = touchEvent('touchmove', { target, y: REFRESH_PULL_PX });
    Object.defineProperty(move, 'cancelable', { value: false });
    await act(async () => {
      target.dispatchEvent(touchEvent('touchstart', { target }));
      target.dispatchEvent(touchEvent('touchmove', { target, y: 9 }));
      target.dispatchEvent(move);
      target.dispatchEvent(touchEvent('touchend', { target }));
    });
    expect(move.preventDefault).not.toHaveBeenCalled();
    expect(onRefresh).toHaveBeenCalledOnce();
  });

  test('tracks early movement and lets a small diagonal start resolve into a pull', async () => {
    const onRefresh = vi.fn();
    const onOpenDrawer = vi.fn();
    render(<PullHarness onRefresh={onRefresh} onOpenDrawer={onOpenDrawer} />);
    const uncertainMove = touchEvent('touchmove', { x: 91, y: 9 });
    const pullMove = touchEvent('touchmove', { x: 90, y: 14 });
    act(() => {
      window.dispatchEvent(touchEvent('touchstart'));
      window.dispatchEvent(uncertainMove);
      window.dispatchEvent(pullMove);
    });
    expect(uncertainMove.preventDefault).not.toHaveBeenCalled();
    expect(pullMove.preventDefault).toHaveBeenCalledOnce();
    expect(screen.getByTestId('pulling')).toHaveTextContent('pulling');
    expect(
      screen.getByTestId('gesture-surface').style.getPropertyValue('--page-pull-progress'),
    ).toBe('0.25');
    await act(async () => {
      window.dispatchEvent(touchEvent('touchmove', { x: 90, y: REFRESH_PULL_PX }));
      window.dispatchEvent(touchEvent('touchend'));
    });
    expect(onRefresh).toHaveBeenCalledOnce();
    expect(onOpenDrawer).not.toHaveBeenCalled();
  });

  test.each([
    ['leftward swipe', { x: 190 }, { x: 100, y: 10 }, 1],
    ['rightward swipe', { x: 100 }, { x: 190, y: 10 }, 0],
    ['diagonal swipe', { x: 190 }, { x: 100, y: 90 }, 0],
    ['swipe from the browser edge', { x: 367 }, { x: 267 }, 0],
    ['short leftward swipe', { x: 190 }, { x: 131 }, 0],
    ['leftward swipe at the threshold', { x: 190 }, { x: 130 }, 1],
  ])('%s respects the drawer direction and leaves refresh idle', (_name, start, end, openCount) => {
    const onOpenDrawer = vi.fn();
    const onRefresh = vi.fn();
    render(<PullHarness onOpenDrawer={onOpenDrawer} onRefresh={onRefresh} />);
    act(() => {
      window.dispatchEvent(touchEvent('touchstart', start));
      window.dispatchEvent(touchEvent('touchmove', end));
      window.dispatchEvent(touchEvent('touchend'));
    });
    expect(onOpenDrawer).toHaveBeenCalledTimes(openCount);
    expect(onRefresh).not.toHaveBeenCalled();
  });

  test('releases offscreen menu focus before a swipe opens the drawer', () => {
    const onOpenDrawer = vi.fn();
    render(
      <>
        <button type="button">Menu</button>
        <PullHarness onOpenDrawer={onOpenDrawer} />
      </>,
    );
    const menu = screen.getByRole('button', { name: 'Menu' });
    onOpenDrawer.mockImplementation(() => expect(menu).not.toHaveFocus());
    vi.spyOn(menu, 'getBoundingClientRect').mockReturnValue({ top: -90, bottom: -46 });
    menu.focus();

    act(() => {
      window.dispatchEvent(touchEvent('touchstart', { x: 190 }));
      window.dispatchEvent(touchEvent('touchmove', { x: 100 }));
      window.dispatchEvent(touchEvent('touchend'));
    });
    expect(onOpenDrawer).toHaveBeenCalledOnce();
  });

  test.each([
    ['below the threshold on release', 198, 'touchend', false],
    ['above the threshold on release', 140, 'touchend', true],
    ['cancelled above the threshold', 140, 'touchcancel', false],
  ])('tracks leftward travel and settles the drawer when %s', (_name, endX, event, opens) => {
    const drawer = { reveal: vi.fn(), settle: vi.fn() };
    const onOpenDrawer = vi.fn();
    render(<PullHarness onOpenDrawer={onOpenDrawer} drawerGestureRef={{ current: drawer }} />);

    act(() => {
      window.dispatchEvent(touchEvent('touchstart', { x: 240 }));
      window.dispatchEvent(touchEvent('touchmove', { x: 212 }));
      window.dispatchEvent(touchEvent('touchmove', { x: 130 }));
      window.dispatchEvent(touchEvent('touchmove', { x: endX }));
    });
    expect(drawer.reveal.mock.calls).toEqual([[28], [110], [240 - endX]]);
    expect(onOpenDrawer).not.toHaveBeenCalled();

    act(() => window.dispatchEvent(touchEvent(event)));
    expect(drawer.settle).toHaveBeenCalledExactlyOnceWith(opens);
    expect(onOpenDrawer).toHaveBeenCalledTimes(Number(opens));
  });
});
