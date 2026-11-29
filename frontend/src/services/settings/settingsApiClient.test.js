import { apiFetch } from '../http/requestClient';
import { fetchSettings } from './settingsApiClient';

vi.mock('../http/requestClient', () => ({ apiFetch: vi.fn() }));

test('loads the account settings object and forwards cancellation', async () => {
  const signal = new AbortController().signal;
  apiFetch.mockResolvedValueOnce(Response.json({}));

  await expect(fetchSettings(signal)).resolves.toEqual({});
  expect(apiFetch).toHaveBeenCalledWith('/api/settings/', { signal });
});

test.each([[], 'invalid', 7])('rejects a non-object settings response (%j)', async (value) => {
  apiFetch.mockResolvedValueOnce(Response.json(value));

  await expect(fetchSettings()).rejects.toThrow('Invalid settings response.');
});

test('rejects a successful response containing JSON null', async () => {
  apiFetch.mockResolvedValueOnce(Response.json(null));
  await expect(fetchSettings()).rejects.toThrow('Could not load settings.');
});
