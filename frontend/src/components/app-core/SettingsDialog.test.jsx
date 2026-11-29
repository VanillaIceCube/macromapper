import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import App from '../../App';
import SettingsDialog from './SettingsDialog';

test('opens Settings from the drawer and returns focus to the menu on dismissal', async () => {
  const user = userEvent.setup();
  sessionStorage.setItem('accessToken', 'token');
  window.history.replaceState({}, '', '/diary');
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url) =>
      Response.json(url.endsWith('/api/settings/') ? {} : { meals: [], totals: [] }),
    ),
  );
  try {
    render(<App />);
    const menu = await screen.findByRole('button', { name: 'menu' });
    await user.click(menu);
    await user.click(screen.getByRole('button', { name: 'Settings' }));
    const dialog = await screen.findByRole('dialog', { name: 'Settings' });
    expect(await screen.findByText('No settings available yet.')).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledWith(
      expect.stringMatching(/\/api\/settings\/$/),
      expect.objectContaining({ headers: { Authorization: 'Bearer token' } }),
    );
    expect(screen.queryByRole('button', { name: 'close navigation' })).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Close settings' }));
    await waitFor(() => expect(dialog).not.toBeInTheDocument());
    expect(menu).toHaveFocus();
    expect(window.location.pathname).toBe('/diary');
  } finally {
    vi.unstubAllGlobals();
    sessionStorage.clear();
  }
});

test('can retry a failed settings request', async () => {
  const user = userEvent.setup();
  vi.stubGlobal(
    'fetch',
    vi
      .fn()
      .mockResolvedValueOnce(new Response(null, { status: 503 }))
      .mockResolvedValueOnce(Response.json({})),
  );
  try {
    render(<SettingsDialog open onClose={() => {}} />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not load settings.');
    await user.click(screen.getByRole('button', { name: 'Retry' }));
    expect(await screen.findByText('No settings available yet.')).toBeInTheDocument();
  } finally {
    vi.unstubAllGlobals();
  }
});
