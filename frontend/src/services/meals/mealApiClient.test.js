import { apiFetch } from '../http/requestClient';
import {
  createDraftAdjustment,
  createFood,
  createMealFromDraft,
  createMealProposal,
  deleteMeal,
  fetchDailyDiary,
  followUpMealProposal,
  searchFoods,
  setDayCompletion,
  updateMealFromDraft,
} from './mealApiClient';

vi.mock('../http/requestClient', () => ({
  apiFetch: vi.fn(),
}));

describe('mealApiClient', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    apiFetch.mockResolvedValue(
      Response.json({
        applied: true,
        change_summary: 'Added apple',
        proposal: { id: 90, title: 'Apple snack', meal_items: [] },
      }),
    );
  });

  test('sends a structured food and scopes My Foods to the signed-in account', async () => {
    const payload = {
      name: 'Rice',
      origin: 'generic',
      visibility: 'public',
      definition: { serving_quantity: '100', serving_unit: 'g', nutrients: { calories: '120' } },
    };
    const saved = { id: 7, current_version: { id: 8 }, submitted_version: { id: 9 } };
    apiFetch
      .mockResolvedValueOnce(Response.json(saved))
      .mockResolvedValueOnce(Response.json([saved]));
    await expect(createFood(payload)).resolves.toEqual(saved);
    expect(apiFetch).toHaveBeenCalledWith('/api/food-items/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    await expect(searchFoods('Rice', { mine: true })).resolves.toEqual([saved]);
    expect(apiFetch).toHaveBeenLastCalledWith('/api/food-items/?search=Rice&mine=true', undefined);
  });

  test('does not treat an incomplete food response as a confirmed save', async () => {
    apiFetch.mockResolvedValueOnce(Response.json({ id: 7 }));
    await expect(createFood({})).rejects.toThrow('Could not confirm the save');
  });

  test('deletes only the version reviewed, preserving timestamp precision and conflict status', async () => {
    apiFetch.mockResolvedValueOnce(Response.json({ detail: 'Entry changed.' }, { status: 409 }));
    await expect(deleteMeal(42, '2026-08-16T11:00:00.123456+00:00')).rejects.toMatchObject({
      status: 409,
      message: 'Entry changed.',
    });
    expect(apiFetch).toHaveBeenCalledExactlyOnceWith(
      '/api/meal-entries/42/?expected_updated_at=2026-08-16T11%3A00%3A00.123456%2B00%3A00',
      { method: 'DELETE' },
    );
  });

  test('preserves conflict status and guidance for a stale meal draft', async () => {
    apiFetch.mockResolvedValueOnce(
      Response.json({ detail: 'Review newer foods.' }, { status: 409 }),
    );
    await expect(
      updateMealFromDraft(7, { expected_updated_at: '2026-08-16T11:00:00.123456Z' }),
    ).rejects.toMatchObject({ status: 409, message: 'Review newer foods.' });
  });

  test('starts a draft adjustment without a proposal ID', async () => {
    const payload = {
      change_request: 'Add an apple',
      entry_date: '2026-08-17',
      title: '',
      notes: '',
      meal_items: [],
    };

    await expect(createDraftAdjustment(payload)).resolves.toEqual({
      applied: true,
      change_summary: 'Added apple',
      proposal: { id: 90, title: 'Apple snack', meal_items: [] },
    });

    expect(apiFetch).toHaveBeenCalledWith('/api/meal-proposals/adjustments/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  });

  test('sends all reviewed fields for a follow-up to an existing proposal', async () => {
    const meal_items = [{ key: 'apple', servings: '1' }];

    await followUpMealProposal(90, {
      change_request: 'Add cinnamon',
      title: 'Apple snack',
      notes: 'Use the homemade version.',
      entry_date: '2026-08-17',
      meal_items,
    });

    expect(apiFetch).toHaveBeenCalledWith('/api/meal-proposals/90/follow-up/', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        change_request: 'Add cinnamon',
        title: 'Apple snack',
        notes: 'Use the homemade version.',
        entry_date: '2026-08-17',
        meal_items,
      }),
    });
  });

  test('creates a meal from the complete reviewed draft', async () => {
    const draft = {
      entry_date: '2026-08-30',
      title: 'Trail lunch',
      notes: '',
      meal_items: [{ key: 'apple', servings: '1' }],
    };

    await createMealFromDraft(draft);

    expect(apiFetch).toHaveBeenCalledWith('/api/meal-entries/drafts/', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(draft),
    });
  });

  test('updates an existing meal from the complete reviewed draft', async () => {
    const draft = {
      entry_date: '2026-08-30',
      title: 'Trail lunch',
      notes: 'Adjusted after review.',
      meal_items: [{ key: 'apple', servings: '2' }],
    };

    await updateMealFromDraft(42, draft);

    expect(apiFetch).toHaveBeenCalledWith('/api/meal-entries/42/draft/', {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(draft),
    });
  });

  test('returns a retry message when the diary request fails to reach the server', async () => {
    apiFetch.mockRejectedValueOnce(new TypeError('Failed to fetch'));

    await expect(fetchDailyDiary('2026-11-23')).rejects.toThrow(
      'Could not load this day. Please try again.',
    );
  });

  test('uses entry_date and rejects obsolete diary and proposal shapes', async () => {
    apiFetch.mockResolvedValueOnce(
      Response.json({ entry_date: '2026-11-23', meals: [], totals: [] }),
    );
    await expect(fetchDailyDiary('2026-11-23')).rejects.toThrow('Could not read this day');
    expect(apiFetch).toHaveBeenCalledWith(
      '/api/meal-entries/daily/?entry_date=2026-11-23',
      expect.any(Object),
    );
    apiFetch.mockResolvedValueOnce(Response.json({ id: 90, name: 'Lunch', items: [] }));
    await expect(
      createMealProposal({ entry_date: '2026-11-23', original_description: 'Apple' }),
    ).rejects.toThrow('Could not parse estimation response');
  });

  test('reads the completion flag even without meals and rejects a missing flag', async () => {
    const day = { entry_date: '2026-11-23', meal_entries: [], totals: [] };
    apiFetch.mockResolvedValueOnce(Response.json({ ...day, is_complete: true }));
    await expect(fetchDailyDiary(day.entry_date)).resolves.toMatchObject({ is_complete: true });
    apiFetch.mockResolvedValueOnce(Response.json(day));
    await expect(fetchDailyDiary(day.entry_date)).rejects.toThrow('Could not read this day');
  });

  test('sets an explicit day status and verifies the saved date and value', async () => {
    const payload = { entry_date: '2026-11-23', is_complete: false };
    apiFetch.mockResolvedValueOnce(Response.json(payload));
    await expect(setDayCompletion(payload.entry_date, false)).resolves.toBe(false);
    expect(apiFetch).toHaveBeenCalledWith('/api/meal-entries/daily/completion/', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    apiFetch.mockResolvedValueOnce(Response.json(payload));
    await expect(setDayCompletion('2026-11-24', false)).rejects.toThrow('Could not confirm');
    apiFetch.mockResolvedValueOnce(Response.json(payload));
    await expect(setDayCompletion(payload.entry_date, true)).rejects.toThrow('Could not confirm');
  });

  test('rejects a diary response missing its totals', async () => {
    apiFetch.mockResolvedValueOnce(
      Response.json({ entry_date: '2026-11-23', is_complete: false, meal_entries: [] }),
    );

    await expect(fetchDailyDiary('2026-11-23')).rejects.toThrow(
      'Could not read this day. Please try again.',
    );
  });

  test('does not silently drop an obsolete catalog filter', async () => {
    await expect(searchFoods('apple', { provenance: 'official' })).rejects.toThrow(
      'Unsupported catalog filter',
    );
    expect(apiFetch).not.toHaveBeenCalled();
  });

  test('combines catalog query and filter parameters', async () => {
    apiFetch.mockResolvedValueOnce(Response.json([{ id: 1, name: 'Apple' }]));

    const results = await searchFoods('apple', {
      limit: 26,
      offset: 20,
      visibility: 'private',
      producer: 'Example Orchard',
      holistic_provenance: 'official',
      origin: 'branded',
    });

    expect(results).toEqual([{ id: 1, name: 'Apple' }]);
    expect(apiFetch).toHaveBeenCalledWith(
      '/api/food-items/?search=apple&limit=26&offset=20&visibility=private&producer=Example+Orchard&holistic_provenance=official&origin=branded',
      undefined,
    );
  });
});
