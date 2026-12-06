import { apiFetch } from '../http/requestClient';

export function repositoryIssuesUrl(repository) {
  if (!/^[A-Za-z0-9-]+\/[A-Za-z0-9_.-]+$/.test(repository))
    throw new Error('Invalid feedback repository.');
  return 'https://github.com/' + repository + '/issues';
}

export function feedbackBoardUrl(repository) {
  const issuesUrl = repositoryIssuesUrl(repository);
  return repository.toLowerCase() === 'vanillaicecube/macromapper'
    ? issuesUrl + '/views/MDQ6VmlldzM3NTY2'
    : issuesUrl;
}

export async function loadFeedbackRepository(signal) {
  const response = await apiFetch('/api/feedback/public/config/', {
    signal,
    referrerPolicy: 'no-referrer',
  });
  if (!response.ok || response.redirected) return null;
  const { repository } = await response.json();
  if (!repository) return null;
  repositoryIssuesUrl(repository);
  return repository;
}

export async function submitFeedback({ submissionId, kind, description, repository }) {
  const issuesUrl = repositoryIssuesUrl(repository);
  const response = await apiFetch('/api/feedback/public/', {
    method: 'POST',
    referrerPolicy: 'no-referrer',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      submission_id: submissionId,
      kind,
      description,
      repository,
    }),
  });
  if (response.status === 429) throw new Error('rate-limit');
  if (![200, 201].includes(response.status) || response.redirected)
    throw new Error('Feedback submission failed.');
  const { issue_number: number } = await response.json();
  if (!Number.isSafeInteger(number) || number < 1) throw new Error('Missing GitHub issue.');
  return issuesUrl + '/' + number;
}
