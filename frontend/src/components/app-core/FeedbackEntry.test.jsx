import { useState } from 'react';
import { act, fireEvent, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../test-helpers/utils';
import { submitFeedback } from '../../services/feedback/feedbackClient';
import FeedbackEntry from './FeedbackEntry';
import appTheme from '../../theme';
import { clearSession, startSession } from '../../services/authentication/sessionState';
import AppNavigationDrawer from './AppNavigationDrawer';

vi.mock('../../services/feedback/feedbackClient', async (original) => ({
  ...(await original()),
  loadFeedbackRepository: vi.fn().mockResolvedValue('VanillaIceCube/macromapper'),
  submitFeedback: vi.fn(),
}));

test('validates a keyboard-opened form and keeps the draft after a network error', async () => {
  const user = userEvent.setup();
  renderWithProviders(<FeedbackEntry />, { routeEntries: ['/board/123?token=private'] });
  const entry = await screen.findByRole('button', { name: 'Send feedback' });
  act(() => entry.focus());
  await user.keyboard('{Enter}');
  const dialog = within(screen.getByRole('dialog'));
  const send = dialog.getByRole('button', { name: 'Post feedback' });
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
  expect(description.labels[0].textContent.trim()).toBe('Description');
  expect(description).toBeRequired();
  const report = {
    kind: 'bug',
    description: 'The confirmation disappears too quickly.',
    repository: 'VanillaIceCube/macromapper',
  };
  await user.type(description, report.description);
  const types = within(dialog.getByRole('group', { name: 'Feedback type' }));
  expect(types.getByRole('button', { name: 'General', pressed: true })).toBeVisible();
  const bug = types.getByRole('button', { name: 'Bug' });
  await user.click(bug);
  expect(bug).toHaveFocus();
  expect(description).toHaveValue(report.description);
  expect(types.getByRole('button', { name: 'Bug', pressed: true })).toBeVisible();

  const pending = Promise.withResolvers();
  submitFeedback.mockReturnValueOnce(pending.promise);
  await user.click(send);
  expect(send).toBeDisabled();
  expect(types.getByRole('button', { name: 'Bug' })).toBeDisabled();
  fireEvent.submit(send.form);
  expect(submitFeedback).toHaveBeenCalledTimes(1);
  expect(submitFeedback).toHaveBeenCalledWith(report);

  pending.reject(new TypeError('network'));
  expect(await dialog.findByRole('alert')).toHaveTextContent('Check GitHub before posting again');
  expect(description).toHaveValue(report.description);

  submitFeedback.mockResolvedValueOnce('https://github.com/VanillaIceCube/macromapper/issues/42');
  await user.click(send);
  expect(submitFeedback).toHaveBeenNthCalledWith(2, report);
  const link = await screen.findByRole('link', { name: 'View issue' });
  expect(link).toHaveAttribute('href', expect.stringContaining('/issues/42'));
  const confirmation = screen.getByRole('alert');
  expect(confirmation).toHaveTextContent('Feedback posted.');
  expect(confirmation).toHaveStyle({
    backgroundColor: appTheme.palette.background.paper,
    color: appTheme.palette.text.primary,
  });
  expect(link).toHaveStyle({ color: appTheme.palette.primary.main });
  expect(link).toHaveAttribute('target', '_blank');
  expect(link).toHaveAttribute('rel', 'noreferrer');
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  expect(entry).toHaveFocus();
});

function Drawer() {
  const [open, setOpen] = useState(true);
  return (
    <>
      <button onClick={() => setOpen(true)}>Open drawer</button>
      <AppNavigationDrawer open={open} setOpen={setOpen} />
    </>
  );
}

test('the issue link appears only in the immediate confirmation', async () => {
  const user = userEvent.setup();
  sessionStorage.setItem('accessToken', 'access');
  const issueUrl = 'https://github.com/VanillaIceCube/macromapper/issues/105';
  submitFeedback.mockResolvedValueOnce(issueUrl);
  renderWithProviders(<Drawer />);
  const entry = await screen.findByRole('button', { name: 'Send feedback' });
  await user.click(entry);
  await user.type(screen.getByRole('textbox', { name: 'Description' }), 'Feedback');
  await user.click(screen.getByRole('button', { name: 'Post feedback' }));
  expect(await screen.findByRole('link', { name: 'View issue' })).toHaveAttribute('href', issueUrl);
  await user.click(screen.getByRole('button', { name: 'Open drawer' }));
  await user.click(await screen.findByRole('button', { name: 'Send feedback' }));
  expect(screen.queryByRole('link', { name: 'View last issue' })).not.toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'GitHub Issues' })).toBeVisible();
  expect(screen.getByRole('textbox', { name: 'Description' })).toHaveValue('');
});

test('editing a failed draft starts a new submission and reopening clears it', async () => {
  const user = userEvent.setup();
  renderWithProviders(<FeedbackEntry />);
  const entry = await screen.findByRole('button', { name: 'Send feedback' });
  await user.click(entry);
  const description = screen.getByRole('textbox', { name: 'Description' });
  const send = screen.getByRole('button', { name: 'Post feedback' });
  submitFeedback.mockRejectedValueOnce(new Error('rate-limit'));
  await user.type(description, 'First draft');
  await user.click(send);
  expect(screen.getByRole('alert').textContent).toContain('Feedback limit reached');

  await user.type(description, ' with details');
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  submitFeedback.mockRejectedValueOnce(new TypeError('network'));
  await user.click(send);
  expect(submitFeedback.mock.lastCall[0].description).toBe('First draft with details');
  await user.click(screen.getByRole('button', { name: 'Close feedback' }));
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
    const closeBounds = screen
      .getByRole('button', { name: 'close navigation' })
      .getBoundingClientRect();
    const brand = screen.getByText('MacroMapper');
    expect(brand.getBoundingClientRect().right).toBeLessThanOrEqual(closeBounds.left);
    expect(closeBounds.right).toBeLessThanOrEqual(width);
    const feedbackButton = await screen.findByRole('button', { name: 'Send feedback' });
    await browserUser.click(feedbackButton);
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

    const group = screen.getByRole('group', { name: 'Feedback type' });
    const types = within(group);
    const feature = types.getByRole('button', { name: 'Feature' });
    const general = types.getByRole('button', { name: 'General' });
    const labelColor = getComputedStyle(feature).color;
    const selectedLabel = types.getByText('Feature', { selector: 'span' });
    const transitions = [];
    group.addEventListener('transitionrun', (event) => transitions.push(event.propertyName));

    await browserUser.click(feature);
    await expect.element(feature).toHaveAttribute('aria-pressed', 'true');
    expect(types.getAllByRole('button', { pressed: true })).toHaveLength(1);
    const selected = feature.getBoundingClientRect();
    expect(selected.right).toBeLessThanOrEqual(bounds.right);
    expect(getComputedStyle(feature).color).toBe(labelColor);
    expect(getComputedStyle(general).color).toBe(labelColor);
    expect(selectedLabel.getBoundingClientRect().left).toBeCloseTo(selected.left, 0);
    expect(getComputedStyle(selectedLabel).color).not.toBe(labelColor);
    if (matchMedia('(prefers-reduced-motion: no-preference)').matches) {
      await vi.waitFor(() => expect(transitions).toEqual(['clip-path']));
    }

    await browserUser.click(screen.getByRole('button', { name: 'Close feedback' }));
    await expect.element(dialog).not.toBeInTheDocument();
    await expect.element(feedbackButton).toHaveFocus();
  });
});
