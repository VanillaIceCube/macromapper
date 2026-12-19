import { itemNutrientTotal, servingsValue } from '../nutrition/calculations';
import {
  portionOptions,
  roundedNumberString,
  selectedPortion,
  servingAmountValue,
  standardPortionLabels,
} from './portions';

const adjusted = (item) => ({
  ...item,
  holistic_provenance: 'user_modified_estimate',
  source_kind: 'user_modified_estimate',
  confidence_score: null,
  nutrient_provenance: {
    ...item.nutrient_provenance,
    status: 'user_modified_estimate',
    nutrients: {},
    confidence: { model: null, evidence: null, combined: null },
  },
});

function updateMealItemTree(items, key, update, affectsNutrition = true) {
  return items.map((item) => {
    if (item.key === key) return update(item);
    const ingredients = updateMealItemTree(item.ingredients || [], key, update, affectsNutrition);
    const changed = ingredients.some((child, index) => child !== item.ingredients[index]);
    const nutritionChanged =
      typeof affectsNutrition === 'function'
        ? ingredients.some((child, index) => affectsNutrition(item.ingredients[index], child))
        : affectsNutrition;
    return changed
      ? nutritionChanged
        ? adjusted({ ...item, ingredients })
        : { ...item, ingredients }
      : item;
  });
}

export function removeMealItemFromTree(items, key) {
  return items
    .filter((item) => item.key !== key)
    .map((item) => {
      const ingredients = removeMealItemFromTree(item.ingredients || [], key);
      const changed =
        ingredients.length !== (item.ingredients || []).length ||
        ingredients.some((child, index) => child !== item.ingredients[index]);
      return changed ? adjusted({ ...item, ingredients }) : item;
    });
}

// Removal changes only one branch. Restore the original evidence on untouched
// nodes, and keep any portion or nutrition edits made since the removal.
export function undoMealItemRemoval(items, before, after) {
  if (items === after) return before;
  const index = before.findIndex((item, i) => item !== after[i]);
  if (index === -1) return items;
  const original = before[index];
  if (before.length !== after.length) {
    if (items.some((item) => item.key === original.key)) return items;
    return [...items.slice(0, index), original, ...items.slice(index)];
  }
  return items.map((item) => {
    if (item.key !== original.key) return item;
    if (item === after[index]) return original;
    const removalEvidenceUnchanged = item.nutrient_provenance === after[index].nutrient_provenance;
    return {
      ...item,
      ...(removalEvidenceUnchanged && {
        holistic_provenance: original.holistic_provenance,
        source_kind: original.source_kind,
        confidence_score: original.confidence_score,
        nutrient_provenance: original.nutrient_provenance,
      }),
      ingredients: undoMealItemRemoval(
        item.ingredients,
        original.ingredients,
        after[index].ingredients,
      ),
    };
  });
}

export function changeMealItemServings(items, key, amount, item) {
  const activePortion = selectedPortion(item);
  const multiplier = Number(activePortion?.serving_multiplier);
  const rawNumeric = Number(amount);
  const numericAmount = Number.isFinite(rawNumeric) && rawNumeric < 0 ? 0 : rawNumeric;
  const clampedAmount = Number.isFinite(rawNumeric) && rawNumeric < 0 ? '0' : amount;

  const servings =
    clampedAmount === '' || !Number.isFinite(numericAmount) || !Number.isFinite(multiplier)
      ? clampedAmount
      : typeof amount === 'string' && (multiplier === 1 || Math.abs(multiplier - 1) < 1e-9)
        ? clampedAmount
        : roundedNumberString(numericAmount * (multiplier > 0 ? multiplier : 1));

  return updateMealItemTree(items, key, (currentItem) => ({
    ...currentItem,
    servings,
    portion_key: activePortion?.key || 'base',
  }));
}

export const changeMealItemPortion = (items, key, portionKey) =>
  updateMealItemTree(
    items,
    key,
    (item) => {
      const nextPortion = portionOptions(item).find((option) => option.key === portionKey);
      if (!nextPortion) return item;
      const currentPortion = selectedPortion(item);
      const changesSize =
        (currentPortion.key.startsWith('size:') ||
          (currentPortion.key === 'base' && !standardPortionLabels[item.serving_unit])) &&
        portionKey.startsWith('size:');
      const count = servingAmountValue(item);
      const multiplier = Number(nextPortion.serving_multiplier);
      return {
        ...item,
        portion_key: portionKey,
        ...(changesSize &&
        count !== '' &&
        Number.isFinite(Number(count)) &&
        Number.isFinite(multiplier) &&
        multiplier > 0
          ? { servings: roundedNumberString(Number(count) * multiplier) }
          : {}),
      };
    },
    (before, after) =>
      Number(before.servings) !== Number(after.servings) ||
      before.nutrient_provenance !== after.nutrient_provenance,
  );

const zeroNutrients = (item) => ({
  ...item,
  nutrients: Object.fromEntries(
    Object.entries(item.nutrients || {}).map(([key, value]) => [
      key,
      value === null || value === undefined || value === '' ? value : '0',
    ]),
  ),
  ingredients: (item.ingredients || []).map(zeroNutrients),
});

export const changeMealItemNutrient = (items, key, nutrient, totalValue) =>
  updateMealItemTree(items, key, (item) => {
    const rawNumeric = Number(totalValue);
    const numeric = Number.isFinite(rawNumeric) && rawNumeric < 0 ? 0 : rawNumeric;
    const clampedTotalValue = Number.isFinite(rawNumeric) && rawNumeric < 0 ? '0' : totalValue;

    if (item.ingredients?.length) {
      // Once edited, a composite uses its ingredient totals. An official parent
      // can differ from inferred ingredients, so scale against those ingredients.
      const currentCalories =
        item.ingredients.reduce(
          (total, ingredient) => total + (itemNutrientTotal(ingredient, 'calories') || 0),
          0,
        ) * servingsValue(item);
      if (
        nutrient !== 'calories' ||
        clampedTotalValue === '' ||
        !Number.isFinite(numeric) ||
        numeric < 0 ||
        !currentCalories
      ) {
        return item;
      }
      const scale = numeric / currentCalories;
      return adjusted({
        ...item,
        ingredients: item.ingredients.map((ingredient) => ({
          ...(scale === 0 ? zeroNutrients(ingredient) : ingredient),
          servings:
            scale === 0
              ? ingredient.servings
              : roundedNumberString(servingsValue(ingredient) * scale),
        })),
      });
    }
    const servings = servingsValue(item);
    const perServingValue =
      clampedTotalValue === '' || !Number.isFinite(numeric) || !servings
        ? clampedTotalValue
        : String(numeric / servings);
    return adjusted({
      ...item,
      nutrients: { ...item.nutrients, [nutrient]: perServingValue },
    });
  });

export function changeMealPortionValue(items, { item, field, value }) {
  if (field === 'servings') return changeMealItemServings(items, item.key, value, item);
  return changeMealItemNutrient(items, item.key, field, value);
}
