import { apiFetch } from '../http/requestClient';
import {
  createDraftAdjustment,
  createMealFromDraft,
  createMealProposal,
  fetchDailyDiary,
  followUpMealProposal,
  searchFoods,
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

  test('rejects a diary response missing its totals', async () => {
    apiFetch.mockResolvedValueOnce(Response.json({ entry_date: '2026-11-23', meal_entries: [] }));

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
