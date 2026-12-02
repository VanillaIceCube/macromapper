import { Dialog, DialogTitle } from '@mui/material';
import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { format } from 'date-fns';
import { renderWithProviders } from '../../test-helpers/utils';
import Calendar from './Calendar';

test('an outside click dismisses the calendar before the surrounding dialog', async () => {
  const user = userEvent.setup();
  const onClose = vi.fn();
  const onChange = vi.fn();
  renderWithProviders(
    <Dialog open onClose={onClose} slotProps={{ container: { 'data-testid': 'editor-backdrop' } }}>
      <DialogTitle>Edit task</DialogTitle>
      <Calendar value="2028-02-29" onChange={onChange} />
    </Dialog>,
  );
  await user.click(screen.getByRole('button', { name: 'Open date calendar' }));

  await user.click(screen.getByTestId('calendar-backdrop'));
  expect(screen.queryByRole('grid')).not.toBeInTheDocument();
  expect(onClose).not.toHaveBeenCalled();
  expect(onChange).not.toHaveBeenCalled();

  expect(screen.getByRole('dialog', { name: 'Edit task' })).toBeVisible();
  await user.click(screen.getByTestId('editor-backdrop'));
  expect(onClose).toHaveBeenCalledExactlyOnceWith(expect.anything(), 'backdropClick');
});

test('dismissing the phone calendar keeps the editor open and its date unchanged', async () => {
  const user = userEvent.setup();
  const onClose = vi.fn();
  const onChange = vi.fn();
  if (!window.matchMedia) {
    vi.stubGlobal('matchMedia', () => Object.assign(new EventTarget(), { matches: false }));
  }
  renderWithProviders(
    <Dialog open onClose={onClose}>
      <DialogTitle>Edit date</DialogTitle>
      <Calendar label="Due date" value="2028-02-29" onChange={onChange} />
    </Dialog>,
  );
  await user.click(screen.getByRole('button', { name: 'Open due date calendar' }));
  const calendar = screen.getByRole('dialog', { name: 'Due date' });
  expect(within(calendar).getByRole('gridcell', { selected: true })).toHaveAccessibleName(
    'Tuesday, February 29, 2028',
  );

  const backdrop = calendar.parentElement;
  if (import.meta.env.MODE === 'phone') {
    const { commands, page } = await import('vitest/browser');
    await commands.tapBackdrop(page.elementLocator(backdrop));
  } else {
    await user.pointer({ keys: '[TouchA]', target: backdrop });
  }
  await waitFor(() => expect(calendar).not.toBeInTheDocument());
  expect(screen.getByRole('dialog', { name: 'Edit date' })).toBeVisible();
  expect(onClose).not.toHaveBeenCalled();
  expect(onChange).not.toHaveBeenCalled();
});

test('browses months without saving and selects a calendar day with the keyboard', async () => {
  const user = userEvent.setup();
  const onChange = vi.fn();
  renderWithProviders(<Calendar value="2028-02-29" onChange={onChange} />);
  const open = screen.getByRole('button', { name: 'Open date calendar' });
  await user.click(open);
  expect(
    screen.getByRole('gridcell', { name: 'Tuesday, February 29, 2028', selected: true }),
  ).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'Next month' }));
  expect(screen.getByRole('button', { name: 'Choose month, March' })).toBeVisible();
  await user.keyboard('{Escape}');
  expect(screen.queryByRole('grid')).not.toBeInTheDocument();
  expect(onChange).not.toHaveBeenCalled();

  await user.click(open);
  expect(screen.getByRole('gridcell', { name: 'Tuesday, February 29, 2028' })).toHaveFocus();
  await user.keyboard('{ArrowRight}{Enter}');
  expect(onChange).toHaveBeenCalledExactlyOnceWith('2028-03-01');
});

test('browses month and year menus without saving until a day is chosen', async () => {
  const user = userEvent.setup();
  const onChange = vi.fn();
  renderWithProviders(<Calendar value="2028-02-29" onChange={onChange} />);
  await user.click(screen.getByRole('button', { name: 'Open date calendar' }));
  const month = screen.getByRole('button', { name: 'Choose month, February' });
  await user.click(month);
  expect(screen.getByRole('radio', { name: 'February', checked: true })).toHaveFocus();
  await user.keyboard('{Escape}');
  expect(screen.queryByRole('radiogroup', { name: 'Calendar month' })).not.toBeInTheDocument();
  expect(month).toHaveFocus();
  await user.click(month);
  await user.keyboard('{ArrowRight}{Enter}');
  expect(screen.getByRole('button', { name: 'Choose month, March' })).toHaveFocus();

  const year = screen.getByRole('button', { name: 'Choose year, 2028' });
  await user.click(year);
  expect(screen.getAllByRole('radio')).toHaveLength(12);
  await user.click(screen.getByRole('button', { name: 'Next 12 years' }));
  await user.keyboard('{Escape}');
  await user.click(year);
  expect(screen.getByRole('radio', { name: '2028', checked: true })).toHaveFocus();
  await user.click(screen.getByRole('button', { name: 'Next 12 years' }));
  await user.click(screen.getByRole('radio', { name: '2032' }));
  expect(onChange).not.toHaveBeenCalled();
  await user.click(screen.getByRole('gridcell', { name: /March 1, 2032/ }));
  expect(onChange).toHaveBeenCalledExactlyOnceWith('2032-03-01');
});

test('Today uses the local calendar date and Clear date removes it', async () => {
  const user = userEvent.setup();
  const onChange = vi.fn();
  renderWithProviders(<Calendar value="2001-01-10" onChange={onChange} />);
  const open = screen.getByRole('button', { name: 'Open date calendar' });
  await user.click(open);
  await user.click(screen.getByRole('button', { name: 'Today' }));
  expect(onChange).toHaveBeenLastCalledWith(format(new Date(), 'yyyy-MM-dd'));
  await user.click(open);
  await user.click(screen.getByRole('button', { name: 'Clear date' }));
  expect(onChange).toHaveBeenLastCalledWith(null);
});

test('opens a saved four-digit year with leading zeroes in its original century', async () => {
  const user = userEvent.setup();
  const onChange = vi.fn();
  renderWithProviders(<Calendar value="0099-12-30" onChange={onChange} />);
  await user.click(screen.getByRole('button', { name: 'Open date calendar' }));
  const december = screen.getByRole('grid', { name: 'December 0099' });
  expect(december).toBeVisible();
  await user.click(screen.getByRole('gridcell', { name: /December 31, 0099/ }));
  expect(onChange).toHaveBeenCalledExactlyOnceWith('0099-12-31');
});

test.each([
  ['0001', 'Previous'],
  ['9999', 'Next'],
])('shows a full page of valid years at the %s boundary', async (year, edge) => {
  const user = userEvent.setup();
  renderWithProviders(
    <Calendar label="Meal date" value={year + '-01-01'} required onChange={vi.fn()} />,
  );
  await user.click(screen.getByRole('button', { name: 'Open meal date calendar' }));
  expect(screen.queryByRole('button', { name: 'Clear date' })).not.toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: 'Choose year, ' + year }));
  expect(screen.getAllByRole('radio')).toHaveLength(12);
  expect(screen.getByRole('button', { name: edge + ' 12 years' })).toBeDisabled();
});
