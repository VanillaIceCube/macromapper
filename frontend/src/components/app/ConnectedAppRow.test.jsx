import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../test-helpers/utils';
import ConnectedAppRow from './ConnectedAppRow';

test('identifies the connected client and blocks repeated revocation while disabled', async () => {
  const user = userEvent.setup();
  const props = { name: 'Diary reader', clientId: 'demo-client', onRevoke: vi.fn() };
  const { rerender } = renderWithProviders(<ConnectedAppRow {...props} />);
  expect(screen.getByRole('heading', { name: props.name })).toBeVisible();
  expect(screen.getByRole('definition')).toHaveTextContent(props.clientId);
  const revoke = screen.getByRole('button', { name: 'Revoke Diary reader' });
  await user.click(revoke);
  expect(props.onRevoke).toHaveBeenCalledTimes(1);
  rerender(<ConnectedAppRow {...props} disabled />);
  expect(revoke).toBeDisabled();
  revoke.click();
  expect(props.onRevoke).toHaveBeenCalledTimes(1);
});
