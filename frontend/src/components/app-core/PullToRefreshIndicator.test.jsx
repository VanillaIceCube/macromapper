import { render, screen } from '@testing-library/react';
import PullToRefreshIndicator from './PullToRefreshIndicator';

test('announces pull, release and refresh only while active', () => {
  const { rerender } = render(<PullToRefreshIndicator />);
  expect(screen.queryByRole('status')).not.toBeInTheDocument();
  rerender(<PullToRefreshIndicator isPulling />);
  expect(screen.getByRole('status')).toHaveAccessibleName('Pull to refresh');
  rerender(<PullToRefreshIndicator isPulling refreshReady />);
  expect(screen.getByRole('status')).toHaveAccessibleName('Release to refresh');
  rerender(<PullToRefreshIndicator isRefreshing />);
  expect(screen.getByRole('status')).toHaveAccessibleName('Refreshing');
  rerender(<PullToRefreshIndicator />);
  expect(screen.queryByRole('status')).not.toBeInTheDocument();
});
