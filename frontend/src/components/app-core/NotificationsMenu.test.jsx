vi.mock('@mui/material', async () => await vi.importActual('@mui/material'));
import { Route, Routes } from 'react-router';
import { fireEvent, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import NotificationsMenu from './NotificationsMenu';
import { renderWithProviders } from '../../test-helpers/utils';
import {
  clearAllNotifications,
  clearNotification,
  fetchNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from '../../services/notifications/notificationApiClient';

vi.mock('../../services/notifications/notificationApiClient', () => ({
  clearAllNotifications: vi.fn(),
  clearNotification: vi.fn(),
  fetchNotifications: vi.fn(),
  markAllNotificationsRead: vi.fn(),
  markNotificationRead: vi.fn(),
}));

const response = (body, ok = true) => ({
  ok,
  json: vi.fn().mockResolvedValue(body),
});

describe('NotificationsMenu', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.unstubAllEnvs();
    sessionStorage.clear();
    fetchNotifications.mockResolvedValue(response([]));
    clearAllNotifications.mockResolvedValue(response({ deleted: 1 }));
    clearNotification.mockResolvedValue(response(null));
    markAllNotificationsRead.mockResolvedValue(response({ updated: 1 }));
    markNotificationRead.mockResolvedValue(
      response({
        id: 1,
        title: 'Welcome to MacroMapper',
        message: 'Your private workspace is ready.',
        is_read: true,
        target_path: '/',
      }),
    );
  });

  test('keeps the unread label until Mark all read succeeds', async () => {
    const user = userEvent.setup();
    sessionStorage.setItem('accessToken', 'access');
    fetchNotifications.mockResolvedValue(
      response([{ id: 1, title: 'Welcome', message: 'Your account is ready.', is_read: false }]),
    );
    let complete;
    markAllNotificationsRead.mockReturnValueOnce(
      new Promise((resolve) => {
        complete = resolve;
      }),
    );
    renderWithProviders(<NotificationsMenu />);

    await user.click(screen.getByLabelText('notifications'));
    await user.click(await screen.findByRole('button', { name: 'Mark all read' }));
    expect(screen.getByRole('button', { name: /Marking/ })).toBeDisabled();
    expect(screen.getByText('Unread')).toBeVisible();

    complete(response({ updated: 1 }));
    expect(await screen.findByRole('button', { name: 'Clear all' })).toBeEnabled();
    expect(screen.queryByText('Unread')).not.toBeInTheDocument();
  });

  test('keeps unread notifications and retries Mark all read in place', async () => {
    const user = userEvent.setup();
    sessionStorage.setItem('accessToken', 'access');
    fetchNotifications.mockResolvedValue(
      response([{ id: 7, title: 'Welcome', message: 'Account ready', is_read: false }]),
    );
    markAllNotificationsRead.mockRejectedValueOnce(new TypeError('offline'));
    renderWithProviders(<NotificationsMenu />);

    await user.click(screen.getByLabelText('notifications'));
    await user.click(await screen.findByRole('button', { name: 'Mark all read' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not mark all as read.');
    expect(screen.getByRole('button', { name: 'Mark all read' })).toBeEnabled();

    await user.click(screen.getByRole('button', { name: 'Retry' }));
    expect(await screen.findByRole('button', { name: 'Clear all' })).toBeEnabled();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(markAllNotificationsRead).toHaveBeenCalledTimes(2);
    expect(fetchNotifications).toHaveBeenCalledOnce();
  });

  test('retries the failed action on the same item without reloading the inbox', async () => {
    const user = userEvent.setup();
    sessionStorage.setItem('accessToken', 'access');
    const items = [
      { id: 7, title: 'First', message: 'Welcome', is_read: true },
      { id: 9, title: 'Second', message: 'Ready', is_read: true },
    ];
    fetchNotifications.mockResolvedValue(response(items));
    clearNotification
      .mockResolvedValueOnce(response(null, false))
      .mockResolvedValueOnce(response(null));
    renderWithProviders(<NotificationsMenu />);
    await user.click(screen.getByLabelText('notifications'));
    const remove = await screen.findAllByRole('button', { name: /^Delete notification:/ });
    await user.click(remove[1]);
    expect(await screen.findByRole('alert')).toBeVisible();
    expect(screen.getAllByRole('button', { name: /^Delete notification:/ })).toHaveLength(2);
    await user.click(screen.getByRole('button', { name: 'Retry' }));
    await waitFor(() =>
      expect(screen.getAllByRole('button', { name: /^Delete notification:/ })).toHaveLength(1),
    );
    expect(clearNotification.mock.calls).toEqual([[9], [9]]);
    expect(fetchNotifications).toHaveBeenCalledOnce();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  test('confirms clearing notifications only after a successful retry', async () => {
    const user = userEvent.setup();
    sessionStorage.setItem('accessToken', 'access');
    fetchNotifications.mockResolvedValue(
      response([{ id: 7, title: 'Welcome', message: 'Ready', is_read: true }]),
    );
    clearAllNotifications
      .mockResolvedValueOnce(response(null, false))
      .mockResolvedValueOnce(response({ deleted: 1 }));
    renderWithProviders(<NotificationsMenu />);
    await user.click(screen.getByLabelText('notifications'));
    await user.click(await screen.findByRole('button', { name: 'Clear all' }));
    expect(await screen.findByRole('alert')).not.toHaveTextContent('Notifications cleared.');
    await user.click(screen.getByRole('button', { name: 'Retry' }));
    expect(await screen.findByText('Notifications cleared.')).toBeVisible();
    expect(clearAllNotifications).toHaveBeenCalledTimes(2);
    expect(fetchNotifications).toHaveBeenCalledOnce();
  });

  test('marks one notification as read in place before offering to delete it', async () => {
    sessionStorage.setItem('accessToken', 'access');
    const user = userEvent.setup();
    const notice = {
      id: 7,
      title: 'Print proofs',
      message: 'Print proofs',
      is_read: false,
      target_path: '/proofs',
    };
    fetchNotifications.mockResolvedValue(response([notice]));
    markNotificationRead
      .mockResolvedValueOnce({ ok: false })
      .mockResolvedValueOnce(response({ ...notice, is_read: true }));
    renderWithProviders(<NotificationsMenu />);
    const bell = screen.getByLabelText('notifications');
    expect(bell).toHaveAttribute('aria-expanded', 'false');
    await user.click(bell);

    const mark = await screen.findByRole('button', { name: 'Mark as read: Print proofs' });
    const row = screen.getByRole('button', { name: /^Print proofs Unread/ });
    expect(row).toBeVisible();
    expect(bell).toHaveAttribute('aria-expanded', 'true');
    await user.click(mark);
    expect(await screen.findByText('Could not update that notification.')).toBeVisible();
    expect(row).toHaveAccessibleName(/^Print proofs Unread/);
    expect(screen.queryByRole('button', { name: /^Delete notification:/ })).not.toBeInTheDocument();
    await user.click(mark);
    const trash = await screen.findByRole('button', { name: 'Delete notification: Print proofs' });
    expect(row).toHaveAccessibleName(/^Print proofs/);
    expect(markNotificationRead).toHaveBeenCalledWith(7);
    expect(clearNotification).not.toHaveBeenCalled();
    await user.click(trash);
    expect(clearNotification).toHaveBeenCalledWith(7);
    expect(await screen.findByText('No notifications yet.')).toBeVisible();
  });

  test('renders MacroMapper notifications', async () => {
    const user = userEvent.setup();
    sessionStorage.setItem('accessToken', 'access');
    fetchNotifications.mockResolvedValue(
      response([
        {
          id: 1,
          title: 'Welcome to MacroMapper',
          message: 'Your private workspace is ready.',
          is_read: false,
          target_path: '/',
        },
      ]),
    );
    renderWithProviders(<NotificationsMenu />);

    await waitFor(() => expect(fetchNotifications).toHaveBeenCalled());
    await user.click(screen.getByLabelText('notifications'));

    expect(getComputedStyle(screen.getByText('Welcome to MacroMapper')).fontWeight).toBe('700');
    expect(screen.getByText('Your private workspace is ready.')).toBeInTheDocument();
    await user.click(screen.getByText('Mark all read'));
    expect(markAllNotificationsRead).toHaveBeenCalledWith();
  });
  test.each(['network', 'malformed'])(
    'retries a failed load without reporting an empty inbox (%s)',
    async (failure) => {
      sessionStorage.setItem('accessToken', 'access');
      if (failure === 'network') fetchNotifications.mockRejectedValueOnce(new Error('offline'));
      else fetchNotifications.mockResolvedValueOnce(response({ invalid: true }));
      fetchNotifications.mockResolvedValueOnce(response([]));
      renderWithProviders(<NotificationsMenu />);
      await userEvent.click(screen.getByLabelText('notifications'));
      expect(
        await screen.findByText('Notifications are unavailable right now.'),
      ).toBeInTheDocument();
      expect(screen.queryByText('No notifications yet.')).not.toBeInTheDocument();
      await userEvent.click(screen.getByRole('button', { name: 'Retry' }));
      expect(await screen.findByText('No notifications yet.')).toBeInTheDocument();
      expect(fetchNotifications).toHaveBeenCalledTimes(2);
    },
  );
  test('keeps failed clear actions visible and allows retry', async () => {
    sessionStorage.setItem('accessToken', 'access');
    fetchNotifications.mockResolvedValue(
      response([{ id: 1, title: 'Parity notice', message: 'Parity message', is_read: true }]),
    );
    clearNotification.mockResolvedValueOnce({ ok: false }).mockResolvedValueOnce({ ok: true });
    renderWithProviders(<NotificationsMenu />);
    await userEvent.click(screen.getByLabelText('notifications'));
    await screen.findByText('Parity notice');
    await userEvent.click(screen.getByRole('button', { name: /^Delete notification:/ }));
    expect(await screen.findByText('Could not clear that notification.')).toBeInTheDocument();
    expect(screen.getByText('Parity notice')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: /^Delete notification:/ }));
    await waitFor(() => expect(screen.queryByText('Parity notice')).not.toBeInTheDocument());
  });
  test.each(['http', 'json', 'wrong-id'])(
    'keeps unread records and the popover after failed mark-read (%s)',
    async (failure) => {
      sessionStorage.setItem('accessToken', 'access');
      fetchNotifications.mockResolvedValue(
        response([
          {
            id: 1,
            title: 'Parity notice',
            message: 'Parity message',
            is_read: false,
            target_path: '/must-not-navigate',
          },
        ]),
      );
      markNotificationRead.mockResolvedValue(
        failure === 'http'
          ? { ok: false }
          : {
              ok: true,
              json: async () => {
                if (failure === 'json') throw new Error('Invalid JSON');
                return { id: 99, is_read: true };
              },
            },
      );
      renderWithProviders(<NotificationsMenu />);
      await userEvent.click(screen.getByLabelText('notifications'));
      await userEvent.click(await screen.findByText('Parity notice'));
      expect(await screen.findByText('Could not update that notification.')).toBeInTheDocument();
      expect(screen.getByRole('button', { name: 'Mark all read' })).toBeEnabled();
      expect(screen.getByText('Parity notice')).toBeInTheDocument();
    },
  );
  test('blocks item and bulk actions through mark-read response parsing', async () => {
    sessionStorage.setItem('accessToken', 'access');
    const notification = {
      id: 1,
      title: 'Parity notice',
      message: 'Parity message',
      is_read: false,
    };
    fetchNotifications.mockResolvedValue(response([notification]));
    let resolveJson;
    markNotificationRead.mockResolvedValue({
      ok: true,
      json: () =>
        new Promise((resolve) => {
          resolveJson = resolve;
        }),
    });
    renderWithProviders(<NotificationsMenu />);
    await userEvent.click(screen.getByLabelText('notifications'));
    await userEvent.click(await screen.findByText('Parity notice'));
    expect(screen.getByRole('button', { name: /^Mark as read:/ })).toBeDisabled();
    expect(screen.getByRole('progressbar')).toBeVisible();
    expect(screen.getByText('Unread')).toBeVisible();
    expect(screen.getByRole('button', { name: 'Mark all read' })).toBeDisabled();
    fireEvent.click(screen.getByRole('button', { name: /^Mark as read:/ }));
    expect(clearNotification).not.toHaveBeenCalled();
    resolveJson({ ...notification, is_read: true });
    await waitFor(() => expect(screen.getByRole('button', { name: 'Clear all' })).toBeEnabled());
  });
  test('blocks item actions while a bulk clear is pending and preserves records on failure', async () => {
    sessionStorage.setItem('accessToken', 'access');
    fetchNotifications.mockResolvedValue(
      response([{ id: 1, title: 'Parity notice', message: 'Parity message', is_read: true }]),
    );
    let resolveClear;
    clearAllNotifications.mockReturnValueOnce(
      new Promise((resolve) => {
        resolveClear = resolve;
      }),
    );
    renderWithProviders(<NotificationsMenu />);
    await userEvent.click(screen.getByLabelText('notifications'));
    await userEvent.click(await screen.findByRole('button', { name: 'Clear all' }));
    expect(screen.getByRole('button', { name: /^Delete notification:/ })).toBeDisabled();
    resolveClear({ ok: false });
    expect(await screen.findByText('Could not clear notifications.')).toBeInTheDocument();
    expect(screen.getByText('Parity notice')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Clear all' })).toBeEnabled();
  });
});

describe('NotificationsMenu response and navigation', () => {
  const notification = {
    id: 1,
    title: 'Notification title',
    message: 'Notification message',
    is_read: false,
    target_path: '/notification-target',
  };

  beforeEach(() => {
    vi.clearAllMocks();
    sessionStorage.clear();
    sessionStorage.setItem('accessToken', 'access');
  });
  test.each([
    null,
    {},
    'unexpected',
    1,
    ...['title', 'message'].flatMap((field) =>
      [{ text: 'bad' }, ['bad'], 42, true].map((value) => [{ ...notification, [field]: value }]),
    ),
  ])('keeps the menu usable for malformed notification JSON: %j', async (body) => {
    fetchNotifications
      .mockResolvedValueOnce({ ok: true, json: async () => body })
      .mockResolvedValue({ ok: true, json: async () => [notification] });
    const user = userEvent.setup();
    renderWithProviders(<NotificationsMenu />);
    await user.click(screen.getByLabelText('notifications'));
    expect(await screen.findByText('Notifications are unavailable right now.')).toBeVisible();
    expect(screen.getByRole('button', { name: /Retry/i })).toBeEnabled();
    await user.click(screen.getByRole('button', { name: /Retry/i }));
    expect(await screen.findByText(notification.message)).toBeVisible();
    expect(screen.queryByText('Notifications are unavailable right now.')).not.toBeInTheDocument();
  });

  test.each([
    ['title', {}],
    ['message', []],
    ['target_path', {}],
    ['is_read', 'true'],
  ])(
    'keeps the cached row and prevents navigation after malformed %s in mark-read',
    async (field, value) => {
      fetchNotifications.mockResolvedValue({ ok: true, json: async () => [notification] });
      markNotificationRead
        .mockResolvedValueOnce({
          ok: true,
          json: async () => ({ ...notification, is_read: true, [field]: value }),
        })
        .mockResolvedValue({ ok: true, json: async () => ({ ...notification, is_read: true }) });
      const user = userEvent.setup();
      renderWithProviders(
        <Routes>
          <Route path="/" element={<NotificationsMenu />} />
          <Route path="/notification-target" element={<h1>Notification destination</h1>} />
        </Routes>,
      );
      await user.click(screen.getByLabelText('notifications'));
      await user.click(await screen.findByText(notification.message));
      expect(await screen.findByText('Could not update that notification.')).toBeVisible();
      expect(screen.getByText(notification.message)).toBeVisible();
      expect(
        screen.queryByRole('heading', { name: 'Notification destination' }),
      ).not.toBeInTheDocument();
      expect(screen.getByRole('button', { name: /^Mark as read:/ })).toBeEnabled();
      await user.click(screen.getByText(notification.message));
      expect(
        await screen.findByRole('heading', { name: 'Notification destination' }),
      ).toBeVisible();
      expect(markNotificationRead).toHaveBeenCalledTimes(2);
    },
  );
});
