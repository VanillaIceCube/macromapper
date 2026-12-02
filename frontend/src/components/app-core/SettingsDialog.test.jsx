import { createRef } from 'react';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import SettingsDialog from './SettingsDialog';

test('shows the supplied settings and supports closing by button and Escape', async () => {
  const user = userEvent.setup();
  const onClose = vi.fn();
  render(
    <SettingsDialog open onClose={onClose}>
      <p>Account preferences</p>
    </SettingsDialog>,
  );
  expect(screen.getByRole('dialog', { name: 'Settings' })).toHaveTextContent('Account preferences');
  await user.click(screen.getByRole('button', { name: 'Close settings' }));
  expect(onClose).toHaveBeenCalledOnce();
  await user.keyboard('{Escape}');
  expect(onClose).toHaveBeenCalledTimes(2);
});

test('keeps the dialog mounted and returns focus to the control that opened a subpage', async () => {
  const user = userEvent.setup();
  const trigger = createRef();
  const onClose = vi.fn();
  const onBack = vi.fn();
  const main = (
    <SettingsDialog open onClose={onClose} returnFocusRef={trigger}>
      <button ref={trigger}>Appearance</button>
    </SettingsDialog>
  );
  const { rerender } = render(main);
  const dialog = screen.getByRole('dialog', { name: 'Settings' });
  rerender(
    <SettingsDialog
      open
      title="Appearance"
      onClose={onClose}
      onBack={onBack}
      returnFocusRef={trigger}
    >
      <p>Appearance options</p>
    </SettingsDialog>,
  );
  expect(screen.getByRole('dialog', { name: 'Appearance' })).toBe(dialog);
  const back = screen.getByRole('button', { name: 'Back to Settings' });
  expect(back).toHaveFocus();
  await user.click(back);
  await user.keyboard('{Escape}');
  expect(onBack).toHaveBeenCalledTimes(2);
  expect(onClose).not.toHaveBeenCalled();
  rerender(main);
  expect(screen.getByRole('dialog', { name: 'Settings' })).toBe(dialog);
  expect(screen.getByRole('button', { name: 'Appearance' })).toHaveFocus();
});
