import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../test-helpers/utils';
import RequestStatus from './RequestStatus';

test('announces a pending request without offering a second request', () => {
  renderWithProviders(<RequestStatus>Loading items…</RequestStatus>);
  expect(screen.getByRole('status')).toHaveTextContent('Loading items…');
  expect(screen.queryByRole('button')).not.toBeInTheDocument();
});

test('retries the failed request from the status panel', async () => {
  const retry = vi.fn();
  renderWithProviders(<RequestStatus onRetry={retry}>Couldn’t load items.</RequestStatus>);
  expect(screen.getByRole('alert')).toHaveTextContent('Couldn’t load items.');
  await userEvent.setup().click(screen.getByRole('button', { name: 'Retry' }));
  expect(retry).toHaveBeenCalledOnce();
});
