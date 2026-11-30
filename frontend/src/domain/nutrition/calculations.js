import { MACRO_CALORIE_FIELDS, PRIMARY_NUTRIENT_FIELDS } from './definitions';

export function savedNutrientAmount(nutrients, key) {
  const value = nutrients.find((nutrient) => nutrient.key === key)?.amount;
  if (value == null || value === '') return null;
  const amount = Number(value);
  return Number.isFinite(amount) ? amount : null;
}

export const nutrientArrayToValues = (nutrients = [], divisor = 1) => {
  const safeNutrients = Array.isArray(nutrients) ? nutrients : [];
  const safeDivisor = Number(divisor);
  const validDivisor = Number.isFinite(safeDivisor) && safeDivisor > 0 ? safeDivisor : 1;

  return Object.fromEntries(
    safeNutrients.map((nutrient) => {
      if (!nutrient || typeof nutrient !== 'object') return ['', ''];
      if (nutrient.amount == null || nutrient.amount === '') return [nutrient.key, nutrient.amount];
      const amount = Number(nutrient.amount);
      return [
        nutrient.key,
        Number.isFinite(amount) ? String(amount / validDivisor) : nutrient.amount,
      ];
    }),
  );
};

export const servingsValue = (item) => {
  if (!item || typeof item !== 'object') return 0;
  const servings = Number(item.servings);
  return Number.isFinite(servings) && servings > 0 ? servings : 0;
};

function perServingNutrient(item, key) {
  if (!item || typeof item !== 'object') return null;
  const components = Array.isArray(item.components) ? item.components : [];
  const coverage = item.evidence?.nutrients?.[key];
  const value = item.nutrients?.[key];
  if (coverage?.status === 'official_verified' && value != null && value !== '') {
    const numeric = Number(value);
    if (Number.isFinite(numeric)) return numeric;
  }
  if (components.length) {
    const knownValues = components
      .map((component) => ({
        value: perServingNutrient(component, key),
        servings: servingsValue(component),
      }))
      .filter(({ value }) => value != null && Number.isFinite(value));
    if (!knownValues.length) return null;
    return knownValues.reduce((total, entry) => total + entry.value * entry.servings, 0);
  }
  if (value == null || value === '') return null;
  const numeric = Number(value);
  return Number.isFinite(numeric) ? numeric : null;
}

export function itemNutrientTotal(item, key) {
  const value = perServingNutrient(item, key);
  return value == null || !Number.isFinite(value) ? null : value * servingsValue(item);
}

export function mealNutrientTotal(items = [], key) {
  const safeItems = Array.isArray(items) ? items : [];
  const knownValues = safeItems
    .map((item) => itemNutrientTotal(item, key))
    .filter((value) => value != null && Number.isFinite(value));
  return knownValues.length ? knownValues.reduce((total, value) => total + value, 0) : null;
}

export const mealNutrientValues = (items = [], fields = PRIMARY_NUTRIENT_FIELDS) =>
  Object.fromEntries(fields.map(({ key }) => [key, mealNutrientTotal(items, key)]));

export function macroCalorieSegments(values = {}) {
  if (!values || typeof values !== 'object') return [];
  const segments = MACRO_CALORIE_FIELDS.filter(
    (field) => values[field.key] != null && Number.isFinite(Number(values[field.key])),
  ).map((field) => {
    const grams = Math.max(Number(values[field.key]) || 0, 0);
    return {
      ...field,
      grams,
      calories: grams * field.caloriesPerGram,
    };
  });
  const totalCalories = segments.reduce((total, segment) => total + segment.calories, 0);
  return totalCalories > 0
    ? segments.map((segment) => ({
        ...segment,
        percentage: (segment.calories / totalCalories) * 100,
      }))
    : [];
}

function sumKnownAmounts(items, key) {
  let total = null;
  for (const item of items) {
    const value = item[key];
    if (value == null) continue;
    const amount = Number(value);
    if (Number.isFinite(amount)) total = (total ?? 0) + amount;
  }
  return total;
}

export function summarizeCalorieContributions(
  contributions = [],
  { maxItems = 5, otherKey = 'other-items', otherLabel = (count) => `Other (${count})` } = {},
) {
  const sorted = (Array.isArray(contributions) ? contributions : []).filter(
    (item) => item && typeof item === 'object',
  );
  sorted.sort((first, second) => {
    const firstCalories = Number.isFinite(Number(first.calories)) ? Number(first.calories) : 0;
    const secondCalories = Number.isFinite(Number(second.calories)) ? Number(second.calories) : 0;
    if (secondCalories !== firstCalories) {
      return secondCalories - firstCalories;
    }
    const firstName = String(first.name || '');
    const secondName = String(second.name || '');
    return firstName.localeCompare(secondName);
  });

  if (sorted.length <= maxItems) return sorted;
  const visibleCount = maxItems - 1;
  const remaining = sorted.slice(visibleCount);
  const count = remaining.length;
  let formattedOtherLabel;
  if (typeof otherLabel === 'function') {
    try {
      formattedOtherLabel = otherLabel(count);
    } catch (_err) {
      formattedOtherLabel = `Other (${count})`;
    }
  } else if (typeof otherLabel === 'string' && otherLabel.trim() !== '') {
    formattedOtherLabel = otherLabel.trim();
  } else {
    formattedOtherLabel = `Other (${count})`;
  }

  return [
    ...sorted.slice(0, visibleCount),
    {
      key: otherKey,
      name: formattedOtherLabel,
      isOther: true,
      groupedItems: remaining,
      componentNames: remaining.map((item) => item.name || 'Item'),
      calories: sumKnownAmounts(remaining, 'calories') ?? 0,
      ...Object.fromEntries(
        MACRO_CALORIE_FIELDS.map(({ key }) => [key, sumKnownAmounts(remaining, key)]),
      ),
    },
  ];
}

export function itemCalorieContributions(items = []) {
  const safeItems = Array.isArray(items) ? items : [];
  if (!safeItems.length) return [];
  const singleComposite = safeItems.length === 1 && Boolean(safeItems[0]?.components?.length);
  const chartItems = singleComposite ? safeItems[0].components : safeItems;
  const parentServings = singleComposite ? servingsValue(safeItems[0]) : 1;

  return (Array.isArray(chartItems) ? chartItems : []).flatMap((item, index) => {
    if (!item || typeof item !== 'object') return [];
    const calories = itemNutrientTotal(item, 'calories');
    if (calories == null || !Number.isFinite(calories)) return [];
    const itemKey = item.key || item.food_item_id || item.food_version_id || `item-${index}`;
    const itemName = item.name || item.food_name || item.food_item_name || 'Item';

    return [
      {
        key: String(itemKey),
        name: String(itemName),
        calories: calories * parentServings,
        ...Object.fromEntries(
          MACRO_CALORIE_FIELDS.map(({ key }) => {
            const value = itemNutrientTotal(item, key);
            return [key, value == null || !Number.isFinite(value) ? null : value * parentServings];
          }),
        ),
      },
    ];
  });
}
