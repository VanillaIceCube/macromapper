import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../test-helpers/utils';
import DiaryMealCard from './DiaryMealCard';

const meal = {
  id: 9,
  name: 'Morning oats',
  notes: 'Estimated from: breakfast at home',
  confidence_score: null,
  items: [
    {
      id: 4,
      food_name: 'Rolled oats',
      servings: '1',
      serving_label: 'one bowl',
      nutrients: [{ key: 'calories', amount: '200' }],
    },
  ],
};

test('shows a saved meal’s context and invokes edit and delete for that meal', async () => {
  const user = userEvent.setup();
  const onEdit = vi.fn();
  const onDelete = vi.fn();
  renderWithProviders(
    <DiaryMealCard
      meal={meal}
      mealNumber={2}
      nutrients={{ calories: 200, fiber: 4.5, sodium: 12, sugar: 2, cholesterol: 0 }}
      dailyCalories={800}
      onEdit={onEdit}
      onDelete={onDelete}
    />,
  );

  const card = within(screen.getByRole('article'));
  expect(card.getByRole('heading', { name: 'Morning oats' })).toBeVisible();
  expect(card.getByText('Meal 02')).toBeVisible();
  expect(card.getByText('25% of daily calories')).toBeVisible();
  expect(card.getByText('breakfast at home')).toBeVisible();
  const foods = within(card.getByRole('table', { name: 'Morning oats food breakdown' }));
  expect(foods.getByText('1 × Rolled oats')).toBeVisible();
  expect(foods.getByText('200 kcal')).toBeVisible();
  const footer = card.getByLabelText('Additional nutrients for Morning oats');
  expect(
    within(footer)
      .getAllByRole('definition')
      .map((value) => value.textContent),
  ).toEqual(['4.5 g', '12 mg', '2 g', '0 mg']);
  const chart = card.getByRole('figure', { name: 'Morning oats Macro Balance' });
  expect(chart.nextElementSibling).toBe(footer);

  await user.click(card.getByRole('button', { name: 'edit Morning oats' }));
  await user.click(card.getByRole('button', { name: 'delete Morning oats' }));
  expect(onEdit).toHaveBeenCalledExactlyOnceWith(meal);
  expect(onDelete).toHaveBeenCalledExactlyOnceWith(meal);
});

test('omits the daily share when the saved meal has no calorie total', () => {
  renderWithProviders(
    <DiaryMealCard
      meal={{ ...meal, items: [] }}
      mealNumber={1}
      nutrients={{ calories: null }}
      dailyCalories={800}
      onEdit={vi.fn()}
      onDelete={vi.fn()}
    />,
  );

  expect(screen.getByText('0 foods')).toBeVisible();
  expect(screen.queryByText(/of daily calories/)).not.toBeInTheDocument();
});

test('opens just the selected meal on a phone and keeps its details reachable by keyboard', async () => {
  const user = userEvent.setup();
  const onEdit = vi.fn();
  const onDelete = vi.fn();
  renderWithProviders(
    <>
      <DiaryMealCard
        compact
        meal={meal}
        mealNumber={1}
        nutrients={{ calories: 200, protein: 10, carbohydrates: 22, fat: 8, fiber: 4.5 }}
        onEdit={onEdit}
        onDelete={onDelete}
      />
      <DiaryMealCard
        compact
        meal={{ ...meal, id: 10, name: 'Lunch' }}
        mealNumber={2}
        nutrients={{ calories: null }}
      />
    </>,
  );

  const [breakfast, lunch] = screen.getAllByRole('article').map((card) => within(card));
  const toggle = breakfast.getByRole('button', { name: /Morning oats.*200 kcal.*1 food/ });
  const panel = document.getElementById(toggle.getAttribute('aria-controls'));
  const split = 'protein 20 percent, carbs 44 percent, fat 36 percent';
  const mini = within(breakfast.getByRole('figure', { name: 'Morning oats Macro Balance' }));
  const ring = mini.getByRole('img', { name: `Morning oats Macro Balance: ${split}` });
  expect(ring).toHaveAccessibleDescription('200 kcal');
  expect(within(ring).getByText('200')).toBeVisible();
  for (const [label, grams, share] of [
    ['Protein', '10 g', '20%'],
    ['Carbs', '22 g', '44%'],
    ['Fat', '8 g', '36%'],
  ]) {
    const row = within(mini.getByText(label).parentElement);
    expect(row.getByText(grams)).toBeVisible();
    expect(row.getByText(share)).toBeVisible();
  }
  const footer = breakfast.getByLabelText('Additional nutrients for Morning oats');
  expect(within(footer).getByText('4.5 g')).toBeVisible();
  expect(panel).toHaveAttribute('inert');
  expect(breakfast.queryByRole('table')).not.toBeInTheDocument();
  expect(toggle).toHaveAttribute('aria-expanded', 'false');
  expect(lunch.getByRole('img', { name: 'Lunch Macro Balance unavailable' })).toBeVisible();
  expect(lunch.getByRole('button', { name: /Lunch.*Calories unavailable/ })).toHaveAttribute(
    'aria-expanded',
    'false',
  );
  await user.tab();
  expect(toggle).toHaveFocus();
  await user.keyboard('{Enter}');
  expect(toggle).toHaveAttribute('aria-expanded', 'true');
  expect(breakfast.getAllByRole('figure', { name: 'Morning oats Macro Balance' })).toHaveLength(1);
  expect(panel).toBeVisible();
  expect(panel).not.toHaveAttribute('inert');
  expect(ring).toBeVisible();
  expect(footer).toBeVisible();
  expect(breakfast.getByRole('table', { name: 'Morning oats food breakdown' })).toBeVisible();
  expect(breakfast.getByText('breakfast at home')).toBeVisible();
  expect(lunch.queryByRole('table')).not.toBeInTheDocument();
  await user.tab();
  await user.keyboard('{Enter}');
  expect(onEdit).toHaveBeenCalledExactlyOnceWith(meal);
  await user.tab();
  await user.keyboard('{Enter}');
  expect(onDelete).toHaveBeenCalledExactlyOnceWith(meal);
  await user.click(toggle);
  expect(toggle).toHaveAttribute('aria-expanded', 'false');
  expect(
    breakfast.getByRole('img', { name: `Morning oats Macro Balance: ${split}` }),
  ).toBeVisible();
  expect(panel).toHaveAttribute('inert');
  expect(breakfast.queryByRole('button', { name: 'edit Morning oats' })).not.toBeInTheDocument();
  await waitFor(() => expect(panel).toBeEmptyDOMElement());
  expect(footer).toBeVisible();
});
