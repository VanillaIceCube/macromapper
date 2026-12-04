import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import AppNavigationDrawer from './AppNavigationDrawer';
import { renderWithProviders } from '../../test-helpers/utils';

function DrawerHarness({ onOpenChange }) {
  const [open, setOpen] = useState(false);

  const updateOpen = (nextOpen) => {
    setOpen(nextOpen);
    onOpenChange(nextOpen);
  };

  return (
    <>
      <button type="button" onClick={() => updateOpen(true)}>
        open navigation
      </button>
      <AppNavigationDrawer open={open} setOpen={updateOpen} />
    </>
  );
}

describe('AppNavigationDrawer', () => {
  test('omits account settings when signed out on /login/', () => {
    sessionStorage.clear();
    renderWithProviders(<AppNavigationDrawer open setOpen={vi.fn()} />, {
      routeEntries: ['/login/'],
    });
    expect(screen.getByRole('navigation')).toBeVisible();
    expect(screen.queryByRole('button', { name: 'Settings' })).not.toBeInTheDocument();
  });

  test.each(['/', '/cleanup04-check/'])('loads its logo within Vite base %s', (base) => {
    vi.stubEnv('BASE_URL', base);
    renderWithProviders(<AppNavigationDrawer open setOpen={vi.fn()} />);

    expect(screen.getByAltText('')).toHaveAttribute('src', `${base}macromapper-mark.png`);
  });

  test.each(['/', '/diary', '/diary/'])(
    'marks Meal Diary as the current link on %s',
    (pathname) => {
      renderWithProviders(<AppNavigationDrawer open setOpen={vi.fn()} />, {
        routeEntries: [pathname],
      });

      expect(screen.getByText('MacroMapper')).toBeInTheDocument();
      expect(screen.queryByText('Home')).not.toBeInTheDocument();
      const diary = screen.getByRole('link', { name: 'Meal Diary', current: 'page' });
      expect(diary).toHaveAttribute('href', '/diary');
      expect(screen.queryByText(/Workspace/)).not.toBeInTheDocument();
    },
  );

  test('following the diary link selects its route and closes the drawer', async () => {
    const setOpen = vi.fn();
    renderWithProviders(<AppNavigationDrawer open setOpen={setOpen} />, {
      routeEntries: ['/connections'],
    });
    const diary = screen.getByRole('link', { name: 'Meal Diary' });
    expect(diary).not.toHaveAttribute('aria-current');
    await userEvent.click(diary);
    expect(setOpen).toHaveBeenCalledWith(false);
    expect(diary).toHaveAttribute('aria-current', 'page');
  });

  test('closes from the close control', async () => {
    const user = userEvent.setup();
    const onOpenChange = vi.fn();
    renderWithProviders(<DrawerHarness onOpenChange={onOpenChange} />);

    const openControl = screen.getByRole('button', { name: 'open navigation' });
    await user.click(openControl);
    await user.click(screen.getByLabelText('close navigation'));

    expect(onOpenChange).toHaveBeenLastCalledWith(false);
    await waitFor(() => expect(openControl).toHaveFocus());
  });
});
