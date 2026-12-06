import { act, fireEvent, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../test-helpers/utils';
import { submitFeedback } from '../../services/feedback/feedbackClient';
import FeedbackEntry from './FeedbackEntry';
import { clearSession, startSession } from '../../services/authentication/sessionState';
import AppNavigationDrawer from './AppNavigationDrawer';

vi.mock('../../services/feedback/feedbackClient', async (original) => ({
  ...(await original()),
  loadFeedbackRepository: vi.fn().mockResolvedValue('VanillaIceCube/macromapper'),
  submitFeedback: vi.fn(),
}));

test('validates a keyboard-opened form and keeps the draft and request ID on retry', async () => {
  const user = userEvent.setup();
  renderWithProviders(<FeedbackEntry />, { routeEntries: ['/board/123?token=private'] });
  const entry = await screen.findByRole('button', { name: 'Send feedback' });
  act(() => entry.focus());
  await user.keyboard('{Enter}');
  const dialog = within(screen.getByRole('dialog'));
  const send = dialog.getByRole('button', { name: 'Post Feedback' });
  expect(send).toHaveAccessibleDescription(
    /Your feedback will be posted publicly on GitHub Issues/,
  );
  expect(dialog.getByRole('link', { name: 'GitHub Issues' })).toHaveAttribute(
    'href',
    'https://github.com/VanillaIceCube/macromapper/issues/views/MDQ6VmlldzM3NTY2',
  );
  await user.click(send);
  expect(dialog.getByText('Enter a description.')).toBeVisible();
  const description = dialog.getByRole('textbox', { name: 'Description' });
  expect(description.labels[0]).toHaveTextContent(/^Description$/);
  expect(description).toBeRequired();
  await user.type(description, 'The confirmation disappears too quickly.');
  await user.click(dialog.getByRole('combobox', { name: 'Feedback Type' }));
  const choices = within(screen.getByRole('listbox', { name: 'Feedback Type' }));
  expect(choices.getAllByRole('option').map((option) => option.textContent)).toEqual([
    'General Feedback',
    'Bug Report',
    'Feature Request',
  ]);
  await user.click(choices.getByRole('option', { name: 'Bug Report' }));
  let rejectRequest;
  submitFeedback.mockImplementationOnce(
    () =>
      new Promise((_, reject) => {
        rejectRequest = reject;
      }),
  );
  await user.click(send);
  expect(send).toBeDisabled();
  fireEvent.submit(send.form);
  expect(submitFeedback).toHaveBeenCalledTimes(1);
  expect(submitFeedback.mock.calls[0][0].kind).toBe('bug');
  await act(async () => rejectRequest(new TypeError('network')));
  expect(dialog.getByRole('alert')).toHaveTextContent('Your draft is here');
  expect(description).toHaveValue('The confirmation disappears too quickly.');
  submitFeedback.mockResolvedValueOnce('https://github.com/VanillaIceCube/macromapper/issues/42');
  await user.click(send);
  expect(submitFeedback.mock.calls[1][0]).toEqual(submitFeedback.mock.calls[0][0]);
  expect(dialog.getByRole('status')).toHaveTextContent('Feedback posted');
  await user.click(dialog.getByRole('button', { name: 'Done' }));
  expect(entry).toHaveFocus();
});

test('editing a failed draft starts a new submission and reopening clears it', async () => {
  const user = userEvent.setup();
  renderWithProviders(<FeedbackEntry />);
  const entry = await screen.findByRole('button', { name: 'Send feedback' });
  await user.click(entry);
  const description = screen.getByRole('textbox', { name: 'Description' });
  const send = screen.getByRole('button', { name: 'Post Feedback' });
  submitFeedback.mockRejectedValueOnce(new Error('rate-limit'));
  await user.type(description, 'First draft');
  await user.click(send);
  expect(screen.getByRole('alert')).toHaveTextContent('Feedback limit reached');
  const firstId = submitFeedback.mock.lastCall[0].submissionId;

  await user.type(description, ' with details');
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  submitFeedback.mockRejectedValueOnce(new TypeError('network'));
  await user.click(send);
  expect(submitFeedback.mock.lastCall[0].submissionId).not.toBe(firstId);
  await user.click(screen.getByRole('button', { name: 'Cancel' }));
  await user.click(entry);
  expect(screen.getByRole('textbox', { name: 'Description' })).toHaveValue('');
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
});

test('shows the remaining description count only near the limit', async () => {
  renderWithProviders(<FeedbackEntry />);
  await userEvent.click(await screen.findByRole('button', { name: 'Send feedback' }));
  const description = screen.getByRole('textbox', { name: 'Description' });
  const draft = 'x'.repeat(2000);
  expect(description).toHaveAttribute('maxlength', '2000');
  for (const [length, count] of [
    [0, null],
    [1499, null],
    [1500, '500 characters left'],
    [1999, '1 character left'],
    [2000, '0 characters left'],
    [1499, null],
  ]) {
    fireEvent.change(description, { target: { value: draft.slice(0, length) } });
    if (count) {
      expect(description).toHaveAccessibleDescription(count);
      expect(screen.getByText(count)).toBeVisible();
    } else {
      expect(description).toHaveAccessibleDescription('Maximum 2,000 characters.');
      expect(screen.queryByText(/characters? left|0 \/ 2,000/)).not.toBeInTheDocument();
    }
  }
});

describe.runIf(import.meta.env.MODE === 'phone')('feedback dialog layout', () => {
  afterEach(() => {
    clearSession();
  });

  test.each([
    { device: 'phone', width: 320, height: 640 },
    { device: 'desktop', width: 1280, height: 800 },
  ])('centers on $device and returns focus to the drawer', async ({ width, height }) => {
    const { page, userEvent: browserUser } = await import('vitest/browser');
    await page.viewport(width, height);
    startSession({ access: 'demo-access', refresh: 'demo-refresh' });
    renderWithProviders(<AppNavigationDrawer open setOpen={vi.fn()} />);
    const trigger = await screen.findByRole('button', { name: 'Send feedback' });
    await browserUser.click(trigger);
    const dialog = await screen.findByRole('dialog', { name: 'Send feedback' });
    const viewport = document.documentElement;
    expect(viewport.clientWidth).toBe(width);
    expect(viewport.clientHeight).toBe(height);
    const bounds = dialog.getBoundingClientRect();
    const rightGap = width - bounds.right;
    const bottomGap = height - bounds.bottom;
    expect(bounds.width).toBeGreaterThan(0);
    expect(bounds.height).toBeGreaterThan(0);
    expect(bounds.left).toBeGreaterThan(0);
    expect(bounds.top).toBeGreaterThan(0);
    expect(Math.abs(bounds.left - rightGap)).toBeLessThanOrEqual(1);
    expect(Math.abs(bounds.top - bottomGap)).toBeLessThanOrEqual(1);

    await browserUser.click(screen.getByRole('button', { name: 'Close feedback' }));
    await expect.element(dialog).not.toBeInTheDocument();
    await expect.element(trigger).toHaveFocus();
  });
});
