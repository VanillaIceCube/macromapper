import { createContext, use, useEffect, useState } from 'react';
import { Navigate, useLocation, useMatch } from 'react-router';
import { connectionReturnTo } from '../../services/authentication/authRedirect';
import { discoverMcp } from '../../services/connections/connectionsClient';

export const McpAvailabilityContext = createContext('loading');

export function McpAvailabilityProvider({ signedIn, children }) {
  const connectionRoute = useMatch('/connections/*');
  const { pathname, search } = useLocation();
  const returningToConnection =
    pathname === '/login' && connectionReturnTo(new URLSearchParams(search).get('next'));
  const needsDiscovery = Boolean(signedIn || connectionRoute || returningToConnection);
  const [availability, setAvailability] = useState('loading');
  useEffect(() => {
    if (!needsDiscovery || availability !== 'loading') return;
    const controller = new AbortController();
    async function load() {
      const result = await discoverMcp(controller.signal).catch(() => 'error');
      if (!controller.signal.aborted) setAvailability(result);
    }
    load();
    return () => controller.abort();
  }, [needsDiscovery, availability]);
  return <McpAvailabilityContext value={availability}>{children}</McpAvailabilityContext>;
}

export default function McpRouteGuard({ children }) {
  const availability = use(McpAvailabilityContext);
  if (availability === 'loading') return <p role="status">Loading connections…</p>;
  if (availability === 'error') throw new Error('Could not check MCP availability.');
  if (availability === 'disabled') return <Navigate to="/" replace />;
  return children;
}
