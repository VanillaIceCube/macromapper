import { act, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router';
import { discoverMcp } from '../../services/connections/connectionsClient';
import McpRouteGuard, { McpAvailabilityProvider } from './McpAvailability';
import RouteContent from './RouteContent';

vi.mock('../../services/connections/connectionsClient', () => ({ discoverMcp: vi.fn() }));

function openRoute(path = '/connections') {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <McpAvailabilityProvider signedIn={false}>
        <RouteContent>
          <Routes>
            <Route path="/" element={<p>Home</p>} />
            <Route
              path="/connections"
              element={
                <McpRouteGuard>
                  <p>Connection page</p>
                </McpRouteGuard>
              }
            />
          </Routes>
        </RouteContent>
      </McpAvailabilityProvider>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  discoverMcp.mockReset();
});

test('leaves a signed-out visit to the home page alone', () => {
  openRoute('/');
  expect(screen.getByText('Home')).toBeVisible();
  expect(discoverMcp).not.toHaveBeenCalled();
});

test('waits for discovery before opening an enabled connection page', async () => {
  const pending = Promise.withResolvers();
  discoverMcp.mockReturnValue(pending.promise);
  openRoute();
  expect(screen.getByRole('status')).toHaveTextContent('Loading connections');
  await act(() => pending.resolve('enabled'));
  expect(await screen.findByText('Connection page')).toBeVisible();
  expect(discoverMcp).toHaveBeenCalledTimes(1);
});

test('redirects home when MCP is disabled', async () => {
  discoverMcp.mockResolvedValue('disabled');
  openRoute();
  expect(await screen.findByText('Home')).toBeVisible();
});

test('offers recovery when discovery fails', async () => {
  discoverMcp.mockRejectedValue(new TypeError('offline'));
  openRoute();
  expect(await screen.findByRole('button', { name: 'Reload page' })).toBeVisible();
});
