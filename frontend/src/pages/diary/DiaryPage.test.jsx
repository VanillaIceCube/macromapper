import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import DiaryPage from './DiaryPage';
import {
  getSessionVersion,
  rotateSessionTokens,
  startSession,
} from '../../services/authentication/sessionState';
import { renderWithProviders } from '../../test-helpers/utils';
import {
  acceptMealProposal,
  adjustMeal,
  createDraftAdjustment,
  createMealFromDraft,
  createMealProposal,
  deleteMeal,
  fetchDailyDiary,
  followUpMealProposal,
  searchFoods,
  updateMealProposal,
  updateMealFromDraft,
} from '../../services/meals/mealApiClient';

vi.mock('../../services/meals/mealApiClient', () => ({
  acceptMealProposal: vi.fn(),
  adjustMeal: vi.fn(),
  createDraftAdjustment: vi.fn(),
  createMealProposal: vi.fn(),
  createMealFromDraft: vi.fn(),
  deleteMeal: vi.fn(),
  fetchDailyDiary: vi.fn(),
  followUpMealProposal: vi.fn(),
  searchFoods: vi.fn(),
  updateMealProposal: vi.fn(),
  updateMealFromDraft: vi.fn(),
}));

async function chooseMealAction(user, mealName, action) {
  await user.click(await screen.findByRole('button', { name: `More actions for ${mealName}` }));
  const menu = await screen.findByRole('menu', { name: `Actions for ${mealName}` });
  await user.click(within(menu).getByRole('menuitem', { name: action }));
}

const deferred = () => {
  let resolve;
  const promise = new Promise((settle) => {
    resolve = settle;
  });
  return { promise, resolve };
};

const responsiveStylesFor = (element) => {
  const generatedClasses = [...element.classList].filter((className) =>
    className.startsWith('css-'),
  );
  const matches = [];

  const collectRules = (rules, condition = 'base') => {
    Array.from(rules).forEach((rule) => {
      if (rule.cssRules?.length) {
        const nestedCondition = rule.conditionText ? `@media ${rule.conditionText}` : condition;
        collectRules(rule.cssRules, nestedCondition);
      } else if (
        rule.selectorText &&
        generatedClasses.some((className) => rule.selectorText.includes(`.${className}`))
      ) {
        matches.push(`${condition} ${rule.cssText}`);
      }
    });
  };

  Array.from(document.styleSheets).forEach((styleSheet) => collectRules(styleSheet.cssRules));
  return matches.join('\n');
};

const apple = {
  id: 7,
  name: 'Apple',
  provider_name: '',
  scope: 'personal',
  current_version: {
    id: 9,
    serving_quantity: '1.000',
    serving_unit: 'item',
    serving_label: 'one apple',
    provenance: 'user_entered',
    confidence_score: null,
    portion_options: [
      {
        key: 'base',
        label: 'one apple',
        unit_label: 'serving',
        serving_multiplier: '1',
      },
      {
        key: 'half',
        label: 'half apple',
        unit_label: 'half apple',
        serving_multiplier: '0.5',
      },
    ],
    nutrients: [
      { key: 'calories', name: 'Calories', unit: 'kcal', amount: '95.0000' },
      { key: 'protein', name: 'Protein', unit: 'g', amount: '0.5000' },
      { key: 'carbohydrates', name: 'Carbohydrates', unit: 'g', amount: '25.0000' },
      { key: 'fat', name: 'Fat', unit: 'g', amount: '0.3000' },
    ],
    sources: [],
    components: [],
  },
};

const estimatedTaco = {
  ...apple,
  id: 8,
  name: 'Carne Asada Taco',
  provider_name: 'San Diego Taco Co.',
  scope: 'catalog',
  current_version: {
    ...apple.current_version,
    id: 10,
    serving_label: 'one taco',
    provenance: 'ai_estimate',
    confidence_score: '0.910',
    sources: [
      {
        title: 'Restaurant nutrition reference',
        url: 'https://example.com/taco-nutrition',
      },
    ],
    components: [
      {
        food_version_id: 12,
        food_item_name: 'Corn tortilla',
        servings: '1.000',
        components: [],
      },
    ],
  },
};

const breakfastBurrito = {
  ...estimatedTaco,
  id: 71,
  name: 'Breakfast Burrito',
  provider_name: 'San Diego Breakfast Co.',
  current_version: {
    ...estimatedTaco.current_version,
    id: 72,
    serving_label: 'one burrito',
    nutrients: [
      { key: 'calories', name: 'Calories', unit: 'kcal', amount: '650.0000' },
      { key: 'protein', name: 'Protein', unit: 'g', amount: '30.0000' },
    ],
    components: [
      {
        food_item_id: 73,
        food_version_id: 74,
        food_item_name: 'Flour tortilla',
        servings: '1.0000',
        serving_quantity: '1.000',
        serving_unit: 'item',
        serving_label: 'one tortilla',
        provenance: 'ai_estimate',
        confidence_score: '0.900',
        nutrients: [{ key: 'calories', name: 'Calories', unit: 'kcal', amount: '200.0000' }],
        components: [],
      },
      {
        food_item_id: 75,
        food_version_id: 76,
        food_item_name: 'Egg and potato filling',
        servings: '1.0000',
        serving_quantity: '1.000',
        serving_unit: 'serving',
        serving_label: 'one serving',
        provenance: 'ai_estimate',
        confidence_score: '0.850',
        nutrients: [{ key: 'calories', name: 'Calories', unit: 'kcal', amount: '450.0000' }],
        components: [],
      },
    ],
  },
};

const estimatedProposal = {
  id: 90,
  name: 'Estimated lunch',
  generator: 'openai',
  provider_name: 'OpenAI',
  provider_model: 'gpt-test',
  confidence_score: '0.840',
  items: [
    {
      key: 'estimated-taco',
      food_item_id: 8,
      food_version_id: 10,
      name: 'Carne Asada Taco',
      provider_name: 'San Diego Taco Co.',
      origin_type: 'restaurant',
      servings: '1',
      serving_quantity: '1',
      serving_unit: 'item',
      serving_label: 'one taco',
      portion_options: [
        { key: 'base', label: 'one taco', unit_label: 'serving', serving_multiplier: '1' },
      ],
      selected_portion_key: 'base',
      provenance: 'ai_estimate',
      source_kind: 'ai_estimate',
      confidence_score: '0.910',
      is_user_modified: false,
      nutrients: {
        calories: '240',
        protein: '18',
        carbohydrates: '22',
        fat: '9',
      },
      sources: [],
      components: [],
    },
  ],
};

const meal = {
  id: 11,
  entry_date: '2026-08-16',
  name: 'Breakfast',
  notes: 'Early meal',
  confidence_score: '0.800',
  items: [
    {
      id: 21,
      food_item_id: 7,
      food_version_id: 9,
      food_name: 'Apple',
      provider_name: '',
      servings: '1.0000',
      serving_quantity: '1.000',
      serving_unit: 'item',
      serving_label: 'one apple',
      provenance: 'user_entered',
      confidence_score: null,
      component_snapshot: [],
      nutrients: [{ key: 'calories', name: 'Calories', unit: 'kcal', amount: '95.0000' }],
    },
  ],
};

function setPhoneViewport() {
  const phoneWidth = 390;
  vi.stubGlobal('matchMedia', (query) => {
    const maxWidth = /max-width:\s*([\d.]+)px/.exec(query);
    return Object.assign(new EventTarget(), {
      media: query,
      matches: maxWidth !== null && phoneWidth <= Number(maxWidth[1]),
    });
  });
}

