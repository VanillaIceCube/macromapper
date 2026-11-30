import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../test-helpers/utils';
import { mealNutrientValues, NUTRIENT_FIELDS } from '../../domain/nutrition';
import MealNutritionSummary from './MealNutritionSummary';

test('shows the live meal totals and secondary nutrients with an optional per-food comparison', async () => {
  const user = userEvent.setup();
  const items = [
    {
      key: 'apple',
      name: 'Apple',
      servings: '1',
      nutrients: { calories: '95', protein: '0.5', carbohydrates: '25', fat: '0.3', fiber: '4' },
      components: [],
    },
  ];
  renderWithProviders(
    <MealNutritionSummary items={items} values={mealNutrientValues(items, NUTRIENT_FIELDS)} />,
  );
  const summary = within(screen.getByRole('region', { name: 'Meal macro breakdown' }));
  const balance = within(summary.getByRole('figure', { name: 'Macro Balance' }));
  expect(balance.getByRole('img')).toHaveAccessibleDescription('95 kcal');
  expect(balance.getByText('25 g')).toBeVisible();
  expect(
    within(summary.getByLabelText('Additional meal nutrients')).getByText('4 g'),
  ).toBeVisible();
  const toggle = summary.getByRole('button', { name: 'Calories by meal item' });
  expect(toggle).toHaveAttribute('aria-expanded', 'false');
  await user.click(toggle);
  expect(summary.getByRole('figure', { name: 'Calories by Meal Item' })).toBeVisible();
  expect(toggle).toHaveAttribute('aria-expanded', 'true');
});
