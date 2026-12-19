import { catalogFoodToMealItem } from '../meal-item';
import { mealNutrientValues, NUTRIENT_FIELDS } from '../nutrition';

export function newFood(name) {
  return {
    name,
    origin: 'homemade',
    producer: '',
    product_code: '',
    visibility: 'public',
    serving_quantity: '1',
    serving_unit: 'serving',
    serving_label: '',
    nutrients: {},
    ingredients: [],
  };
}

function amountError(value, whole, precision, positive = false) {
  const text = String(value).trim();
  if (!text) return 'Required';
  if (!/^-?[0-9]*[.]?[0-9]*$/.test(text) || !Number.isFinite(Number(text))) return 'Use a number';
  if (positive && Number(text) <= 0) return 'More than 0';
  if (text.startsWith('-')) return '0 or more';
  const [integer, fraction = ''] = text.split('.');
  if (integer.length > whole) return 'Max ' + whole + ' digits';
  if (fraction.length > precision) return 'Max ' + precision + ' decimals';
  return null;
}

export function validateFood(food) {
  const errors = {};
  if (!food.name.trim()) errors.name = 'Enter a food name.';
  if (['restaurant', 'branded'].includes(food.origin) && !food.producer.trim()) {
    errors.producer =
      food.origin === 'restaurant' ? 'Enter the restaurant name.' : 'Enter the brand name.';
  }
  const quantityError = amountError(food.serving_quantity, 7, 3, true);
  if (quantityError) errors.serving_quantity = quantityError;
  if (food.ingredients.length) {
    for (const [index, row] of food.ingredients.entries()) {
      const item = row.draft ?? row.food;
      const error = amountError(row.servings, 6, 4, true);
      if (error) errors['servings-' + index] = error;
      if (item.visibility !== 'public' && food.visibility === 'public') {
        errors.ingredients =
          food.origin === 'homemade'
            ? 'Replace private ingredients or choose Private for this recipe.'
            : 'Replace private ingredients with public foods.';
      }
    }
  } else {
    const entered = Object.entries(food.nutrients).filter(([, value]) => value.trim());
    if (!entered.length && food.visibility === 'public')
      errors.nutrients = 'Enter at least one nutrient or add an ingredient.';
    for (const [key, value] of entered) {
      const error = amountError(value, 8, 4);
      if (error) errors[key] = error;
    }
  }
  return errors;
}

export function recipeNutrition(ingredients) {
  const items = ingredients.map(({ food, draft, servings }) => ({
    ...(draft ? { nutrients: draftNutrients(draft) } : catalogFoodToMealItem(food)),
    servings,
  }));
  const totals = mealNutrientValues(items, NUTRIENT_FIELDS);
  return Object.fromEntries(
    Object.entries(totals)
      .filter(([, value]) => value != null)
      .map(([key, value]) => [key, String(Number(value.toFixed(4)))]),
  );
}

export function draftNutrients(food) {
  return food.ingredients.length ? recipeNutrition(food.ingredients) : food.nutrients;
}

// Paths are ingredient positions in a draft. Only the active food can add or remove rows.
export function draftNodes(food, path = []) {
  return [
    { food, path },
    ...food.ingredients.flatMap(({ draft }, index) =>
      draft ? draftNodes(draft, [...path, index]) : [],
    ),
  ];
}

export function replaceDraft(root, path, replacement) {
  if (!path.length) return replacement;
  const [first, ...rest] = path;
  const ingredients = root.ingredients.slice();
  const row = ingredients[first];
  ingredients[first] = { ...row, draft: replaceDraft(row.draft, rest, replacement) };
  return { ...root, ingredients };
}

export function foodPayload(food, nutrients = draftNutrients(food)) {
  const {
    name,
    origin,
    producer,
    product_code,
    visibility,
    serving_quantity,
    serving_unit,
    serving_label,
    ingredients,
  } = food;
  return {
    name: name.trim(),
    origin,
    visibility,
    producer: visibility === 'private' || origin === 'generic' ? '' : producer.trim(),
    product_code: origin === 'homemade' ? '' : product_code.trim(),
    definition: {
      serving_quantity: serving_quantity.trim(),
      serving_unit,
      serving_label: serving_label.trim(),
      holistic_provenance: visibility === 'public' ? 'community_estimate' : 'user_entered',
      nutrients: Object.fromEntries(
        Object.entries(nutrients)
          .filter(([, value]) => value.trim())
          .map(([key, value]) => [key, value.trim()]),
      ),
      ingredients: ingredients.map(({ food: item, draft, servings }, position) => ({
        ...(draft
          ? { new_food: foodPayload(draft) }
          : { food_item_id: item.id, food_version_id: item.current_version.id }),
        servings: servings.trim(),
        position,
      })),
    },
  };
}
