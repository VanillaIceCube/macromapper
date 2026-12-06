import { apiFetch } from '../http/requestClient';
import {
  feedbackBoardUrl,
  repositoryIssuesUrl,
  loadFeedbackRepository,
  submitFeedback,
} from './feedbackClient';

const repository = 'owner/feedback-destination';

vi.mock('../http/requestClient', () => ({ apiFetch: vi.fn() }));

test('posts only the original input and confirmed repository to the public endpoint', async () => {
  apiFetch.mockResolvedValueOnce({ status: 201, json: async () => ({ issue_number: 123 }) });
  await expect(
    submitFeedback({
      repository,
      submissionId: 'example',
      kind: 'bug',
      description: ' Useful! ',
      page: '/private',
      token: 'secret',
    }),
  ).resolves.toBe(repositoryIssuesUrl(repository) + '/123');
  expect(apiFetch).toHaveBeenCalledWith('/api/feedback/public/', {
    method: 'POST',
    referrerPolicy: 'no-referrer',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      submission_id: 'example',
      kind: 'bug',
      description: ' Useful! ',
      repository,
    }),
  });
});

test('rejects success without an issue number', async () => {
  apiFetch.mockResolvedValueOnce({ status: 200, json: async () => ({}) });
  await expect(submitFeedback({ description: 'Example', repository })).rejects.toThrow();
});

test.each([429, 500])('reports HTTP %i as a failure', async (status) => {
  apiFetch.mockResolvedValueOnce({ status });
  await expect(submitFeedback({ description: 'Example', repository })).rejects.toThrow();
});

test('discovery uses the authenticated backend repository and hides disabled publishing', async () => {
  apiFetch.mockResolvedValueOnce({
    ok: true,
    json: async () => ({ repository: 'owner/other-app' }),
  });
  await expect(loadFeedbackRepository()).resolves.toBe('owner/other-app');
  expect(feedbackBoardUrl('owner/other-app')).toBe('https://github.com/owner/other-app/issues');
  apiFetch.mockResolvedValueOnce({ ok: true, json: async () => ({ repository: null }) });
  await expect(loadFeedbackRepository()).resolves.toBeNull();
  apiFetch.mockResolvedValueOnce({
    ok: true,
    json: async () => ({ repository: 'evil.test/../../private' }),
  });
  await expect(loadFeedbackRepository()).rejects.toThrow();
});
