import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../test-helpers/utils';
import MealFoodRow from './MealFoodRow';
import MealItemsSection from './MealItemsSection';

test('groups each meal’s contents under its heading and keeps the divider decorative', () => {
  renderWithProviders(
    <>
      <MealItemsSection>No meal items yet</MealItemsSection>
      <MealItemsSection label="Meal items for Breakfast">
        <ul>
          <li>Rolled oats</li>
        </ul>
      </MealItemsSection>
    </>,
  );

  const draft = screen.getByRole('region', { name: 'Meal Items' });
  expect(draft).toHaveTextContent('No meal items yet');
  expect(within(draft).queryByRole('img')).not.toBeInTheDocument();
  expect(within(draft).queryByRole('navigation')).not.toBeInTheDocument();
  const breakfast = within(screen.getByRole('region', { name: 'Meal items for Breakfast' }));
  expect(breakfast.getByRole('heading', { level: 4, name: 'Meal items' })).toBeVisible();
  expect(breakfast.getByRole('listitem')).toHaveTextContent('Rolled oats');
  expect(breakfast.queryByRole('separator')).not.toBeInTheDocument();
});

test.each([
  [720, 235],
  [419.25, 0],
  [419.25, null],
  [0, 0],
  [null, null],
])('switches from the meal total (%s) to the active recipe calories (%s)', async (meal, recipe) => {
  const user = userEvent.setup();
  const parfait = {
    key: 'parfait',
    name: 'Blueberry yogurt parfait',
    servings: '1',
    components: [{ key: 'yogurt', name: 'Yogurt', servings: '1', nutrients: { calories: recipe } }],
  };
  renderWithProviders(
    <MealItemsSection
      items={[parfait]}
      mealCalories={meal}
      renderFood={({ item }, { ingredientLink }) => (
        <>
          {item.name}
          {ingredientLink}
        </>
      )}
    />,
  );
  const total = screen.getByLabelText('Total meal calories');
  expect(total.textContent).toBe(`${meal ?? '—'} kcal`);
  await user.click(
    screen.getByRole('button', { name: '1 ingredient in Blueberry yogurt parfait' }),
  );
  expect(screen.getByLabelText('Total calories for Blueberry yogurt parfait')).toBe(total);
  expect(total.textContent).toBe(`${recipe ?? '—'} kcal`);
  await user.click(screen.getByRole('button', { name: 'Meal items' }));
  expect(screen.getByLabelText('Total meal calories').textContent).toBe(`${meal ?? '—'} kcal`);
  expect(screen.queryByRole('img')).not.toBeInTheDocument();
});

test('grows the recipe path from the same Meal items heading through all five food levels', async () => {
  const user = userEvent.setup();
  const recipes = [
    ['Bento', 200],
    ['Wrap', 100],
    ['Filling', 50],
    ['Salsa', 25],
  ];
  const root = recipes.reduceRight(
    (child, [name]) => ({ key: name, name, servings: '2', components: [child] }),
    { key: 'tomato', name: 'Tomato', servings: '1', nutrients: { calories: 12.5 } },
  );
  const side = { key: 'side', name: 'Side salad', servings: '1', nutrients: { calories: 219.25 } };
  renderWithProviders(
    <MealItemsSection
      items={[root, side]}
      mealCalories={419.25}
      renderFood={(food, view) => (
        <MealFoodRow
          name={food.item.name}
          food={food}
          mealTotals={{}}
          portion="one serving"
          {...view}
        />
      )}
    />,
  );
  const heading = screen.getByRole('heading', { level: 4, name: 'Meal items' });
  const total = screen.getByLabelText('Total meal calories');
  const nav = screen.getByRole('navigation', { name: 'Recipe path' });
  const path = within(nav);
  const header = within(heading.closest('header'));
  expect(path.getByRole('heading', { name: 'Meal items' })).toHaveAttribute('aria-current', 'page');
  expect(path.queryByRole('button')).not.toBeInTheDocument();
  for (const [name, calories] of recipes) {
    await user.click(screen.getByRole('button', { name: `1 ingredient in ${name}` }));
    expect(screen.getByRole('heading', { level: 4, name: 'Meal items' })).toBe(heading);
    expect(screen.getByLabelText(`Total calories for ${name}`)).toBe(total);
    expect(total.textContent).toBe(`${calories} kcal`);
    expect(within(heading).getByRole('button', { name: 'Meal items' })).toBeVisible();
    expect(header.queryByRole('img')).not.toBeInTheDocument();
    const ingredients = within(screen.getByRole('list', { name: `Ingredients in ${name}` }));
    expect(ingredients.getByRole('img', { name: /macro calorie stack/ })).toBeVisible();
  }
  expect(path.getByRole('heading', { name: 'Salsa' })).toHaveFocus();
  expect(screen.getByRole('list', { name: 'Ingredients in Salsa' })).toHaveTextContent('Tomato');
  expect(screen.queryByText('Recipe total')).not.toBeInTheDocument();
  expect(screen.queryByText('1 ingredient')).not.toBeInTheDocument();
  const history = path.getByRole('button', { name: 'Earlier recipes' });
  await user.click(history);
  const menu = screen.getByRole('menu', { name: 'Earlier recipes' });
  expect(history).toHaveAttribute('aria-controls', menu.id);
  expect(
    within(menu)
      .getAllByRole('menuitem')
      .map((element) => element.textContent),
  ).toEqual(['Bento', 'Wrap', 'Filling']);
  await user.keyboard('{Escape}');
  expect(history).toHaveFocus();
  await user.keyboard('{Enter}{ArrowDown}{Enter}');
  expect(await screen.findByLabelText('Total calories for Wrap')).toHaveTextContent('100 kcal');
  expect(path.getByRole('heading', { name: 'Wrap' })).toHaveFocus();
  expect(screen.getByRole('list', { name: 'Ingredients in Wrap' })).toHaveTextContent('Filling');
  expect(screen.queryByText('Tomato')).not.toBeInTheDocument();
  await user.click(path.getByRole('button', { name: 'Meal items' }));
  expect(screen.getByLabelText('Total meal calories')).toHaveTextContent('419.25 kcal');
  expect(heading).toHaveFocus();
  expect(screen.getByRole('list', { name: 'Foods in this meal' })).toHaveTextContent('Bento');
});
