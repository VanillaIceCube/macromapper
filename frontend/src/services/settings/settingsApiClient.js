import { readOkJson } from '../http/apiResponse';
import { apiFetch } from '../http/requestClient';

export async function fetchSettings(signal) {
  const response = await apiFetch('/api/settings/', { signal });
  const data = await readOkJson(response, 'Could not load settings.');
  if (typeof data !== 'object' || Array.isArray(data)) {
    throw new Error('Invalid settings response.');
  }
  return data;
}
