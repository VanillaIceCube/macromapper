import { act, render, screen } from '@testing-library/react';
import { createRef } from 'react';
import GestureDrawer from './GestureDrawer';

function renderDrawer() {
  const gestureRef = createRef();
  const onClose = vi.fn();
  const onOpen = vi.fn();

  function drawer(open) {
    return (
      <GestureDrawer
        anchor="right"
        open={open}
        gestureRef={gestureRef}
        disableSwipeToOpen
        ModalProps={{ keepMounted: false }}
        onClose={onClose}
        onOpen={onOpen}
      >
        <nav aria-label="Dashboard">
          <button type="button">Settings</button>
        </nav>
      </GestureDrawer>
    );
  }

  const view = render(drawer(false));
  return { gestureRef, openDrawer: () => view.rerender(drawer(true)), onOpen, onClose };
}

function displayedDrawer() {
  return document.querySelector('[data-drawer-reveal]');
}

describe('GestureDrawer', () => {
  beforeEach(() => vi.useFakeTimers());

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  test('shows each drag distance without activating the navigation and dismisses a short drag', () => {
    const { gestureRef, onOpen, onClose } = renderDrawer();
    expect(screen.queryByRole('navigation')).not.toBeInTheDocument();

    act(() => gestureRef.current.reveal(29));
    const preview = displayedDrawer();
    expect(preview).toHaveAttribute('inert');
    expect(preview).toHaveStyle({ pointerEvents: 'none' });
    expect(preview.style.getPropertyValue('--drawer-reveal-distance')).toBe('29px');
    expect(screen.queryByRole('navigation')).not.toBeInTheDocument();

    act(() => gestureRef.current.reveal(51));
    expect(preview.style.getPropertyValue('--drawer-reveal-distance')).toBe('51px');
    act(() => gestureRef.current.settle(false));
    expect(preview).toHaveAttribute('data-drawer-reveal', 'cancelling');
    act(() => vi.advanceTimersByTime(300));

    expect(screen.queryByRole('navigation', { hidden: true })).not.toBeInTheDocument();
    expect(onOpen).not.toHaveBeenCalled();
    expect(onClose).not.toHaveBeenCalled();
  });

  test('activates navigation when the caller opens the drawer after a swipe', () => {
    const { gestureRef, openDrawer } = renderDrawer();
    act(() => gestureRef.current.reveal(93));
    const preview = displayedDrawer();
    act(() => gestureRef.current.settle(true));
    openDrawer();

    expect(screen.getByRole('navigation', { name: 'Dashboard' })).toBeInTheDocument();
    expect(preview).not.toHaveAttribute('inert');
    act(() => vi.advanceTimersByTime(300));
    expect(preview).not.toHaveAttribute('data-drawer-reveal');
    expect(screen.getByRole('button', { name: 'Settings' })).toBeInTheDocument();
  });

  test('dismisses a preview immediately with reduced motion', () => {
    vi.stubGlobal('matchMedia', (media) =>
      Object.assign(new EventTarget(), { media, matches: true }),
    );
    const { gestureRef } = renderDrawer();
    act(() => gestureRef.current.reveal(40));
    expect(displayedDrawer()).toHaveAttribute('inert');

    act(() => gestureRef.current.settle(false));
    expect(screen.queryByRole('navigation', { hidden: true })).not.toBeInTheDocument();
  });
});
