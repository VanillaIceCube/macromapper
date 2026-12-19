import { apiFetch } from '../http/requestClient';
import { getResponseErrorMessage, safeReadJson } from '../http/apiResponse';

function jsonRequest(method, payload) {
  return {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  };
}

async function requestMeal(path, options, failureMessage, networkMessage = failureMessage) {
  let response;
  try {
    response = await apiFetch(path, options);
  } catch (error) {
    throw new Error(networkMessage, { cause: error });
  }
  if (!response.ok) {
    const error = new Error(await getResponseErrorMessage(response, failureMessage));
    error.status = response.status;
    throw error;
  }
  return response;
}

const isMeal = (meal) => typeof meal?.title === 'string' && Array.isArray(meal.meal_items);

export async function fetchDailyDiary(date, signal) {
  const response = await requestMeal(
    `/api/meal-entries/daily/?entry_date=${encodeURIComponent(date)}`,
    { signal },
    'Could not load this day.',
    'Could not load this day. Please try again.',
  );
  const result = await safeReadJson(response);
  if (
    result?.entry_date !== date ||
    typeof result.is_complete !== 'boolean' ||
    !Array.isArray(result.meal_entries) ||
    !result.meal_entries.every(isMeal) ||
    !Array.isArray(result.totals)
  ) {
    throw new Error('Could not read this day. Please try again.');
  }
  return result;
}

export async function setDayCompletion(date, isComplete) {
  const response = await requestMeal(
    '/api/meal-entries/daily/completion/',
    jsonRequest('PUT', { entry_date: date, is_complete: isComplete }),
    'Could not update this day. Please try again.',
  );
  const result = await safeReadJson(response);
  if (result?.entry_date !== date || result.is_complete !== isComplete) {
    throw new Error('Could not confirm this change. Refresh the diary.');
  }
  return result.is_complete;
}

const saveNetworkMessage = 'Could not save this meal. Your draft is still here. Please try again.';

export async function createMealFromDraft(payload) {
  await requestMeal(
    '/api/meal-entries/drafts/',
    jsonRequest('POST', payload),
    'Could not save this meal.',
    saveNetworkMessage,
  );
}

export async function updateMealFromDraft(mealEntryId, payload) {
  await requestMeal(
    `/api/meal-entries/${mealEntryId}/draft/`,
    jsonRequest('PUT', payload),
    'Could not save this meal.',
    saveNetworkMessage,
  );
}

export async function deleteMeal(mealEntryId, expectedUpdatedAt) {
  await requestMeal(
    `/api/meal-entries/${mealEntryId}/?expected_updated_at=${encodeURIComponent(expectedUpdatedAt)}`,
    { method: 'DELETE' },
    'Could not delete this meal.',
  );
}

export async function createMealProposal(payload) {
  const response = await requestMeal(
    '/api/meal-proposals/',
    jsonRequest('POST', payload),
    'Could not estimate this meal.',
    'Could not reach the server. Your meal description is still here. Please try again.',
  );
  const proposal = await safeReadJson(response);
  if (!isMeal(proposal)) throw new Error('Could not parse estimation response.');
  return proposal;
}

export async function updateMealProposal(proposalId, payload) {
  await requestMeal(
    `/api/meal-proposals/${proposalId}/`,
    jsonRequest('PATCH', payload),
    'Could not save your meal draft.',
    saveNetworkMessage,
  );
}

export async function acceptMealProposal(proposalId, review) {
  await requestMeal(
    `/api/meal-proposals/${proposalId}/accept/`,
    review ? jsonRequest('POST', review) : { method: 'POST' },
    'Could not add this meal to your diary.',
    saveNetworkMessage,
  );
}

async function requestAdjustment(path, payload) {
  const response = await requestMeal(
    path,
    jsonRequest('POST', payload),
    'Could not apply that adjustment. Your current meal is still here.',
    'Could not reach AI. Your current meal and adjustment are still here.',
  );
  const result = await safeReadJson(response);
  if (
    !isMeal(result?.proposal) ||
    typeof result.change_summary !== 'string' ||
    typeof result.applied !== 'boolean'
  )
    throw new Error('Could not parse adjustment response.');
  return result;
}

export const adjustMeal = (mealEntryId, payload) =>
  requestAdjustment(`/api/meal-entries/${mealEntryId}/adjustments/`, payload);

export const createDraftAdjustment = (payload) =>
  requestAdjustment('/api/meal-proposals/adjustments/', payload);

export const followUpMealProposal = (proposalId, payload) =>
  requestAdjustment(`/api/meal-proposals/${proposalId}/follow-up/`, payload);

export async function createFood(payload) {
  const uncertain = 'Could not confirm the save. Check the catalog before trying again.';
  const response = await requestMeal(
    '/api/food-items/',
    jsonRequest('POST', payload),
    'Could not save this food.',
    uncertain,
  );
  const food = await safeReadJson(response);
  if (!food?.id || !food.current_version?.id) throw new Error(uncertain);
  return food;
}

export const searchFoods = async (query, options = {}) => {
  const supported = [
    'ordering',
    'mine',
    'limit',
    'offset',
    'visibility',
    'producer',
    'holistic_provenance',
    'origin',
  ];
  if (Object.keys(options).some((key) => !supported.includes(key))) {
    throw new Error('Unsupported catalog filter.');
  }
  const params = new URLSearchParams({ search: query });
  if (options.mine) params.set('mine', 'true');
  if (options.ordering) params.set('ordering', options.ordering);
  if (options.limit) params.set('limit', String(options.limit));
  if (options.offset) params.set('offset', String(options.offset));
  if (options.visibility && options.visibility !== 'all')
    params.set('visibility', options.visibility);
  if (options.producer) params.set('producer', options.producer);
  if (options.holistic_provenance && options.holistic_provenance !== 'all') {
    params.set('holistic_provenance', options.holistic_provenance);
  }
  if (options.origin && options.origin !== 'all') {
    params.set('origin', options.origin);
  }
  const response = await requestMeal(`/api/food-items/?${params.toString()}`, undefined, '');
  const results = await safeReadJson(response);
  if (!Array.isArray(results)) throw new Error();
  return results;
};