describe('DiaryPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    sessionStorage.clear();
    sessionStorage.setItem('accessToken', 'access-token');
    searchFoods.mockResolvedValue([apple]);
  });

  test('keeps date navigation compact and puts the Today action on the left', async () => {
    const user = userEvent.setup();
    fetchDailyDiary.mockResolvedValue({ meals: [], totals: [] });

    renderWithProviders(<DiaryPage />);

    await screen.findByRole('heading', { name: 'Nothing logged yet' });
    expect(screen.queryByRole('button', { name: 'return to today' })).not.toBeInTheDocument();
    const dateNavigation = screen.getByRole('navigation', { name: 'diary date navigation' });
    const dailySummary = screen.getByRole('region', { name: 'Daily Summary' });
    const todaySlot = screen.getByTestId('return-to-today-slot');
    const dateControl = screen.getByTestId('diary-date-control');
    const dateControlContent = dateControl.querySelector('.MuiStack-root');

    expect(todaySlot).toHaveStyle({ width: '44px', height: '44px', flexShrink: 0 });
    expect(Array.from(dateNavigation.children)).toEqual([todaySlot, dateControl]);

    await user.click(screen.getByRole('button', { name: 'previous day' }));
    expect(screen.getByRole('button', { name: 'return to today' })).toBeVisible();
    expect(Array.from(dateNavigation.children)).toEqual([todaySlot, dateControl]);

    expect(dailySummary).toContainElement(dateNavigation);
    expect(dateControl).toHaveStyle({ flexShrink: 0 });
    expect(dateControlContent).toHaveStyle({ alignItems: 'center' });
    expect(within(dateNavigation).getAllByRole('button')[0]).toHaveAccessibleName(
      'return to today',
    );

    await user.click(screen.getByRole('button', { name: 'return to today' }));
    expect(screen.queryByRole('button', { name: 'return to today' })).not.toBeInTheDocument();
  });

  test('shows saved meals and daily totals', async () => {
    fetchDailyDiary.mockResolvedValue({
      date: '2026-08-16',
      meals: [meal],
      totals: [
        { key: 'calories', name: 'Calories', unit: 'kcal', amount: '95.0000' },
        { key: 'protein', name: 'Protein', unit: 'g', amount: '0.5000' },
        { key: 'fiber', name: 'Fiber', unit: 'g', amount: '2.5000' },
        { key: 'sugar', name: 'Sugar', unit: 'g', amount: null },
        { key: 'sodium', name: 'Sodium', unit: 'mg', amount: 0 },
        { key: 'cholesterol', name: 'Cholesterol', unit: 'mg', amount: '12.0000' },
      ],
    });

    renderWithProviders(<DiaryPage />);

    expect(await screen.findByRole('heading', { name: 'Breakfast' })).toBeInTheDocument();
    const dailySummary = screen.getByRole('region', { name: 'Daily Summary' });
    const energy = within(dailySummary).getByRole('img', { name: /^Macro Balance:/ });
    expect(energy).toHaveAccessibleDescription('95 kcal');
    const details = within(dailySummary).getByLabelText('Additional daily nutrients');
    expect(
      within(details)
        .getAllByRole('term')
        .map((term) => term.textContent),
    ).toEqual(['Fiber', 'Sodium', 'Sugar', 'Cholesterol']);
    const [fiber, sodium, sugar, cholesterol] = within(details).getAllByRole('definition');
    expect(fiber).toHaveTextContent('2.5 g');
    expect(sodium).toHaveTextContent('0 mg');
    expect(within(sugar).getByText('—')).toHaveAttribute('aria-hidden', 'true');
    expect(within(sugar).getByText('Unavailable')).toBeInTheDocument();
    expect(cholesterol).toHaveTextContent('12 mg');
    expect(within(dailySummary).queryByRole('group', { name: /daily total/i })).toBeNull();
    expect(screen.getByText('80% Confidence')).toBeInTheDocument();
    expect(screen.getByText('Apple')).toBeInTheDocument();
    expect(screen.getByLabelText('Apple calories')).toHaveTextContent('95 kcal');

    const nutritionColumns = screen.getByTestId('meal-11-nutrition-columns');
    const foodList = within(nutritionColumns).getByRole('list', {
      name: 'Breakfast food breakdown',
    });
    const macroBalance = within(nutritionColumns).getByRole('figure', {
      name: 'Breakfast Macro Balance',
    });
    expect(nutritionColumns).toHaveStyle({ alignItems: 'start' });
    expect(foodList).toBeVisible();
    expect(macroBalance).toBeVisible();
  });

  test('includes saved meals with zero or unrecorded calories in the daily comparison', async () => {
    const withCalories = (id, name, nutrients) => ({
      ...meal,
      id,
      name,
      items: [{ ...meal.items[0], nutrients }],
    });
    fetchDailyDiary.mockResolvedValue({
      meals: [
        meal,
        withCalories(12, 'Coffee', [{ key: 'calories', amount: 0 }]),
        withCalories(13, 'Homemade soup', []),
      ],
      totals: meal.items[0].nutrients,
    });
    renderWithProviders(<DiaryPage />);

    const chart = within(await screen.findByRole('table', { name: 'Meal calorie chart' }));
    const zero = within(chart.getByRole('row', { name: /^Coffee / }));
    expect(zero.getByText('0 kcal')).toBeVisible();
    expect(zero.getByText('0%')).toBeVisible();
    const missing = within(chart.getByRole('row', { name: /^Homemade soup / }));
    expect(missing.getByLabelText('Calories unavailable')).toBeVisible();
    expect(chart.getByRole('row', { name: /^Breakfast / })).toHaveTextContent('100%');
  });

  test('displays daily nutrient totals directly below the charts on phones', async () => {
    setPhoneViewport();
    fetchDailyDiary.mockResolvedValue({ meals: [], totals: [{ key: 'fiber', amount: '5' }] });
    renderWithProviders(<DiaryPage />);

    const summary = within(screen.getByRole('region', { name: 'Daily Summary' }));
    const totals = summary.getByLabelText('Additional daily nutrients');
    expect(await within(totals).findByText('5 g')).toBeVisible();
    expect(summary.queryByText(/^nutrition details$/i)).not.toBeInTheDocument();
    expect(summary.queryByRole('button', { name: /nutrition details/i })).not.toBeInTheDocument();
  });

  test('returns to the local day from inside the phone calendar and restores focus', async () => {
    setPhoneViewport();
    const user = userEvent.setup();
    fetchDailyDiary.mockResolvedValue({ meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);
    await screen.findByRole('heading', { name: 'Nothing logged yet' });
    const original = fetchDailyDiary.mock.calls[0][0];
    const nav = within(screen.getByRole('navigation', { name: 'diary date navigation' }));
    const picker = nav.getByRole('button', { name: /choose diary date/ });
    await user.click(nav.getByRole('button', { name: 'previous day' }));
    expect(fetchDailyDiary.mock.lastCall[0]).not.toBe(original);
    expect(nav.getAllByRole('button')).toHaveLength(3);
    expect(screen.queryByTestId('return-to-today-slot')).not.toBeInTheDocument();
    await user.click(picker);
    const calendar = within(screen.getByRole('dialog', { name: 'Choose diary date' }));
    await user.click(calendar.getByRole('button', { name: /previous month/i }));
    await user.click(calendar.getByRole('button', { name: 'Today' }));
    expect(fetchDailyDiary).toHaveBeenLastCalledWith(original, expect.any(AbortSignal));
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(picker).toHaveFocus();
    expect(nav.getAllByRole('button')).toHaveLength(3);
  });

  test('dismisses the calendar without changing the diary date', async () => {
    const user = userEvent.setup();
    fetchDailyDiary.mockResolvedValue({ meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);
    await screen.findByRole('heading', { name: 'Nothing logged yet' });

    const trigger = screen.getByRole('button', { name: /^choose diary date/ });
    await user.click(trigger);
    const calendar = screen.getByRole('dialog', { name: 'Choose diary date' });
    expect(calendar).toBeVisible();
    expect(within(calendar).queryByRole('button', { name: 'Today' })).not.toBeInTheDocument();
    expect(within(calendar).queryByRole('button', { name: 'Clear date' })).not.toBeInTheDocument();
    await user.keyboard('{Escape}');
    expect(trigger).toHaveFocus();
    expect(trigger).toHaveTextContent('Today');
    expect(fetchDailyDiary).toHaveBeenCalledOnce();
  });

  test('reopens the calendar on the selected month after navigating across a month boundary', async () => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date(2026, 3, 30, 12));
    try {
      const user = userEvent.setup();
      fetchDailyDiary.mockResolvedValue({ meals: [], totals: [] });
      renderWithProviders(<DiaryPage />);
      await screen.findByRole('heading', { name: 'Nothing logged yet' });
      const trigger = screen.getByRole('button', { name: /^choose diary date/ });

      await user.click(trigger);
      expect(screen.getByRole('grid', { name: 'April 2026' })).toBeVisible();
      await user.click(screen.getByRole('button', { name: /previous month/i }));
      expect(screen.getByRole('grid', { name: 'March 2026' })).toBeVisible();
      await user.keyboard('{Escape}');

      await user.click(screen.getByRole('button', { name: 'next day' }));
      await user.click(trigger);
      const may = screen.getByRole('grid', { name: 'May 2026' });
      expect(
        within(may).getByRole('gridcell', { name: 'Friday, May 1, 2026', selected: true }),
      ).toBeVisible();
      await user.keyboard('{Escape}');

      await user.click(screen.getByRole('button', { name: 'return to today' }));
      await user.click(trigger);
      const april = screen.getByRole('grid', { name: 'April 2026' });
      expect(
        within(april).getByRole('gridcell', { name: 'Thursday, April 30, 2026', selected: true }),
      ).toBeVisible();
    } finally {
      vi.useRealTimers();
    }
  });

  test('keeps the food’s calorie bar visible and reveals its historical source on demand', async () => {
    const user = userEvent.setup();
    fetchDailyDiary.mockResolvedValue({ meals: [meal], totals: [] });
    renderWithProviders(<DiaryPage />);
    const foods = within(await screen.findByRole('list', { name: 'Breakfast food breakdown' }));
    const toggle = foods.getByRole('button', { name: 'Show macro breakdown for Apple' });
    expect(foods.getByText('one apple')).toBeVisible();
    expect(foods.getByRole('img', { name: 'Apple macro calorie stack unavailable' })).toBeVisible();
    expect(foods.queryByText('User Entered')).not.toBeInTheDocument();
    await user.click(toggle);
    expect(foods.getByText('Not scored')).toBeVisible();
    expect(foods.getByText('User Entered')).toBeVisible();
    await user.click(toggle);
    expect(
      foods.queryByRole('group', { name: 'Apple share of meal macros' }),
    ).not.toBeInTheDocument();
    expect(foods.getByRole('img')).toBeVisible();
  });

  test('rounds macro charts and shows the original AI follow-up wording', async () => {
    const estimatedMeal = {
      ...meal,
      notes: 'Estimated from: A single apple\n\nAI follow-ups:\n- I only ate half the apple',
      items: [
        {
          ...meal.items[0],
          nutrients: [
            { key: 'calories', name: 'Calories', unit: 'kcal', amount: '95.4000' },
            { key: 'protein', name: 'Protein', unit: 'g', amount: '0.5000' },
            {
              key: 'carbohydrates',
              name: 'Carbohydrates',
              unit: 'g',
              amount: '1.5000',
            },
            { key: 'fat', name: 'Fat', unit: 'g', amount: '0.4000' },
          ],
        },
      ],
    };
    fetchDailyDiary.mockResolvedValue({
      date: '2026-08-16',
      meals: [estimatedMeal],
      totals: [
        { key: 'calories', name: 'Calories', unit: 'kcal', amount: '95.4000' },
        { key: 'protein', name: 'Protein', unit: 'g', amount: '0.5000' },
        {
          key: 'carbohydrates',
          name: 'Carbohydrates',
          unit: 'g',
          amount: '1.5000',
        },
        { key: 'fat', name: 'Fat', unit: 'g', amount: '0.4000' },
      ],
    });

    renderWithProviders(<DiaryPage />);

    const macroSplit = await screen.findByRole('figure', { name: 'Macro Balance' });
    expect(within(macroSplit).getByText('95')).toBeInTheDocument();
    for (const [label, grams, share] of [
      ['Protein', '0.5 g', '17%'],
      ['Carbs', '1.5 g', '52%'],
      ['Fat', '0.4 g', '31%'],
    ]) {
      const row = within(within(macroSplit).getByText(label).parentElement);
      expect(row.getByText(grams)).toBeVisible();
      expect(row.getByText(share)).toBeVisible();
    }

    const caloriesByMeal = screen.getByRole('figure', { name: 'Calories by meal' });
    const breakfast = within(caloriesByMeal).getByRole('row', { name: /^Breakfast / });
    expect(within(breakfast).getByRole('cell', { name: '95 kcal' })).toBeVisible();
    expect(within(breakfast).getByRole('cell', { name: '100%' })).toBeVisible();

    expect(
      screen.getByText('A single apple AI follow-ups: - I only ate half the apple'),
    ).toBeVisible();
    expect(screen.queryByText(/Estimated from:/i)).not.toBeInTheDocument();
  });

  test('creates a meal from a searched catalog food', async () => {
    const user = userEvent.setup();
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    createMealFromDraft.mockResolvedValue(meal);
    const showSnackbar = vi.fn();
    renderWithProviders(<DiaryPage showSnackbar={showSnackbar} />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    const addDialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    await user.type(within(addDialog).getByRole('textbox', { name: /Meal name/ }), 'Lunch');
    await user.type(within(addDialog).getByRole('textbox', { name: 'Search catalog' }), 'Apple');
    await user.click(within(addDialog).getByRole('button', { name: 'search foods' }));
    await user.click(await within(addDialog).findByRole('button', { name: /^Add .+ to meal$/ }));
    expect(within(addDialog).getByRole('region', { name: 'Meal macro breakdown' })).toBeVisible();
    expect(within(addDialog).getByLabelText('Calories for Apple')).toBeVisible();
    expect(within(addDialog).getByRole('button', { name: 'Remove Apple from meal' })).toBeVisible();
    expect(within(addDialog).getByRole('button', { name: 'Remove Apple' })).toBeVisible();
    await user.click(within(addDialog).getByRole('button', { name: 'Details for Apple' }));
    expect(within(addDialog).getByRole('spinbutton', { name: 'Protein for Apple' })).toBeVisible();
    expect(within(addDialog).getByRole('region', { name: 'Apple estimate details' })).toBeVisible();
    await user.click(within(addDialog).getByRole('combobox', { name: 'Serving unit for Apple' }));
    await user.click(await screen.findByRole('option', { name: 'half apple' }));
    const quantity = within(addDialog).getByRole('spinbutton', { name: 'Quantity for Apple' });
    expect(quantity).toHaveValue(2);
    await user.clear(quantity);
    await user.type(quantity, '1');
    await user.click(screen.getByRole('button', { name: 'Save meal' }));

    await waitFor(() => {
      expect(createMealFromDraft).toHaveBeenCalledWith(
        expect.objectContaining({
          name: 'Lunch',
          items: [
            expect.objectContaining({
              food_item_id: 7,
              food_version_id: 9,
              servings: '0.5',
            }),
          ],
        }),
      );
    });
    expect(showSnackbar).toHaveBeenCalledWith('success', 'Meal added.');
  });

  test('loads 20 recent foods and appends the next catalog page', async () => {
    const user = userEvent.setup();
    const recentResults = Array.from({ length: 20 }, (_, index) => ({
      ...apple,
      id: 50 + index,
      name: `Recent food ${String(index + 1).padStart(2, '0')}`,
      current_version: { ...apple.current_version, id: 70 + index },
    }));
    const firstSearchPage = Array.from({ length: 21 }, (_, index) => ({
      ...apple,
      id: 100 + index,
      name: `Catalog food ${String(index + 1).padStart(2, '0')}`,
      current_version: { ...apple.current_version, id: 200 + index },
    }));
    const secondSearchPage = Array.from({ length: 10 }, (_, index) => ({
      ...apple,
      id: 120 + index,
      name: `Catalog food ${String(index + 21).padStart(2, '0')}`,
      current_version: { ...apple.current_version, id: 220 + index },
    }));
    searchFoods
      .mockResolvedValueOnce(recentResults)
      .mockResolvedValueOnce(firstSearchPage)
      .mockResolvedValueOnce(secondSearchPage);
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    const dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });

    expect(await within(dialog).findByText('Recent food 01')).toBeVisible();
    expect(within(dialog).getAllByRole('button', { name: /^Add .+ to meal$/ })).toHaveLength(20);
    expect(within(dialog).getByText('20 recent')).toBeVisible();
    expect(searchFoods).toHaveBeenCalledWith('', {
      ordering: '-created_at,-id',
      limit: 21,
      offset: 0,
    });

    await user.type(within(dialog).getByRole('textbox', { name: 'Search catalog' }), 'catalog');
    await user.click(within(dialog).getByRole('button', { name: 'search foods' }));

    expect(await within(dialog).findByText('Catalog food 01')).toBeVisible();
    expect(within(dialog).getAllByRole('button', { name: /^Add .+ to meal$/ })).toHaveLength(20);
    expect(within(dialog).queryByText('Catalog food 21')).not.toBeInTheDocument();
    expect(within(dialog).getByText('20 shown')).toBeVisible();
    await user.click(within(dialog).getByRole('button', { name: 'Show 20 more' }));

    expect(await within(dialog).findByText('Catalog food 30')).toBeVisible();
    expect(within(dialog).getAllByRole('button', { name: /^Add .+ to meal$/ })).toHaveLength(30);
    expect(within(dialog).getByText('30 shown')).toBeVisible();
    expect(within(dialog).queryByRole('button', { name: 'Show 20 more' })).not.toBeInTheDocument();
    expect(searchFoods).toHaveBeenLastCalledWith('catalog', {
      limit: 21,
      offset: 20,
      ordering: 'relevance,name,id',
    });
  });

  test('identifies personal and shared foods in catalog result metadata', async () => {
    const user = userEvent.setup();
    const sharedApple = {
      ...apple,
      id: 8,
      name: 'Shared Apple',
      scope: 'shared',
      current_version: { ...apple.current_version, id: 10 },
    };
    searchFoods.mockResolvedValue([apple, sharedApple]);
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    const dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    const personalResult = (await within(dialog).findByRole('heading', { name: 'Apple' })).closest(
      'li',
    );
    const sharedResult = within(dialog)
      .getByRole('heading', { name: 'Shared Apple' })
      .closest('li');

    await user.click(
      within(personalResult).getByRole('button', { name: 'Show catalog details for Apple' }),
    );
    await user.click(
      within(sharedResult).getByRole('button', { name: 'Show catalog details for Shared Apple' }),
    );
    expect(within(personalResult).getByText('My Food')).toBeVisible();
    expect(within(sharedResult).getByText('Shared')).toBeVisible();
  });

  test('keeps the catalog result viewport mounted while changing scope', async () => {
    const user = userEvent.setup();
    const scopedResults = deferred();
    const personalPear = {
      ...apple,
      id: 9,
      name: 'Personal Pear',
      current_version: { ...apple.current_version, id: 11 },
    };
    searchFoods.mockResolvedValueOnce([apple]).mockReturnValueOnce(scopedResults.promise);
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    const dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    await within(dialog).findByText('Apple');
    const resultViewport = within(dialog).getByRole('list', { name: 'Food search results' });
    resultViewport.scrollTop = 120;

    await user.click(within(dialog).getByRole('button', { name: 'My Foods' }));

    expect(within(dialog).getByRole('list', { name: 'Food search results' })).toBe(resultViewport);
    expect(resultViewport).toHaveAttribute('aria-busy', 'true');
    expect(resultViewport.scrollTop).toBe(120);
    expect(within(dialog).getByText('Apple')).toBeVisible();

    scopedResults.resolve([personalPear]);

    expect(await within(dialog).findByText('Personal Pear')).toBeVisible();
    expect(within(dialog).queryByText('Apple')).not.toBeInTheDocument();
    expect(resultViewport).toHaveAttribute('aria-busy', 'false');
    expect(searchFoods).toHaveBeenLastCalledWith('', {
      limit: 21,
      offset: 0,
      ordering: '-created_at,-id',
      scope: 'personal',
    });
  });

  test('sorts the catalog by foods the current user logged most recently', async () => {
    const user = userEvent.setup();
    searchFoods.mockResolvedValue([apple]);
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    const dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    await within(dialog).findByText('Apple');

    await user.click(within(dialog).getByRole('button', { name: 'Filters' }));
    await user.click(within(dialog).getByRole('combobox', { name: 'Sort' }));
    expect(screen.getByRole('option', { name: 'Alphabetically' })).toBeVisible();
    await user.click(screen.getByRole('option', { name: 'Recently logged' }));

    await waitFor(() =>
      expect(searchFoods).toHaveBeenLastCalledWith('', {
        limit: 21,
        offset: 0,
        ordering: '-has_logged,-last_logged_on,name,id',
      }),
    );
  });

  test('combines catalog search filters and confirms an added result', async () => {
    const user = userEvent.setup();
    searchFoods.mockResolvedValue([apple]);
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    const dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    await within(dialog).findByText('Apple');
    await user.type(within(dialog).getByRole('textbox', { name: 'Search catalog' }), 'apple');
    await user.click(within(dialog).getByRole('button', { name: 'My Foods' }));
    await user.click(within(dialog).getByRole('button', { name: 'Filters' }));
    await user.click(within(dialog).getByRole('combobox', { name: 'Food type' }));
    await user.click(screen.getByRole('option', { name: 'Branded' }));
    await user.type(within(dialog).getByRole('textbox', { name: 'Provider or brand' }), 'Orchard');
    await user.click(within(dialog).getByRole('combobox', { name: 'Provenance' }));
    await user.click(screen.getByRole('option', { name: 'Official' }));
    await user.click(within(dialog).getByRole('button', { name: 'search foods' }));

    await waitFor(() =>
      expect(searchFoods).toHaveBeenLastCalledWith('apple', {
        limit: 21,
        offset: 0,
        ordering: 'relevance,name,id',
        scope: 'personal',
        originType: 'branded',
        provider: 'Orchard',
        provenance: 'official',
      }),
    );
    expect(within(dialog).getByLabelText('Active catalog filters')).toBeVisible();
    await user.click(await within(dialog).findByRole('button', { name: /^Add .+ to meal$/ }));
    expect(within(dialog).getByRole('alert')).toHaveTextContent('Apple added to meal.');
  });

  test('keeps active advanced catalog filters tied to the last applied search', async () => {
    const user = userEvent.setup();
    searchFoods.mockResolvedValue([apple]);
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    const dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    await within(dialog).findByText('Apple');
    await user.click(within(dialog).getByRole('button', { name: 'Filters' }));
    await user.type(within(dialog).getByRole('textbox', { name: 'Provider or brand' }), 'Orchard');
    await user.click(within(dialog).getByRole('button', { name: 'Apply filters' }));

    const activeFilters = within(dialog).getByLabelText('Active catalog filters');
    expect(within(activeFilters).getByText('Provider: Orchard')).toBeVisible();
    expect(within(dialog).getByRole('button', { name: 'Filters (1)' })).toBeVisible();

    await user.clear(within(dialog).getByRole('textbox', { name: 'Provider or brand' }));
    await user.click(within(dialog).getByRole('combobox', { name: 'Food type' }));
    await user.click(screen.getByRole('option', { name: 'Branded' }));

    expect(within(activeFilters).getByText('Provider: Orchard')).toBeVisible();
    expect(within(activeFilters).queryByText('Type: Branded')).not.toBeInTheDocument();
    expect(within(dialog).getByRole('button', { name: 'Filters (1)' })).toBeVisible();
  });

  test('preserves applied criteria when scope and sorting change with unapplied drafts', async () => {
    const user = userEvent.setup();
    searchFoods.mockResolvedValue([apple]);
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    const dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    await within(dialog).findByText('Apple');
    await user.click(within(dialog).getByRole('button', { name: 'My Foods' }));
    await user.click(within(dialog).getByRole('button', { name: 'Filters' }));
    await user.type(within(dialog).getByRole('textbox', { name: 'Provider or brand' }), 'Orchard');
    await user.click(within(dialog).getByRole('button', { name: 'Apply filters' }));

    await user.type(within(dialog).getByRole('textbox', { name: 'Search catalog' }), 'pear');
    await user.clear(within(dialog).getByRole('textbox', { name: 'Provider or brand' }));
    await user.type(within(dialog).getByRole('textbox', { name: 'Provider or brand' }), 'Market');
    await user.click(within(dialog).getByRole('combobox', { name: 'Food type' }));
    await user.click(screen.getByRole('option', { name: 'Branded' }));

    await user.click(within(dialog).getByRole('button', { name: 'All' }));
    await waitFor(() =>
      expect(searchFoods).toHaveBeenLastCalledWith('pear', {
        limit: 21,
        offset: 0,
        ordering: 'relevance,name,id',
        provider: 'Orchard',
      }),
    );

    await user.click(within(dialog).getByRole('combobox', { name: 'Sort' }));
    await user.click(screen.getByRole('option', { name: 'Alphabetically' }));
    await waitFor(() =>
      expect(searchFoods).toHaveBeenLastCalledWith('pear', {
        limit: 21,
        offset: 0,
        ordering: 'name,id',
        provider: 'Orchard',
      }),
    );
    const activeFilters = within(dialog).getByLabelText('Active catalog filters');
    expect(within(activeFilters).getByText('Provider: Orchard')).toBeVisible();
    expect(within(activeFilters).queryByText('Type: Branded')).not.toBeInTheDocument();
  });

  test('paginates with the exact applied criteria instead of unapplied drafts', async () => {
    const user = userEvent.setup();
    const catalogResults = Array.from({ length: 21 }, (_, index) => ({
      ...apple,
      id: 300 + index,
      name: `Filtered food ${String(index + 1).padStart(2, '0')}`,
      current_version: { ...apple.current_version, id: 400 + index },
    }));
    searchFoods.mockResolvedValue(catalogResults);
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    const dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    await within(dialog).findByText('Filtered food 01');
    await user.click(within(dialog).getByRole('button', { name: 'My Foods' }));
    await user.click(within(dialog).getByRole('button', { name: 'Filters' }));
    await user.type(within(dialog).getByRole('textbox', { name: 'Provider or brand' }), 'Orchard');
    await user.click(within(dialog).getByRole('button', { name: 'Apply filters' }));

    await user.clear(within(dialog).getByRole('textbox', { name: 'Provider or brand' }));
    await user.type(within(dialog).getByRole('textbox', { name: 'Provider or brand' }), 'Market');
    await user.click(within(dialog).getByRole('combobox', { name: 'Food type' }));
    await user.click(screen.getByRole('option', { name: 'Branded' }));
    await user.click(within(dialog).getByRole('button', { name: 'Show 20 more' }));

    await waitFor(() =>
      expect(searchFoods).toHaveBeenLastCalledWith('', {
        limit: 21,
        offset: 20,
        ordering: '-created_at,-id',
        scope: 'personal',
        provider: 'Orchard',
      }),
    );
    const activeFilters = within(dialog).getByLabelText('Active catalog filters');
    expect(within(activeFilters).getByText('Provider: Orchard')).toBeVisible();
    expect(within(activeFilters).queryByText('Type: Branded')).not.toBeInTheDocument();
  });

  test('isolates shared catalog foods', async () => {
    const user = userEvent.setup();
    searchFoods.mockResolvedValue([apple]);
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    const dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    await within(dialog).findByText('Apple');
    await user.click(within(dialog).getByRole('button', { name: 'Shared' }));

    await waitFor(() =>
      expect(searchFoods).toHaveBeenLastCalledWith('', {
        limit: 21,
        offset: 0,
        ordering: '-created_at,-id',
        scope: 'shared',
      }),
    );
  });

  test('retries a failed initial catalog load without showing an empty state', async () => {
    const user = userEvent.setup();
    searchFoods
      .mockRejectedValueOnce(new Error('The catalog could not be loaded.'))
      .mockResolvedValueOnce([apple]);
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    const dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    expect(await within(dialog).findByText('The catalog could not be loaded.')).toBeVisible();
    expect(within(dialog).queryByText('0 recent')).not.toBeInTheDocument();
    expect(
      within(dialog).queryByText(
        'No recent foods are available yet. Search the catalog or create a personal food.',
      ),
    ).not.toBeInTheDocument();

    await user.click(within(dialog).getByRole('button', { name: 'Retry' }));

    expect(await within(dialog).findByText('Apple')).toBeVisible();
    expect(searchFoods).toHaveBeenLastCalledWith('', {
      ordering: '-created_at,-id',
      limit: 21,
      offset: 0,
    });
  });

  test('retries a failed catalog search with the exact request', async () => {
    const user = userEvent.setup();
    const berry = { ...apple, id: 12, name: 'Blueberry' };
    searchFoods
      .mockResolvedValueOnce([apple])
      .mockRejectedValueOnce(new Error('The catalog is temporarily unavailable.'))
      .mockResolvedValueOnce([berry]);
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    const dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    await within(dialog).findByText('Apple');
    await user.type(within(dialog).getByRole('textbox', { name: 'Search catalog' }), 'berry');
    await user.click(within(dialog).getByRole('button', { name: 'search foods' }));

    expect(
      await within(dialog).findByText('The catalog is temporarily unavailable.'),
    ).toBeVisible();
    expect(within(dialog).queryByText('0 shown')).not.toBeInTheDocument();
    await user.click(within(dialog).getByRole('button', { name: 'Retry' }));

    expect(await within(dialog).findByText('Blueberry')).toBeVisible();
    expect(searchFoods).toHaveBeenLastCalledWith('berry', {
      limit: 21,
      offset: 0,
      ordering: 'relevance,name,id',
    });
    expect(
      within(dialog).queryByText('The catalog is temporarily unavailable.'),
    ).not.toBeInTheDocument();
  });

  test('distinguishes an empty catalog from a search with no matches', async () => {
    const user = userEvent.setup();
    searchFoods.mockResolvedValue([]);
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    const dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    expect(
      await within(dialog).findByText(
        'No recent foods are available yet. Search the catalog or create a personal food.',
      ),
    ).toBeVisible();

    await user.type(within(dialog).getByRole('textbox', { name: 'Search catalog' }), 'durian');
    await user.click(within(dialog).getByRole('button', { name: 'search foods' }));

    expect(
      await within(dialog).findByText(
        'No foods matched this search and filter combination. Clear a filter or try another term.',
      ),
    ).toBeVisible();
  });

  test('clears catalog filters individually and resets them together', async () => {
    const user = userEvent.setup();
    searchFoods.mockResolvedValue([apple]);
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    const dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    await within(dialog).findByText('Apple');
    await user.type(within(dialog).getByRole('textbox', { name: 'Search catalog' }), 'apple');
    await user.click(within(dialog).getByRole('button', { name: 'My Foods' }));
    await user.click(within(dialog).getByRole('button', { name: 'Filters' }));
    await user.click(within(dialog).getByRole('combobox', { name: 'Food type' }));
    await user.click(screen.getByRole('option', { name: 'Branded' }));
    await user.type(within(dialog).getByRole('textbox', { name: 'Provider or brand' }), 'Orchard');
    await user.click(within(dialog).getByRole('combobox', { name: 'Provenance' }));
    await user.click(screen.getByRole('option', { name: 'Official' }));
    await user.click(within(dialog).getByRole('button', { name: 'Apply filters' }));

    const activeFilters = within(dialog).getByLabelText('Active catalog filters');
    const providerChip = within(activeFilters)
      .getByText('Provider: Orchard')
      .closest('.MuiChip-root');
    await user.click(providerChip.querySelector('[data-testid="CancelIcon"]'));
    await waitFor(() =>
      expect(within(activeFilters).queryByText('Provider: Orchard')).not.toBeInTheDocument(),
    );

    await user.click(within(dialog).getByRole('button', { name: 'Clear all' }));
    expect(within(dialog).getByRole('button', { name: 'All' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    expect(within(dialog).getByRole('combobox', { name: 'Food type' })).toHaveTextContent(
      'Any food type',
    );
    expect(within(dialog).getByRole('combobox', { name: 'Provenance' })).toHaveTextContent(
      'Any provenance',
    );
    expect(within(dialog).getByRole('textbox', { name: 'Provider or brand' })).toHaveValue('');
    expect(within(dialog).queryByLabelText('Active catalog filters')).not.toBeInTheDocument();
    expect(searchFoods).toHaveBeenLastCalledWith('apple', {
      limit: 21,
      offset: 0,
      ordering: 'relevance,name,id',
    });
  });

  test('lays out catalog filters responsively', async () => {
    const user = userEvent.setup();
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    const dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    await within(dialog).findByText('Apple');
    await user.click(within(dialog).getByRole('button', { name: 'Filters' }));

    expect(within(dialog).getByTestId('catalog-filter-toolbar')).toHaveStyle({ flexWrap: 'wrap' });
    expect(within(dialog).getByTestId('catalog-advanced-filter-controls')).toHaveStyle({
      display: 'grid',
    });
  });

  test('allows a blank meal name for the numbered default', async () => {
    const user = userEvent.setup();
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    createMealFromDraft.mockResolvedValue({ ...meal, name: 'Meal-00' });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    const addDialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    expect(within(addDialog).getByPlaceholderText('Optional · named automatically')).toBeVisible();
    await user.type(within(addDialog).getByRole('textbox', { name: 'Search catalog' }), 'Apple');
    await user.click(within(addDialog).getByRole('button', { name: 'search foods' }));
    await user.click(await within(addDialog).findByRole('button', { name: /^Add .+ to meal$/ }));
    await user.click(within(addDialog).getByRole('button', { name: 'Save meal' }));

    await waitFor(() =>
      expect(createMealFromDraft).toHaveBeenCalledWith(
        expect.objectContaining({
          name: '',
          items: [expect.objectContaining({ food_item_id: 7, food_version_id: 9, servings: '1' })],
        }),
      ),
    );
  });

  test('opens Map it with AI first and Map Your Meal directly from the matching action', async () => {
    const user = userEvent.setup();
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Map your Meal with AI' }));
    let dialog = await screen.findByRole('dialog', { name: /Map it with AI/ });
    expect(screen.getAllByRole('dialog')).toHaveLength(1);
    expect(within(dialog).getByRole('textbox', { name: 'Describe what you ate' })).toBeVisible();
    expect(screen.queryByRole('dialog', { name: /Map Your Meal/ })).not.toBeInTheDocument();
    await user.click(within(dialog).getByRole('button', { name: 'Cancel' }));
    await waitFor(() => expect(dialog).not.toBeInTheDocument());

    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    expect(await within(dialog).findByText('Apple')).toBeVisible();
    expect(searchFoods).toHaveBeenCalledWith('', {
      ordering: '-created_at,-id',
      limit: 21,
      offset: 0,
    });
    expect(within(dialog).getByRole('region', { name: 'Your meal' })).toBeVisible();
    expect(within(dialog).getByRole('region', { name: 'Meal macro breakdown' })).toBeVisible();
    expect(within(dialog).getByRole('region', { name: 'Meal Items' })).toBeVisible();
    expect(within(dialog).getByRole('region', { name: 'Food catalog' })).toBeVisible();
    expect(within(dialog).getByRole('button', { name: 'Adjust with AI' })).toBeVisible();
    await waitFor(() =>
      expect(within(dialog).getByRole('textbox', { name: 'Search catalog' })).toHaveFocus(),
    );
  });

  test('keeps the AI estimate dialog compact throughout a backdrop close', async () => {
    const user = userEvent.setup();
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Map your Meal with AI' }));
    const dialog = await screen.findByRole('dialog', { name: /Map it with AI/ });
    const backdrop = document.querySelector('.MuiBackdrop-root');

    expect(backdrop).toBeInTheDocument();
    await user.click(backdrop);

    expect(dialog).toHaveTextContent('Map it with AI');
    expect(dialog).not.toHaveTextContent('Your meal');
    await waitFor(() => expect(dialog).not.toBeInTheDocument());
  });

  test('keeps the meal-log actions grouped at the opposite edge of the toolbar', async () => {
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });

    renderWithProviders(<DiaryPage />);

    await screen.findByRole('heading', { name: 'Nothing logged yet' });
    const toolbar = screen.getByTestId('meal-log-toolbar');
    const actions = screen.getByTestId('meal-log-actions');

    expect(toolbar).toHaveStyle({ justifyContent: 'space-between' });
    expect(actions).toHaveStyle({ flexDirection: 'row' });
    const toolbarResponsiveStyles = responsiveStylesFor(toolbar);
    expect(toolbarResponsiveStyles).toMatch(
      /@media \(min-width:\s*900px\).*flex-direction:\s*row/i,
    );
    expect(toolbarResponsiveStyles).toMatch(
      /@media \(min-width:\s*900px\).*align-items:\s*flex-end/i,
    );
    expect(within(actions).getAllByRole('button')).toEqual([
      screen.getByRole('button', { name: 'Map your Meal with AI' }),
      screen.getByRole('button', { name: 'Chart your Course Manually' }),
    ]);
  });

  test('uses AI Adjustments to build and save a meal from no foods', async ({ onTestFinished }) => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date(2026, 7, 16, 12));
    onTestFinished(() => vi.useRealTimers());
    const user = userEvent.setup();
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    createDraftAdjustment.mockResolvedValue({
      applied: true,
      message: 'Added a taco.',
      proposal: estimatedProposal,
    });
    updateMealProposal.mockResolvedValue(estimatedProposal);
    acceptMealProposal.mockResolvedValue(meal);
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    const dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    await user.click(within(dialog).getByRole('button', { name: 'Adjust with AI' }));
    await user.type(
      within(dialog).getByRole('textbox', { name: 'Describe an AI adjustment' }),
      'Add a carne asada taco',
    );
    await user.click(within(dialog).getByRole('button', { name: 'Date & notes' }));
    await user.click(within(dialog).getByRole('button', { name: 'Open date calendar' }));
    await user.click(screen.getByRole('gridcell', { name: 'Monday, August 17, 2026' }));
    await user.click(within(dialog).getByRole('button', { name: 'Apply adjustment' }));

    await waitFor(() =>
      expect(within(dialog).getByRole('textbox', { name: 'Meal name' })).toHaveValue(
        'Estimated lunch',
      ),
    );
    expect(within(dialog).getByLabelText('Calories for Carne Asada Taco')).toBeVisible();
    expect(createDraftAdjustment).toHaveBeenCalledWith(
      expect.objectContaining({
        adjustment: 'Add a carne asada taco',
        entry_date: '2026-08-17',
        name: '',
        notes: '',
        items: [],
      }),
    );

    await user.click(within(dialog).getByRole('button', { name: 'Save meal' }));
    await waitFor(() =>
      expect(updateMealProposal).toHaveBeenCalledWith(
        90,
        expect.objectContaining({ name: 'Estimated lunch' }),
      ),
    );
    expect(acceptMealProposal).toHaveBeenCalledWith(90);
    expect(createMealFromDraft).not.toHaveBeenCalled();
  });

  test('orders the Map Your Meal sections around nutrition, items, and adjustments', async () => {
    const user = userEvent.setup();
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    const dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    await user.type(within(dialog).getByRole('textbox', { name: 'Search catalog' }), 'Apple');
    await user.click(within(dialog).getByRole('button', { name: 'search foods' }));
    await user.click(await within(dialog).findByRole('button', { name: /^Add .+ to meal$/ }));

    const mealEditor = within(dialog);
    const sections = [
      'Food catalog',
      'Your meal',
      'Meal macro breakdown',
      'Meal Items',
      'Date, notes and AI adjustments',
    ].map((name) => mealEditor.getByRole('region', { name }));

    expect(
      mealEditor.getAllByRole('region').filter((section) => sections.includes(section)),
    ).toEqual(sections);
  });

  test('validates the estimate prompt inside the unified meal dialog', async () => {
    const user = userEvent.setup();
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Map your Meal with AI' }));
    const dialog = await screen.findByRole('dialog', { name: /Map it with AI/ });
    await user.click(within(dialog).getByRole('button', { name: 'Create estimate' }));

    expect(within(dialog).getByText('Describe the meal you want to estimate.')).toBeVisible();
    expect(createMealProposal).not.toHaveBeenCalled();
  });

  test('keeps the unified estimate prompt open when estimation fails', async () => {
    const user = userEvent.setup();
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    createMealProposal.mockRejectedValue(new Error('The estimate provider is unavailable.'));
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Map your Meal with AI' }));
    const dialog = await screen.findByRole('dialog', { name: /Map it with AI/ });
    await user.type(
      within(dialog).getByRole('textbox', { name: 'Describe what you ate' }),
      'Tacos',
    );
    await user.click(within(dialog).getByRole('button', { name: 'Create estimate' }));

    expect(await within(dialog).findByText('The estimate provider is unavailable.')).toBeVisible();
    expect(screen.getAllByRole('dialog')).toHaveLength(1);
  });

  test('hands an AI proposal to the unified builder and combines it with catalog foods', async () => {
    const user = userEvent.setup();
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    createMealProposal.mockResolvedValue(estimatedProposal);
    updateMealProposal.mockResolvedValue(estimatedProposal);
    acceptMealProposal.mockResolvedValue(meal);
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Map your Meal with AI' }));
    const estimateDialog = await screen.findByRole('dialog', { name: /Map it with AI/ });
    await user.type(
      within(estimateDialog).getByRole('textbox', { name: 'Describe what you ate' }),
      'Carne asada taco',
    );
    await user.click(within(estimateDialog).getByRole('button', { name: 'Create estimate' }));

    const dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    expect(screen.getAllByRole('dialog')).toHaveLength(1);
    expect(await within(dialog).findByLabelText('Calories for Carne Asada Taco')).toBeVisible();
    expect(within(dialog).getByRole('button', { name: 'Adjust with AI' })).toBeVisible();
    await user.click(within(dialog).getByRole('button', { name: 'Details for Carne Asada Taco' }));
    expect(
      within(dialog).getByRole('region', { name: 'Carne Asada Taco estimate details' }),
    ).toBeVisible();
    await user.type(within(dialog).getByRole('textbox', { name: 'Search catalog' }), 'Apple');
    await user.click(within(dialog).getByRole('button', { name: 'search foods' }));
    await user.click(await within(dialog).findByRole('button', { name: /^Add .+ to meal$/ }));
    expect(within(dialog).getByLabelText('Calories for Apple')).toBeVisible();
    await user.click(within(dialog).getByRole('button', { name: 'Save meal' }));

    await waitFor(() => {
      expect(updateMealProposal).toHaveBeenCalledWith(
        90,
        expect.objectContaining({
          name: 'Estimated lunch',
          items: expect.arrayContaining([
            expect.objectContaining({ food_item_id: 7, food_version_id: 9 }),
            expect.objectContaining({ food_item_id: 8, food_version_id: 10 }),
          ]),
        }),
      );
    });
    expect(acceptMealProposal).toHaveBeenCalledWith(90);
    expect(createMealFromDraft).not.toHaveBeenCalled();
  });

  test('does not accept a proposal after the account changes during its update', async () => {
    const user = userEvent.setup();
    const pendingUpdate = deferred();
    fetchDailyDiary.mockResolvedValue({ meals: [], totals: [] });
    createMealProposal.mockResolvedValue(estimatedProposal);
    updateMealProposal.mockReturnValueOnce(pendingUpdate.promise);
    renderWithProviders(<DiaryPage />);

    await user.click(await screen.findByRole('button', { name: 'Map your Meal with AI' }));
    const prompt = await screen.findByRole('dialog', { name: /Map it with AI/ });
    await user.type(within(prompt).getByRole('textbox', { name: 'Describe what you ate' }), 'Taco');
    await user.click(within(prompt).getByRole('button', { name: 'Create estimate' }));

    const editor = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    await user.click(within(editor).getByRole('button', { name: 'Save meal' }));
    expect(updateMealProposal).toHaveBeenCalledOnce();

    await act(async () => {
      startSession({ access: 'different-account', refresh: 'different-refresh' });
      pendingUpdate.resolve();
    });

    expect(acceptMealProposal).not.toHaveBeenCalled();
  });

  test('waits for a new estimate before loading the catalog when the editor reopens', async () => {
    const user = userEvent.setup();
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    createMealProposal.mockResolvedValue(estimatedProposal);
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Map your Meal with AI' }));
    const prompt = await screen.findByRole('dialog', { name: /Map it with AI/ });
    await user.type(
      within(prompt).getByRole('textbox', { name: 'Describe what you ate' }),
      'Carne asada taco',
    );
    await user.click(within(prompt).getByRole('button', { name: 'Create estimate' }));

    const review = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    await within(review).findByText('Apple');
    await user.click(within(review).getByRole('button', { name: 'Cancel' }));
    await waitFor(() => expect(review).not.toBeInTheDocument());
    searchFoods.mockClear();

    await user.click(screen.getByRole('button', { name: 'Map your Meal with AI' }));
    const newPrompt = await screen.findByRole('dialog', { name: /Map it with AI/ });
    expect(within(newPrompt).getByRole('textbox', { name: 'Describe what you ate' })).toHaveValue(
      '',
    );
    expect(searchFoods).not.toHaveBeenCalled();
  });

  test('keeps advanced edits available for a catalog food added after a proposal', async () => {
    const user = userEvent.setup();
    searchFoods.mockImplementation((query) => (query ? [breakfastBurrito] : [apple]));
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    createMealProposal.mockResolvedValue(estimatedProposal);
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Map your Meal with AI' }));
    const estimateDialog = await screen.findByRole('dialog', { name: /Map it with AI/ });
    await user.type(
      within(estimateDialog).getByRole('textbox', { name: 'Describe what you ate' }),
      'Carne asada taco',
    );
    await user.click(within(estimateDialog).getByRole('button', { name: 'Create estimate' }));

    const dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    await user.type(within(dialog).getByRole('textbox', { name: 'Search catalog' }), 'Breakfast');
    await user.click(within(dialog).getByRole('button', { name: 'search foods' }));
    await user.click(await within(dialog).findByRole('button', { name: /^Add .+ to meal$/ }));
    await user.click(within(dialog).getByRole('button', { name: 'Details for Breakfast Burrito' }));
    expect(
      within(dialog).getByRole('region', { name: 'Breakfast Burrito estimate details' }),
    ).toBeVisible();
    expect(
      within(dialog).getByRole('spinbutton', { name: 'Calories for Breakfast Burrito' }),
    ).toBeEnabled();
  });

  test('ignores a stale recent-food response after a catalog search starts', async () => {
    const user = userEvent.setup();
    const recent = deferred();
    const search = deferred();
    searchFoods.mockImplementation((query) => (query ? search.promise : recent.promise));
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    const dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    const searchInput = within(dialog).getByRole('textbox', { name: 'Search catalog' });
    await user.type(searchInput, 'Apple');
    await user.keyboard('{Enter}');

    search.resolve([apple]);
    expect(await within(dialog).findByText('Apple')).toBeVisible();
    recent.resolve([breakfastBurrito]);
    await waitFor(() => expect(within(dialog).getByText('Apple')).toBeVisible());
    expect(within(dialog).queryByText('Breakfast Burrito')).not.toBeInTheDocument();
  });

  test('shows saved natural size counts separately from the canonical food name', async () => {
    const savedApples = {
      ...meal,
      items: [
        {
          ...meal.items[0],
          food_name: 'Red apple',
          servings: '3',
          selected_portion_key: 'size:large',
          portion_options: [
            { key: 'base', label: 'one small apple', serving_multiplier: '1' },
            { key: 'size:large', label: 'Large', serving_multiplier: '1.5' },
          ],
          nutrients: [{ key: 'calories', amount: '300' }],
        },
      ],
    };
    fetchDailyDiary.mockResolvedValue({ meals: [savedApples], totals: [] });
    renderWithProviders(<DiaryPage />);
    expect(await screen.findByText('Red apple')).toBeVisible();
    expect(screen.getByText('2 × Large')).toBeVisible();
  });

  test('renders and saves an AI ingredient move without retaining a top-level duplicate', async () => {
    const user = userEvent.setup();
    const ingredient = (key, name, servings, calories) => ({
      ...estimatedProposal.items[0],
      key,
      name,
      provider_name: '',
      origin_type: 'generic',
      servings,
      nutrients: { calories },
    });
    const eggs = ingredient('eggs', 'Egg', '2', '70');
    const fish = {
      ...ingredient('breaded-tilapia', 'Breaded tilapia', '1', '320'),
      components: [
        ingredient('tilapia', 'Tilapia', '1', '150'),
        ingredient('flour', 'Flour', '1', '50'),
        ingredient('breading', 'Breading', '1', '120'),
      ],
    };
    const original = { ...estimatedProposal, items: [fish, eggs] };
    const corrected = {
      ...original,
      items: [{ ...fish, components: [...fish.components, eggs] }],
    };
    fetchDailyDiary.mockResolvedValue({ meals: [], totals: [] });
    createMealProposal.mockResolvedValue(original);
    followUpMealProposal.mockResolvedValue({
      applied: true,
      message: 'Moved eggs into breaded tilapia.',
      proposal: corrected,
    });
    updateMealProposal.mockResolvedValue(corrected);
    acceptMealProposal.mockResolvedValue(meal);
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Map your Meal with AI' }));
    const estimateDialog = await screen.findByRole('dialog', { name: /Map it with AI/ });
    fireEvent.change(
      within(estimateDialog).getByRole('textbox', { name: 'Describe what you ate' }),
      { target: { value: 'Breaded tilapia made with two eggs, flour and breading' } },
    );
    await user.click(within(estimateDialog).getByRole('button', { name: 'Create estimate' }));
    const dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    expect(within(dialog).getByLabelText('Calories for Egg')).toBeVisible();

    await user.click(within(dialog).getByRole('button', { name: 'Adjust with AI' }));
    fireEvent.change(within(dialog).getByRole('textbox', { name: 'Describe an AI adjustment' }), {
      target: { value: 'Put the two eggs inside the breaded tilapia' },
    });
    await user.click(within(dialog).getByRole('button', { name: 'Apply adjustment' }));
    await within(dialog).findByText('Moved eggs into breaded tilapia.');
    expect(within(dialog).queryByLabelText('Calories for Egg')).not.toBeInTheDocument();
    expect(
      within(dialog).getByRole('spinbutton', { name: 'Calories for Breaded tilapia' }),
    ).toHaveValue(460);
    await user.click(
      within(dialog).getByRole('button', { name: /ingredients? in Breaded tilapia$/ }),
    );
    expect(within(dialog).getAllByLabelText('Calories for Egg')).toHaveLength(1);
    expect(within(dialog).getByRole('spinbutton', { name: 'Calories for Egg' })).toHaveValue(140);
    await user.click(within(dialog).getByRole('button', { name: 'Save meal' }));
    await waitFor(() =>
      expect(updateMealProposal).toHaveBeenCalledWith(
        90,
        expect.objectContaining({
          items: [
            expect.objectContaining({
              key: 'breaded-tilapia',
              components: expect.arrayContaining([
                expect.objectContaining({ key: 'eggs', servings: '2' }),
              ]),
            }),
          ],
        }),
      ),
    );
  });

  test('keeps AI Adjustments in Map Your Meal after estimation', async () => {
    const user = userEvent.setup();
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    createMealProposal.mockResolvedValue(estimatedProposal);
    followUpMealProposal.mockResolvedValue({
      applied: true,
      message: 'Updated the meal.',
      proposal: { ...estimatedProposal, name: 'Updated estimated lunch' },
    });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Map your Meal with AI' }));
    const estimateDialog = await screen.findByRole('dialog', { name: /Map it with AI/ });
    await user.type(
      within(estimateDialog).getByRole('textbox', { name: 'Describe what you ate' }),
      'Carne asada taco',
    );
    await user.click(within(estimateDialog).getByRole('button', { name: 'Create estimate' }));

    const addMealDialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    await user.click(within(addMealDialog).getByRole('button', { name: 'Adjust with AI' }));
    await user.type(
      within(addMealDialog).getByRole('textbox', { name: 'Describe an AI adjustment' }),
      'Add salsa',
    );
    await user.click(within(addMealDialog).getByRole('button', { name: 'Apply adjustment' }));

    await waitFor(() =>
      expect(within(addMealDialog).getByRole('textbox', { name: 'Meal name' })).toHaveValue(
        'Updated estimated lunch',
      ),
    );
    expect(followUpMealProposal).toHaveBeenCalledWith(
      90,
      expect.objectContaining({ follow_up: 'Add salsa', name: 'Estimated lunch' }),
    );
  });

  test('shows catalog estimate tags and details and restores a removed food', async () => {
    const user = userEvent.setup();
    searchFoods.mockResolvedValue([estimatedTaco]);
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    const dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    await user.type(
      within(dialog).getByRole('textbox', { name: 'Search catalog' }),
      'Carne Asada Taco',
    );
    await user.click(within(dialog).getByRole('button', { name: 'search foods' }));

    expect(await within(dialog).findByText('San Diego Taco Co.')).toBeVisible();
    expect(within(dialog).queryByText('AI Estimate')).not.toBeInTheDocument();
    expect(within(dialog).queryByText('91% Confidence')).not.toBeInTheDocument();
    expect(
      within(dialog).queryByRole('link', { name: 'Restaurant nutrition reference' }),
    ).not.toBeInTheDocument();

    await user.click(
      within(dialog).getByRole('button', { name: 'Show catalog details for Carne Asada Taco' }),
    );
    const catalogDetails = within(dialog).getByRole('region', {
      name: 'Carne Asada Taco catalog details',
    });
    const catalogProvider = within(catalogDetails).getByText('San Diego Taco Co.');
    const catalogProvenance = within(catalogDetails).getByText('AI Estimate');
    const catalogConfidence = within(catalogDetails).getByText('91% Confidence');
    expect(catalogProvider.compareDocumentPosition(catalogProvenance)).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );
    expect(catalogProvenance.compareDocumentPosition(catalogConfidence)).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );
    expect(
      within(dialog)
        .getByLabelText('Carne Asada Taco catalog nutrition')
        .compareDocumentPosition(catalogProvenance),
    ).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
    expect(
      within(dialog).getByRole('link', { name: 'Restaurant nutrition reference' }),
    ).toHaveAttribute('href', 'https://example.com/taco-nutrition');

    await user.click(within(dialog).getByRole('button', { name: /^Add .+ to meal$/ }));
    expect(
      within(dialog).getByRole('button', { name: 'Remove Carne Asada Taco from meal' }),
    ).toBeVisible();
    expect(within(dialog).getByRole('button', { name: 'Remove Carne Asada Taco' })).toBeVisible();
    expect(within(dialog).queryByText('Corn tortilla')).not.toBeInTheDocument();
    await user.click(
      within(dialog).getByRole('button', {
        name: /ingredients? in Carne Asada Taco$/,
      }),
    );
    expect(within(dialog).getByText('Corn tortilla')).toBeVisible();
    const path = within(dialog).getByRole('navigation', { name: 'Recipe path' });
    expect(within(path).getByRole('heading', { name: 'Carne Asada Taco' })).toHaveAttribute(
      'aria-current',
      'page',
    );
    expect(
      within(dialog).queryByRole('button', { name: 'Details for Carne Asada Taco' }),
    ).not.toBeInTheDocument();
    await user.click(within(path).getByRole('button', { name: 'Meal items' }));

    await user.click(within(dialog).getByRole('button', { name: 'Details for Carne Asada Taco' }));
    const mealItemDetails = within(dialog).getByRole('region', {
      name: 'Carne Asada Taco estimate details',
    });
    const mealItemProvider = within(mealItemDetails).getByText('San Diego Taco Co.');
    const mealItemProvenance = within(mealItemDetails).getByText('AI Estimate');
    const mealItemConfidence = within(mealItemDetails).getByText('91%');
    expect(mealItemProvenance.compareDocumentPosition(mealItemProvider)).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );
    expect(mealItemProvider.compareDocumentPosition(mealItemConfidence)).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );
    await user.click(within(dialog).getByRole('button', { name: 'Remove Carne Asada Taco' }));

    expect(await within(dialog).findByRole('button', { name: /^Add .+ to meal$/ })).toBeVisible();
    expect(within(dialog).getByText('No meal items yet')).toBeVisible();
  });

  test('protects an unsaved Map Your Meal draft before closing', async () => {
    const user = userEvent.setup();
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    const mealBuilder = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    await user.type(within(mealBuilder).getByRole('textbox', { name: /Meal name/ }), 'Draft lunch');
    await user.click(within(mealBuilder).getByRole('button', { name: 'Cancel' }));

    const discardDialog = screen.getByRole('dialog', {
      name: 'Discard meal changes?',
    });
    await user.click(within(discardDialog).getByRole('button', { name: 'Keep editing' }));
    await waitFor(() =>
      expect(
        screen.queryByRole('dialog', { name: 'Discard meal changes?' }),
      ).not.toBeInTheDocument(),
    );
    const resumedBuilder = screen.getByRole('dialog', { name: /Map Your Meal/ });
    expect(resumedBuilder).toBeVisible();

    await user.click(within(resumedBuilder).getByRole('button', { name: 'Cancel' }));
    await user.click(
      within(screen.getByRole('dialog', { name: 'Discard meal changes?' })).getByRole('button', {
        name: 'Discard changes',
      }),
    );
    await waitFor(() => expect(resumedBuilder).not.toBeInTheDocument());
  });

  test('uses AI Adjustments while editing an existing diary entry', async () => {
    const user = userEvent.setup();
    const saved = {
      ...meal,
      estimate_source: { generator: 'catalog', provider_name: 'MacroMapper catalog' },
      items: [
        {
          ...meal.items[0],
          provider_name: 'Orchard kitchen',
          sources: [{ title: 'Kitchen nutrition sheet', url: 'https://example.com/kitchen' }],
        },
      ],
    };
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [saved], totals: [] });
    adjustMeal.mockResolvedValue({
      applied: true,
      message: 'Added a taco and increased the apple.',
      proposal: {
        ...estimatedProposal,
        name: 'Breakfast',
        notes: 'Early meal',
        entry_date: '2026-08-16',
        items: [
          {
            ...estimatedProposal.items[0],
            key: 'saved-apple',
            food_item_id: 7,
            food_version_id: 9,
            name: 'Apple',
            provider_name: '',
            servings: '2',
            serving_unit: 'item',
            serving_label: 'one apple',
          },
          estimatedProposal.items[0],
        ],
      },
    });
    updateMealFromDraft.mockResolvedValue(meal);
    renderWithProviders(<DiaryPage />);

    await chooseMealAction(user, 'Breakfast', 'Edit meal');
    const dialog = await screen.findByRole('dialog', { name: /Edit meal/ });
    const source = within(within(dialog).getByLabelText('Meal source details'));
    expect(source.getByText('Catalog Estimate')).toBeVisible();
    expect(source.getByText('MacroMapper catalog')).toBeVisible();
    expect(source.getByText('80%')).toBeVisible();
    await user.click(
      within(dialog).getByRole('button', { name: 'Show macro breakdown for Apple' }),
    );
    const food = within(within(dialog).getByLabelText('Apple source details'));
    expect(food.getByText('User Entered')).toBeVisible();
    expect(food.getByText('Orchard kitchen')).toBeVisible();
    expect(food.getByText('Not scored')).toBeVisible();
    expect(food.getByRole('link', { name: 'Kitchen nutrition sheet' })).toHaveAttribute(
      'href',
      'https://example.com/kitchen',
    );
    expect(within(dialog).getByRole('button', { name: 'Adjust with AI' })).toBeVisible();
    await user.click(within(dialog).getByRole('button', { name: 'Adjust with AI' }));
    await user.type(
      within(dialog).getByRole('textbox', { name: 'Describe an AI adjustment' }),
      'Add a taco and make that two apples',
    );
    await user.click(within(dialog).getByRole('button', { name: 'Apply adjustment' }));

    expect(await within(dialog).findByLabelText('Calories for Carne Asada Taco')).toBeVisible();
    expect(source.getByText('AI Estimate')).toBeVisible();
    expect(source.getByText('OpenAI')).toBeVisible();
    expect(source.getByText('84%')).toBeVisible();
    expect(adjustMeal).toHaveBeenCalledWith(
      11,
      expect.objectContaining({
        adjustment: 'Add a taco and make that two apples',
        name: 'Breakfast',
      }),
    );
    expect(createDraftAdjustment).not.toHaveBeenCalled();
    expect(followUpMealProposal).not.toHaveBeenCalled();

    await user.click(within(dialog).getByRole('button', { name: 'Save changes' }));
    await waitFor(() =>
      expect(updateMealFromDraft).toHaveBeenCalledWith(
        11,
        expect.objectContaining({
          items: [
            expect.objectContaining({ food_item_id: 7, food_version_id: 9, servings: '2' }),
            expect.objectContaining({ food_item_id: 8, food_version_id: 10, servings: '1' }),
          ],
        }),
      ),
    );
  });

  test('blocks an impossible meal date and saves the corrected date', async () => {
    const user = userEvent.setup();
    const savedMeal = { ...meal, entry_date: '2026-03-31' };
    fetchDailyDiary.mockResolvedValue({
      date: savedMeal.entry_date,
      meals: [savedMeal],
      totals: [],
    });
    updateMealFromDraft.mockResolvedValue({ ...savedMeal, entry_date: '2026-02-28' });
    renderWithProviders(<DiaryPage />);

    await chooseMealAction(user, savedMeal.name, 'Edit meal');
    const dialog = within(await screen.findByRole('dialog', { name: /Edit meal/ }));
    await user.click(dialog.getByRole('button', { name: 'Date & notes' }));
    const date = within(dialog.getByRole('group', { name: 'Date' }));
    await user.click(date.getByRole('spinbutton', { name: 'Month' }));
    await user.paste('02');

    expect(dialog.getByText('Enter a valid meal date.')).toBeVisible();
    const save = dialog.getByRole('button', { name: 'Save changes' });
    expect(save).toBeDisabled();
    const dateToggle = dialog.getByRole('button', { name: 'Date & notes' });
    await user.click(dateToggle);
    expect(save).toBeDisabled();
    await user.click(dateToggle);
    expect(date.getByRole('spinbutton', { name: 'Month' })).toHaveTextContent('02');
    expect(date.getByRole('spinbutton', { name: 'Day' })).toHaveTextContent('31');
    await user.click(dialog.getByRole('button', { name: 'Adjust with AI' }));
    await user.type(
      dialog.getByRole('textbox', { name: 'Describe an AI adjustment' }),
      'Add an apple',
    );
    expect(dialog.getByRole('button', { name: 'Apply adjustment' })).toBeDisabled();
    await user.keyboard('{Control>}{Enter}{/Control}');
    expect(adjustMeal).not.toHaveBeenCalled();
    expect(updateMealFromDraft).not.toHaveBeenCalled();

    await user.click(date.getByRole('spinbutton', { name: 'Day' }));
    await user.paste('28');
    expect(dialog.queryByText('Enter a valid meal date.')).not.toBeInTheDocument();
    await user.click(save);
    expect(updateMealFromDraft).toHaveBeenCalledExactlyOnceWith(
      savedMeal.id,
      expect.objectContaining({ entry_date: '2026-02-28' }),
    );
  });

  test('edits a meal and replaces its component quantity', async () => {
    const user = userEvent.setup();
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [meal], totals: [] });
    updateMealFromDraft.mockResolvedValue({ ...meal, name: 'Brunch' });
    renderWithProviders(<DiaryPage />);

    await chooseMealAction(user, 'Breakfast', 'Edit meal');
    const dialog = await screen.findByRole('dialog', { name: /Edit meal/ });
    const nameInput = within(dialog).getByRole('textbox', { name: /Meal name/ });
    await user.clear(nameInput);
    await user.type(nameInput, 'Brunch');
    const servings = within(dialog).getByLabelText('Quantity for Apple');
    await user.clear(servings);
    await user.type(servings, '2');
    await user.click(within(dialog).getByRole('button', { name: 'Save changes' }));

    await waitFor(() => {
      expect(updateMealFromDraft).toHaveBeenCalledWith(
        11,
        expect.objectContaining({
          name: 'Brunch',
          items: [expect.objectContaining({ food_item_id: 7, food_version_id: 9, servings: '2' })],
        }),
      );
    });
    expect(createDraftAdjustment).not.toHaveBeenCalled();
    expect(followUpMealProposal).not.toHaveBeenCalled();
    expect(updateMealProposal).not.toHaveBeenCalled();
    expect(acceptMealProposal).not.toHaveBeenCalled();
  });

  test('shows catalog composite nutrition in Map Your Meal and expanded components', async () => {
    const user = userEvent.setup();
    searchFoods.mockResolvedValue([breakfastBurrito]);
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [], totals: [] });
    renderWithProviders(<DiaryPage />);

    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
    const dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
    await user.type(
      within(dialog).getByRole('textbox', { name: 'Search catalog' }),
      'Breakfast Burrito',
    );
    await user.click(within(dialog).getByRole('button', { name: 'search foods' }));
    await within(dialog).findByRole('button', { name: /^Add .+ to meal$/ });
    await user.click(within(dialog).getByRole('button', { name: /^Add .+ to meal$/ }));

    expect(
      within(dialog).getByRole('spinbutton', { name: 'Calories for Breakfast Burrito' }),
    ).toHaveValue(650);
    expect(
      within(dialog).getByRole('spinbutton', { name: 'Quantity for Breakfast Burrito' }),
    ).toBeEnabled();
    await user.click(
      within(dialog).getByRole('button', { name: /ingredients? in Breakfast Burrito$/ }),
    );
    expect(
      within(dialog).getByRole('spinbutton', { name: 'Calories for Flour tortilla' }),
    ).toHaveValue(200);
    expect(
      within(dialog).getByRole('spinbutton', { name: 'Calories for Egg and potato filling' }),
    ).toHaveValue(450);
    const ingredients = within(
      within(dialog).getByRole('list', { name: 'Ingredients in Breakfast Burrito' }),
    );
    expect(ingredients.getAllByRole('spinbutton', { name: /^Quantity for / })).toHaveLength(2);
    for (const name of ['Flour tortilla', 'Egg and potato filling']) {
      expect(
        within(ingredients.getByRole('group', { name: `Portion of ${name}` })).getByRole(
          'spinbutton',
          { name: 'Quantity for ' + name },
        ),
      ).toBeEnabled();
    }
    await user.click(within(dialog).getByRole('button', { name: 'Details for Flour tortilla' }));
    expect(
      within(dialog).getByRole('spinbutton', { name: 'Protein for Flour tortilla' }),
    ).toBeVisible();
    expect(within(dialog).getByRole('button', { name: 'Remove Flour tortilla' })).toBeVisible();
  });

  test('shows nutrition for a saved composite item and each component', async () => {
    const user = userEvent.setup();
    const compositeMeal = {
      ...meal,
      name: 'Lunch',
      items: [
        {
          ...meal.items[0],
          id: 22,
          food_item_id: 10,
          food_version_id: 12,
          food_name: 'Avocado toast',
          serving_unit: 'serving',
          serving_label: 'one serving',
          nutrients: [{ key: 'calories', name: 'Calories', unit: 'kcal', amount: '220.0000' }],
          component_snapshot: [
            {
              food_item_id: 11,
              food_version_id: 13,
              food_name: 'Avocado',
              servings: '1.0000',
              serving_quantity: '1.000',
              serving_unit: 'item',
              serving_label: 'one avocado',
              nutrients: [{ key: 'calories', name: 'Calories', unit: 'kcal', amount: '160.0000' }],
              components: [],
            },
            {
              food_item_id: 12,
              food_version_id: 14,
              food_name: 'Toast',
              servings: '1.0000',
              serving_quantity: '1.000',
              serving_unit: 'slice',
              serving_label: 'one slice',
              nutrients: [{ key: 'calories', name: 'Calories', unit: 'kcal', amount: '60.0000' }],
              components: [],
            },
          ],
        },
      ],
    };
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [compositeMeal], totals: [] });
    renderWithProviders(<DiaryPage />);

    await chooseMealAction(user, 'Lunch', 'Edit meal');
    const dialog = await screen.findByRole('dialog', { name: /Edit meal/ });
    expect(
      within(dialog).getByRole('spinbutton', { name: 'Calories for Avocado toast' }),
    ).toHaveValue(220);

    await user.click(
      within(dialog).getByRole('button', { name: /ingredients? in Avocado toast$/ }),
    );
    expect(within(dialog).getByRole('spinbutton', { name: 'Calories for Avocado' })).toHaveValue(
      160,
    );
    expect(within(dialog).getByRole('spinbutton', { name: 'Calories for Toast' })).toHaveValue(60);
  });

  test.each(['Retry', 'Cancel'])(
    'locks a pending deletion and supports %s after failure',
    async (action) => {
      const user = userEvent.setup();
      fetchDailyDiary.mockResolvedValue({ meals: [meal], totals: [] });
      const pending = Promise.withResolvers();
      deleteMeal.mockReturnValueOnce(pending.promise).mockResolvedValue(null);
      renderWithProviders(<DiaryPage />);
      await chooseMealAction(user, 'Breakfast', 'Delete meal');
      const dialog = within(await screen.findByRole('dialog', { name: 'Delete Breakfast?' }));
      await user.dblClick(dialog.getByRole('button', { name: 'Delete meal' }));
      expect(dialog.getByRole('button', { name: 'Deleting…' })).toBeDisabled();
      expect(dialog.getByRole('button', { name: 'Cancel' })).toBeDisabled();
      expect(deleteMeal).toHaveBeenCalledExactlyOnceWith(11);
      await act(async () => pending.reject(new Error('Unable to delete breakfast.')));
      expect(dialog.getByRole('alert')).toHaveTextContent('Unable to delete breakfast.');
      expect(fetchDailyDiary).toHaveBeenCalledOnce();
      await user.click(dialog.getByRole('button', { name: action }));
      await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
      expect(deleteMeal.mock.calls).toEqual(action === 'Retry' ? [[11], [11]] : [[11]]);
    },
  );
  test('deletes a meal after confirmation', async () => {
    const user = userEvent.setup();
    fetchDailyDiary.mockResolvedValue({ date: '2026-08-16', meals: [meal], totals: [] });
    deleteMeal.mockResolvedValue(null);
    renderWithProviders(<DiaryPage />);

    await chooseMealAction(user, 'Breakfast', 'Delete meal');
    const dialog = await screen.findByRole('dialog', { name: 'Delete Breakfast?' });
    await user.click(within(dialog).getByRole('button', { name: 'Delete meal' }));

    await waitFor(() => expect(deleteMeal).toHaveBeenCalledWith(11));
  });
  test('a network failure while estimating preserves the description and allows retry or cancel', async () => {
    const user = userEvent.setup();
    fetchDailyDiary.mockResolvedValue({ meals: [], totals: [] });
    createMealProposal.mockRejectedValueOnce(
      new Error(
        'Could not reach the server. Your meal description is still here. Please try again.',
      ),
    );
    renderWithProviders(<DiaryPage />);
    await screen.findByText('Nothing logged yet');
    await user.click(screen.getByRole('button', { name: 'Map your Meal with AI' }));
    const dialog = await screen.findByRole('dialog', { name: /Map it with AI/ });
    const description = within(dialog).getByRole('textbox', { name: 'Describe what you ate' });
    await user.type(description, 'An apple');
    await user.click(within(dialog).getByRole('button', { name: 'Create estimate' }));
    expect(await within(dialog).findByText(/Your meal description is still here/)).toBeVisible();
    expect(description).toHaveValue('An apple');
    expect(within(dialog).getByRole('button', { name: 'Cancel' })).toBeEnabled();
    expect(within(dialog).getByRole('button', { name: 'Create estimate' })).toBeEnabled();
    createMealProposal.mockResolvedValueOnce(estimatedProposal);
    await user.click(within(dialog).getByRole('button', { name: 'Create estimate' }));
    expect(await screen.findByRole('dialog', { name: /Map Your Meal/ })).toBeVisible();
  });

  test.each(['manual', 'edit', 'proposal-update', 'proposal-accept'])(
    'a network failure during %s save keeps the editable meal and releases its controls',
    async (mode) => {
      const user = userEvent.setup();
      fetchDailyDiary.mockResolvedValue({ meals: mode === 'edit' ? [meal] : [], totals: [] });
      renderWithProviders(<DiaryPage />);
      let dialog;
      if (mode === 'edit') {
        updateMealFromDraft.mockRejectedValueOnce(
          new Error('Could not save this meal. Your draft is still here. Please try again.'),
        );
        await chooseMealAction(user, 'Breakfast', 'Edit meal');
        dialog = await screen.findByRole('dialog', { name: /Edit meal/ });
      } else {
        await screen.findByText('Nothing logged yet');
        if (mode.startsWith('proposal')) {
          createMealProposal.mockResolvedValueOnce(estimatedProposal);
          await user.click(screen.getByRole('button', { name: 'Map your Meal with AI' }));
          dialog = await screen.findByRole('dialog', { name: /Map it with AI/ });
          await user.type(
            within(dialog).getByRole('textbox', { name: 'Describe what you ate' }),
            'An apple',
          );
          await user.click(within(dialog).getByRole('button', { name: 'Create estimate' }));
          dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
          if (mode === 'proposal-update')
            updateMealProposal.mockRejectedValueOnce(
              new Error('Could not save this meal. Your draft is still here. Please try again.'),
            );
          else {
            updateMealProposal.mockResolvedValueOnce(estimatedProposal);
            acceptMealProposal.mockRejectedValueOnce(
              new Error('Could not save this meal. Your draft is still here. Please try again.'),
            );
          }
        } else {
          createMealFromDraft.mockRejectedValueOnce(
            new Error('Could not save this meal. Your draft is still here. Please try again.'),
          );
          await user.click(screen.getByRole('button', { name: 'Chart your Course Manually' }));
          dialog = await screen.findByRole('dialog', { name: /Map Your Meal/ });
          await user.click(await within(dialog).findByRole('button', { name: /^Add .+ to meal$/ }));
        }
      }
      const name = within(dialog).getByRole('textbox', { name: /Meal name/ });
      await user.clear(name);
      await user.type(name, 'Keep my draft');
      const save = within(dialog).getByRole('button', {
        name: mode === 'edit' ? 'Save changes' : 'Save meal',
      });
      await user.click(save);
      expect(await within(dialog).findByText(/Your draft is still here/)).toBeVisible();
      expect(name).toHaveValue('Keep my draft');
      expect(save).toBeEnabled();
      expect(within(dialog).getByRole('button', { name: 'Cancel' })).toBeEnabled();
    },
  );

  test('keeps the loaded diary visible without refetching when the access token rotates', async () => {
    startSession({ access: 'access-token', refresh: 'refresh-token' });
    fetchDailyDiary.mockResolvedValue({ meals: [meal], totals: [] });
    renderWithProviders(<DiaryPage />);
    expect(await screen.findByRole('heading', { name: 'Breakfast' })).toBeVisible();
    expect(fetchDailyDiary).toHaveBeenCalledOnce();

    await act(async () => {
      rotateSessionTokens({ access: 'rotated-token' }, getSessionVersion(), 'refresh-token');
    });

    expect(screen.getByRole('heading', { name: 'Breakfast' })).toBeVisible();
    expect(fetchDailyDiary).toHaveBeenCalledOnce();
  });

  test('a rejected daily load exposes a working retry', async () => {
    const user = userEvent.setup();
    fetchDailyDiary.mockRejectedValueOnce(new Error('Could not load this day. Please try again.'));
    renderWithProviders(<DiaryPage />);
    expect(await screen.findByText('Could not load this day. Please try again.')).toBeVisible();
    fetchDailyDiary.mockResolvedValueOnce({ meals: [meal], totals: [] });
    expect(screen.queryByText('Nothing logged yet')).not.toBeInTheDocument();
    expect(screen.queryByText('0 entries')).not.toBeInTheDocument();
    expect(screen.queryByRole('group', { name: 'Daily nutrition totals' })).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Retry' }));
    expect(await screen.findByRole('heading', { name: 'Breakfast' })).toBeVisible();
  });

  test.each(['success', 'failure'])(
    'ignores an older daily %s after the user selects a newer day',
    async (result) => {
      const older = Promise.withResolvers();
      fetchDailyDiary
        .mockReturnValueOnce(older.promise)
        .mockResolvedValue({ meals: [], totals: [] });
      renderWithProviders(<DiaryPage />);
      const user = userEvent.setup();
      const trigger = screen.getByRole('button', { name: /^choose diary date/ });
      const currentDate = fetchDailyDiary.mock.calls[0][0];
      const nextDay = currentDate.endsWith('-14') ? '15' : '14';
      const nextDate = currentDate.slice(0, 8) + nextDay;
      await user.click(trigger);
      await user.click(within(screen.getByRole('grid')).getByText(String(Number(nextDay))));
      await screen.findByText('Nothing logged yet');
      await act(async () => {
        if (result === 'success') older.resolve({ meals: [meal], totals: [] });
        else older.reject(new Error('Old request failed'));
      });
      expect(trigger).toHaveAccessibleName(`choose diary date, current date ${nextDate}`);
      expect(fetchDailyDiary).toHaveBeenLastCalledWith(nextDate, expect.any(AbortSignal));
      expect(screen.getByText('Nothing logged yet')).toBeVisible();
      expect(screen.queryByRole('heading', { name: 'Breakfast' })).not.toBeInTheDocument();
      expect(screen.queryByText('Old request failed')).not.toBeInTheDocument();
    },
  );
});
