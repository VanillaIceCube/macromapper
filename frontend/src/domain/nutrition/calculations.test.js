import {
  draftItemContributions,
  percentageOf,
  scaleCalorieContributions,
  savedMealNutrientValues,
  rankMealCalorieContributions,
  itemNutrientTotal,
  mealNutrientTotal,
  macroCalorieSegments,
  mealNutrientValues,
  nutrientArrayToValues,
} from './calculations';

const leaf = (key, nutrients, servings = '1') => ({
  key,
  name: key,
  servings,
  nutrients,
  ingredients: [],
});

describe('nutrition calculations', () => {
  test('keeps missing secondary nutrients distinct from a measured zero in a draft', () => {
    const nutrients = nutrientArrayToValues([
      { key: 'sodium', amount: null },
      { key: 'sugar', amount: '' },
      { key: 'fiber', amount: 0 },
    ]);
    const food = leaf('apple', nutrients);
    const fields = ['sodium', 'sugar', 'fiber'].map((key) => ({ key }));
    expect(mealNutrientValues([food], fields)).toEqual({ sodium: null, sugar: null, fiber: 0 });
    expect(
      itemNutrientTotal(
        { ...food, nutrient_provenance: { nutrients: { sugar: { status: 'official_verified' } } } },
        'sugar',
      ),
    ).toBeNull();
  });

  test('rolls recursive ingredient nutrients into item and meal totals', () => {
    const composite = {
      key: 'sandwich',
      name: 'Sandwich',
      servings: '2',
      nutrients: {},
      ingredients: [
        leaf('bread', { calories: '100', protein: '4' }, '2'),
        leaf('filling', { calories: '200', protein: '20' }, '0.5'),
      ],
    };

    expect(itemNutrientTotal(composite, 'calories')).toBe(600);
    expect(itemNutrientTotal(composite, 'protein')).toBe(36);
    expect(mealNutrientValues([composite, leaf('fruit', { calories: '50' })])).toEqual({
      calories: 650,
      protein: 36,
      carbohydrates: null,
      fat: null,
    });
  });

  test('converts macro grams into calorie-weighted chart segments', () => {
    const segments = macroCalorieSegments({ protein: 10, carbohydrates: 20, fat: 5 });

    expect(segments.map(({ key, calories }) => ({ key, calories }))).toEqual([
      { key: 'protein', calories: 40 },
      { key: 'carbohydrates', calories: 80 },
      { key: 'fat', calories: 45 },
    ]);
    expect(segments.reduce((total, segment) => total + segment.percentage, 0)).toBeCloseTo(100);
  });

  test('scales recipe ingredients to the amount eaten while preserving the full recipe for editing', () => {
    const composite = {
      key: 'plate',
      name: 'Plate',
      servings: '2',
      nutrients: {},
      ingredients: [
        leaf('protein', { calories: '150', protein: '20' }),
        leaf('side', { calories: '100', carbohydrates: '20' }),
      ],
    };

    const [protein, side] = draftItemContributions(composite.ingredients, 600, 2);
    expect(protein).toMatchObject({
      calories: 300,
      protein: 40,
      percentage: 50,
      relativeBarWidth: 100,
      portionCalories: 150,
    });
    expect(side).toMatchObject({
      calories: 200,
      carbohydrates: 40,
      portionCalories: 100,
    });
    expect(side.percentage).toBeCloseTo(100 / 3);
    expect(side.relativeBarWidth).toBeCloseTo(200 / 3);
  });

  test('safely handles non-finite, null, or malformed inputs in calculations', () => {
    expect(itemNutrientTotal(null, 'calories')).toBeNull();
    expect(itemNutrientTotal({ nutrients: { calories: 'NaN' } }, 'calories')).toBeNull();
    expect(
      itemNutrientTotal({ nutrients: { calories: '100' }, servings: 'invalid' }, 'calories'),
    ).toBe(0);
    expect(
      mealNutrientTotal(
        [null, { nutrients: { calories: 'Infinity' } }, leaf('apple', { calories: '95' })],
        'calories',
      ),
    ).toBe(95);
  });

  test('keeps foods editable when recorded energy is missing and preserves measured zero', () => {
    const foods = [
      leaf('apple', { calories: '95' }),
      leaf('water', { calories: 0 }),
      leaf('unknown', { calories: 'NaN', protein: 10 }),
    ];
    expect(draftItemContributions(foods, 95)).toMatchObject([
      { item: { key: 'apple' }, percentage: 100, relativeBarWidth: 100 },
      { item: { key: 'water' }, portionCalories: 0, percentage: 0, relativeBarWidth: 0 },
      {
        item: { key: 'unknown' },
        calories: null,
        portionCalories: null,
        protein: 10,
        percentage: null,
        relativeBarWidth: 0,
      },
    ]);
    expect(percentageOf(null, 50)).toBeNull();
    expect(percentageOf(2, 0)).toBeNull();
    expect(percentageOf(2, Infinity)).toBeNull();
    expect(macroCalorieSegments({ protein: '', fat: 1 }).map((row) => row.key)).toEqual(['fat']);
  });

  test('ranks and scales every meal without changing the diary order or its nutrient values', () => {
    const entries = [10, 60, 20, 50, 30, 40].map((calories, i) => ({
      name: `Meal ${i}`,
      calories,
      protein: calories / 4,
      fat: i === 0 ? '0' : null,
    }));
    const rows = rankMealCalorieContributions(Object.freeze(entries));
    expect(rows.map((row) => row.calories)).toEqual([60, 50, 40, 30, 20, 10]);
    expect(rows[0]).toMatchObject({ name: 'Meal 1', relativeBarWidth: 100 });
    expect(rows.at(-1)).toMatchObject({
      calories: 10,
      protein: 2.5,
      fat: '0',
    });
    expect(rows[0].fat).toBeNull();
    expect(rows.at(-1).relativeBarWidth).toBeCloseTo(100 / 6);
    expect(rows.reduce((total, row) => total + row.percentage, 0)).toBeCloseTo(100);
  });

  test('orders tied meals by name and excludes invalid calories from the scale', () => {
    expect(rankMealCalorieContributions(null)).toEqual([]);
    const rows = rankMealCalorieContributions([
      { name: 'B', calories: '100' },
      { name: 'A', calories: '100' },
      null,
      { name: 'Broken', calories: Infinity },
      { name: 'Zero', calories: 0 },
    ]);
    expect(rows.map(({ name }) => name)).toEqual(['A', 'B', 'Broken', 'Zero']);
    expect(rows[0]).toMatchObject({ percentage: 50, relativeBarWidth: 100 });
    expect(rows[2]).toMatchObject({ percentage: null, relativeBarWidth: 0 });
    expect(scaleCalorieContributions([null, { calories: 0 }])).toMatchObject([
      { percentage: 0, relativeBarWidth: 0 },
    ]);
  });

  test('sums historical snapshot amounts exactly once regardless of the recorded portion', () => {
    const meals = [
      {
        servings: '2',
        nutrients: [
          { key: 'calories', amount: '200' },
          { key: 'fat', amount: '0' },
        ],
      },
      {
        servings: '0.5',
        nutrients: [
          { key: 'calories', amount: '25' },
          { key: 'protein', amount: '' },
          null,
          { key: 'sodium', amount: 'unavailable' },
        ],
      },
    ];
    expect(savedMealNutrientValues(meals)).toMatchObject({
      calories: 225,
      fat: 0,
      protein: null,
      sodium: null,
    });
  });
});
