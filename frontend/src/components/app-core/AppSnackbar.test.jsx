import { act, fireEvent, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import AppSnackbar, { useSnackbar, useSnackbarState } from './AppSnackbar';
import { startSession, clearSession } from '../../services/authentication/sessionState';
import { renderWithProviders } from '../../test-helpers/utils';

function Save() {
  const { showSnackbar } = useSnackbar();
  return <button onClick={() => showSnackbar('success', 'Saved!')}>Save</button>;
}

function LocalConfirmation() {
  const { showSnackbar, snackbar } = useSnackbarState();
  return (
    <>
      <button onClick={() => showSnackbar('success', 'Copied!')}>Copy</button>
      {snackbar}
    </>
  );
}

describe('AppSnackbar', () => {
  test('a local confirmation replaces the page message at the same position', async () => {
    const user = userEvent.setup();
    renderWithProviders(
      <>
        <Save />
        <LocalConfirmation />
      </>,
    );
    await user.click(screen.getByRole('button', { name: 'Save' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Saved!');
    await user.click(screen.getByRole('button', { name: 'Copy' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Copied!');
  });

  test('keeps a confirmation visible when the page rerenders', async () => {
    const user = userEvent.setup();
    const { rerender } = renderWithProviders(<Save />);
    await user.click(screen.getByRole('button', { name: 'Save' }));
    rerender(<Save />);
    expect(screen.getByRole('alert')).toHaveTextContent('Saved!');
  });

  test('restarts the timer for repeated confirmations and hides them on account change', () => {
    vi.useFakeTimers();
    try {
      renderWithProviders(<Save />);
      const save = screen.getByRole('button', { name: 'Save' });
      fireEvent.click(save);
      act(() => vi.advanceTimersByTime(3000));
      fireEvent.click(save);
      act(() => vi.advanceTimersByTime(1500));
      expect(screen.getByRole('alert')).toBeVisible();
      act(() => vi.advanceTimersByTime(3000));
      // Allow the exit transition to finish after the timeout closes the snackbar.
      act(() => vi.advanceTimersByTime(300));
      expect(screen.queryByRole('alert')).not.toBeInTheDocument();
      fireEvent.click(save);
      expect(screen.getByRole('alert')).toBeVisible();
      act(() => startSession({ access: 'next', refresh: 'refresh' }));
      expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    } finally {
      act(() => clearSession());
      vi.useRealTimers();
    }
  });

  test('when open is false, it does not render the message', () => {
    renderWithProviders(
      <AppSnackbar open={false} severity="success" message="Saved!" onClose={vi.fn()} />,
    );

    expect(screen.queryByText('Saved!')).not.toBeInTheDocument();
  });

  test('when open is true, it renders the message text', () => {
    renderWithProviders(<AppSnackbar open severity="success" message="Saved!" onClose={vi.fn()} />);

    expect(screen.getByText('Saved!')).toBeInTheDocument();
  });

  test('centers the message and close button even when the button is taller', () => {
    renderWithProviders(
      <AppSnackbar
        open
        severity="warning"
        message="Could not complete the request."
        onClose={vi.fn()}
      />,
    );
    expect(screen.getByRole('alert')).toHaveStyle({ alignItems: 'center' });
    expect(screen.getByRole('button', { name: /close/i })).toBeVisible();
  });

  test('when a severity is provided, it renders an alert with that severity', () => {
    renderWithProviders(<AppSnackbar open severity="error" message="Boom" onClose={vi.fn()} />);

    const alert = screen.getByRole('alert');
    expect(alert).toHaveClass('MuiAlert-standard', 'MuiAlert-colorError');
  });

  test('when the close button is clicked, it calls onClose', async () => {
    const onClose = vi.fn();

    renderWithProviders(<AppSnackbar open severity="info" message="Hi" onClose={onClose} />);

    await userEvent.click(screen.getByRole('button', { name: /close/i }));

    expect(onClose).toHaveBeenCalled();
  });
});
