import { Dialog, DialogTitle } from '@mui/material';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { createRef } from 'react';
import { renderWithProviders } from '../../test-helpers/utils';
import DiaryDatePicker from './DiaryDatePicker';

function picker(onSelect) {
  const controlRef = createRef();
  return (
    <div ref={controlRef}>
      <DiaryDatePicker
        controlRef={controlRef}
        date="2028-02-29"
        label="Feb 29"
        onSelect={onSelect}
      />
    </div>
  );
}

test('opens on the displayed day and selects a local date with the keyboard', async () => {
  const user = userEvent.setup();
  const onSelect = vi.fn();
  renderWithProviders(picker(onSelect));
  const trigger = screen.getByRole('button', {
    name: 'choose diary date, current date 2028-02-29',
  });
  await user.click(trigger);
  expect(screen.getByRole('gridcell', { selected: true })).toHaveTextContent('29');
  await user.keyboard('{ArrowLeft}{Enter}');
  expect(onSelect).toHaveBeenCalledExactlyOnceWith('2028-02-28');
  expect(trigger).toHaveAttribute('aria-expanded', 'false');
});

test('dismissing the phone calendar leaves the surrounding dialog and date unchanged', async () => {
  const user = userEvent.setup();
  const onSelect = vi.fn();
  const onClose = vi.fn();
  if (!window.matchMedia) {
    vi.stubGlobal('matchMedia', () => Object.assign(new EventTarget(), { matches: false }));
  }
  renderWithProviders(
    <Dialog open onClose={onClose}>
      <DialogTitle>Edit date</DialogTitle>
      {picker(onSelect)}
    </Dialog>,
  );
  const trigger = screen.getByRole('button', {
    name: 'choose diary date, current date 2028-02-29',
  });
  await user.click(trigger);
  const calendar = screen.getByRole('dialog', { name: 'Choose diary date' });
  const backdrop = calendar.parentElement;
  if (import.meta.env.MODE === 'phone') {
    const { commands, page } = await import('vitest/browser');
    await commands.tapBackdrop(page.elementLocator(backdrop));
  } else {
    await user.pointer({ keys: '[TouchA]', target: backdrop });
  }
  await waitFor(() => expect(calendar).not.toBeInTheDocument());
  expect(screen.getByRole('dialog', { name: 'Edit date' })).toBeVisible();
  expect(trigger).toHaveAttribute('aria-expanded', 'false');
  expect(onClose).not.toHaveBeenCalled();
  expect(onSelect).not.toHaveBeenCalled();
});
