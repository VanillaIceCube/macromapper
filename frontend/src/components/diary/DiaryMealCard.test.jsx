import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../test-helpers/utils';
import DiaryMealCard from './DiaryMealCard';

const meal = {
  id: 9,
  title: 'Morning oats',
  notes: 'Estimated from: breakfast at home',
  confidence_score: null,
  meal_items: [
    {
      id: 4,
      name: 'Rolled oats',
      servings: '1',
      serving_label: 'one bowl',
      nutrients: [{ key: 'calories', amount: '200' }],
    },
  ],
};

test('keeps recipe totals and sources in Details and opens only immediate ingredients', async () => {
  const user = userEvent.setup();
  const savedFood = (id, name, servings, calories, protein) => ({
    food_version_id: id,
    name: name,
    servings,
    serving_label: 'one serving',
    nutrients: [
      { key: 'calories', amount: calories },
      { key: 'protein', amount: protein },
    ],
    sources: [{ title: `${name} recipe sheet`, url: `https://example.com/recipes/${id}` }],
  });
  const wrap = {
    ...savedFood(1, 'Breakfast wrap', '2', 534, 28),
    ingredient_snapshot: [
      savedFood(2, 'Tortilla', '1', 140, 4),
      {
        ...savedFood(3, 'Filling', '0.5', 127, 9.7),
        ingredients: [savedFood(4, 'Egg', '2', 72, 6.3)],
      },
    ],
  };
  renderWithProviders(
    <DiaryMealCard
      meal={{ ...meal, meal_items: [wrap, savedFood(5, 'Side salad', '1', 50, 2)] }}
      mealNumber={1}
      nutrients={{ calories: 584, protein: 30 }}
    />,
  );
  await user.click(screen.getByRole('button', { name: 'Show details for Breakfast wrap' }));
  expect(screen.getByLabelText('Total meal calories')).toHaveTextContent('584 kcal');
  expect(screen.getByRole('link', { name: 'Breakfast wrap recipe sheet' })).toBeVisible();
  expect(screen.getByLabelText('Breakfast wrap macro quantities')).toHaveTextContent('28 g');
  expect(screen.queryByText('Tortilla')).not.toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: '2 ingredients in Breakfast wrap' }));
  expect(screen.getByLabelText('Total calories for Breakfast wrap')).toHaveTextContent('534 kcal');
  expect(screen.getByRole('heading', { name: 'Breakfast wrap' })).toHaveFocus();
  expect(screen.queryByLabelText('Breakfast wrap calories')).not.toBeInTheDocument();
  expect(screen.queryByText('2 ingredients')).not.toBeInTheDocument();
  expect(screen.queryByText('Side salad')).not.toBeInTheDocument();
  const ingredients = within(screen.getByRole('list', { name: 'Ingredients in Breakfast wrap' }));
  expect(ingredients.getByLabelText('Tortilla calories')).toHaveTextContent('280 kcal');
  expect(ingredients.getByLabelText('Filling calories')).toHaveTextContent('127 kcal');

  await user.click(ingredients.getByRole('button', { name: 'Show details for Filling' }));
  expect(screen.getByRole('link', { name: 'Filling recipe sheet' })).toHaveAttribute(
    'href',
    'https://example.com/recipes/3',
  );
  expect(
    screen.queryByRole('link', { name: 'Breakfast wrap recipe sheet' }),
  ).not.toBeInTheDocument();
  expect(screen.getByLabelText('Filling macro quantities')).toHaveTextContent('9.7 g');
  await user.click(ingredients.getByRole('button', { name: '1 ingredient in Filling' }));
  expect(screen.getByLabelText('Total calories for Filling')).toHaveTextContent('127 kcal');
  expect(screen.queryByText('Tortilla')).not.toBeInTheDocument();
  expect(screen.queryByLabelText('Filling calories')).not.toBeInTheDocument();
  expect(screen.queryByRole('link', { name: 'Filling recipe sheet' })).not.toBeInTheDocument();
  expect(screen.getByLabelText('Egg calories')).toHaveTextContent('144 kcal');
  const crumbs = within(screen.getByRole('navigation', { name: 'Recipe path' }));
  await user.click(crumbs.getByRole('button', { name: 'Breakfast wrap' }));
  expect(screen.getByText('Tortilla')).toBeVisible();
  expect(screen.queryByLabelText('Egg calories')).not.toBeInTheDocument();
  expect(screen.getByLabelText('Total calories for Breakfast wrap')).toHaveTextContent('534 kcal');
  await user.click(crumbs.getByRole('button', { name: 'Meal items' }));
  expect(screen.getByLabelText('Total meal calories')).toHaveTextContent('584 kcal');
  expect(screen.getByText('Side salad')).toBeVisible();
  expect(screen.queryByText('Tortilla')).not.toBeInTheDocument();
});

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
  const foods = within(card.getByRole('list', { name: 'Morning oats food breakdown' }));
  expect(foods.getByText('Rolled oats')).toBeVisible();
  expect(foods.getByText('one bowl')).toBeVisible();
  expect(foods.getByLabelText('Rolled oats calories')).toHaveTextContent('200 kcal');
  const footer = card.getByLabelText('Additional nutrients for Morning oats');
  expect(
    within(footer)
      .getAllByRole('definition')
      .map((value) => value.textContent),
  ).toEqual(['4.5 g', '12 mg', '2 g', '0 mg']);
  const chart = card.getByRole('figure', { name: 'Morning oats Macro Balance' });
  expect(chart.nextElementSibling).toBe(footer);

  const more = card.getByRole('button', { name: 'More actions for Morning oats' });
  expect(card.queryByRole('button', { name: /^Details for Morning oats/ })).not.toBeInTheDocument();
  expect(screen.queryByRole('menu')).not.toBeInTheDocument();
  await user.click(more);
  const menu = screen.getByRole('menu', { name: 'Actions for Morning oats' });
  await user.click(within(menu).getByRole('menuitem', { name: 'Edit meal' }));
  await waitFor(() => expect(onEdit).toHaveBeenCalledExactlyOnceWith(meal));
  await user.click(more);
  await user.click(screen.getByRole('menuitem', { name: 'Delete meal' }));
  await waitFor(() => expect(onDelete).toHaveBeenCalledExactlyOnceWith(meal));
});

test('the desktop chevron expands and collapses details for the current list', async () => {
  const user = userEvent.setup();
  const oats = meal.meal_items[0];
  const items = [
    { ...oats, ingredient_snapshot: [{ ...oats, name: 'Oat flakes' }] },
    { ...oats, id: 5, name: 'Milk' },
  ];
  renderWithProviders(
    <DiaryMealCard
      meal={{ ...meal, meal_items: items }}
      mealNumber={1}
      nutrients={{ calories: 400 }}
    />,
  );
  const all = screen.getByRole('button', { name: 'Expand all meal items for Morning oats' });
  const milk = screen.getByRole('button', { name: 'Show macro breakdown for Milk' });
  await user.click(milk);
  expect(all).toHaveAttribute('aria-expanded', 'false');
  await user.click(all);
  expect(screen.getByRole('button', { name: 'Hide details for Rolled oats' })).toBeVisible();
  expect(milk).toHaveAttribute('aria-expanded', 'true');
  expect(all).toHaveAccessibleName('Collapse all meal items for Morning oats');
  await user.click(all);
  expect(milk).toHaveAttribute('aria-expanded', 'false');
  await user.click(screen.getByRole('button', { name: '1 ingredient in Rolled oats' }));
  await user.click(all);
  const flakes = screen.getByRole('button', { name: 'Hide details for Oat flakes' });
  await user.click(flakes);
  expect(all).toHaveAttribute('aria-expanded', 'false');
});

test('omits the daily share when the saved meal has no calorie total', () => {
  renderWithProviders(
    <DiaryMealCard
      meal={{ ...meal, meal_items: [] }}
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

test.runIf(import.meta.env.MODE === 'phone')(
  'the phone meal card limits taps to each header button',
  () => {
    renderWithProviders(
      <DiaryMealCard compact meal={meal} mealNumber={1} nutrients={{ calories: 200 }} />,
    );
    const menu = screen.getByRole('button', { name: 'More actions for Morning oats' });
    const chevron = screen.getByRole('button', { name: /^Details for Morning oats/ });
    const buttonAt = (x, y) => document.elementFromPoint(x, y)?.closest('button');

    for (const button of [menu, chevron]) {
      const box = button.getBoundingClientRect();
      const icon = button.querySelector('svg').getBoundingClientRect();
      expect([box.width, box.height]).toEqual([24, 24]);
      expect(icon.left - box.left).toBeCloseTo(box.right - icon.right);
      expect(icon.top - box.top).toBeCloseTo(box.bottom - icon.bottom);
      expect(buttonAt(box.left + 1, box.top + box.height / 2)).toBe(button);
    }

    const left = menu.getBoundingClientRect();
    const right = chevron.getBoundingClientRect();
    expect(buttonAt((left.right + right.left) / 2, left.top + left.height / 2)).toBeNull();
    const title = screen.getByRole('heading', { name: meal.title }).getBoundingClientRect();
    expect(buttonAt(title.left + 4, title.top + title.height / 2)).toBeNull();
  },
);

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
        meal={{ ...meal, id: 10, title: 'Lunch' }}
        mealNumber={2}
        nutrients={{ calories: null }}
      />
    </>,
  );

  const [breakfast, lunch] = screen.getAllByRole('article').map((card) => within(card));
  const toggle = breakfast.getByRole('button', { name: /Morning oats.*200 kcal.*1 food/ });
  const panel = document.getElementById(toggle.getAttribute('aria-controls'));
  const split = 'protein 20 percent, carbs 44 percent, fat 36 percent';
  const chart = breakfast.getByRole('figure', { name: 'Morning oats Macro Balance' });
  const mini = within(chart);
  const arc = mini.getByRole('img', { name: `Morning oats Macro Balance: ${split}` });
  expect(arc).toHaveAccessibleDescription('200 kcal');
  expect(within(arc).getByText('200')).toBeVisible();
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
  expect(chart.nextElementSibling).toBe(footer);
  expect(footer.compareDocumentPosition(panel) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  expect(within(footer).getByText('4.5 g')).toBeVisible();
  expect(panel).toHaveAttribute('inert');
  expect(breakfast.queryByRole('list', { name: /food breakdown/ })).not.toBeInTheDocument();
  expect(toggle).toHaveAttribute('aria-expanded', 'false');
  expect(lunch.getByRole('img', { name: 'Lunch Macro Balance unavailable' })).toBeVisible();
  expect(lunch.getByRole('button', { name: /Lunch.*Calories unavailable/ })).toHaveAttribute(
    'aria-expanded',
    'false',
  );
  const more = breakfast.getByRole('button', { name: 'More actions for Morning oats' });
  expect(breakfast.getByText('Meal 01')).toBeVisible();
  expect(breakfast.getByRole('heading', { name: meal.title })).toBeVisible();
  expect(toggle).toHaveTextContent(/^$/);
  await user.tab();
  expect(more).toHaveFocus();
  await user.tab();
  expect(toggle).toHaveFocus();
  await user.keyboard('{Enter}');
  expect(toggle).toHaveAttribute('aria-expanded', 'true');
  expect(breakfast.getAllByRole('figure', { name: 'Morning oats Macro Balance' })).toHaveLength(1);
  expect(panel).toBeVisible();
  expect(panel).not.toHaveAttribute('inert');
  expect(arc).toBeVisible();
  expect(footer).toBeVisible();
  expect(chart.nextElementSibling).toBe(footer);
  expect(within(panel).getByRole('list', { name: 'Morning oats food breakdown' })).toBeVisible();
  expect(breakfast.getByText('breakfast at home')).toBeVisible();
  expect(lunch.queryByRole('list', { name: /food breakdown/ })).not.toBeInTheDocument();
  await user.keyboard('{Enter}');
  expect(toggle).toHaveAttribute('aria-expanded', 'false');
  expect(arc).toBeVisible();
  expect(panel).toHaveAttribute('inert');

  await user.tab({ shift: true });
  expect(more).toHaveFocus();
  await user.keyboard('{Enter}');
  expect(screen.getByRole('menuitem', { name: 'Edit meal' })).toHaveFocus();
  await user.keyboard('{Escape}');
  await waitFor(() => expect(screen.queryByRole('menu')).not.toBeInTheDocument());
  expect(more).toHaveFocus();
  await user.keyboard('{Enter}{ArrowDown}{Enter}');
  await waitFor(() => expect(onDelete).toHaveBeenCalledExactlyOnceWith(meal));
  expect(onEdit).not.toHaveBeenCalled();
  expect(toggle).toHaveAttribute('aria-expanded', 'false');
  await waitFor(() => expect(panel).toBeEmptyDOMElement());
  expect(footer).toBeVisible();
});

test('compares saved portions by calories and reveals the selected food’s stored nutrition and source', async () => {
  const user = userEvent.setup();
  const items = [
    {
      id: 1,
      name: 'Oats',
      servings: '2',
      serving_label: 'one scoop',
      nutrients: [
        { key: 'calories', amount: '300' },
        { key: 'protein', amount: '30' },
        { key: 'carbohydrates', amount: '40' },
      ],
    },
    {
      id: 2,
      name: 'Yogurt',
      producer: 'Dairy kitchen',
      holistic_provenance: 'official',
      confidence_score: '0',
      servings: '0.5',
      serving_label: 'one cup',
      nutrients: [
        { key: 'calories', amount: '150' },
        { key: 'protein', amount: '10' },
        { key: 'carbohydrates', amount: '10' },
        { key: 'fat', amount: 0 },
        { key: 'fiber', amount: '2' },
        { key: 'sugar', amount: '0' },
        { key: 'cholesterol', amount: '3.5' },
      ],
    },
  ];
  renderWithProviders(
    <DiaryMealCard
      meal={{ ...meal, meal_items: items }}
      mealNumber={1}
      nutrients={{ calories: 450, protein: 40, carbohydrates: 50, fat: 0 }}
    />,
  );
  const foods = within(screen.getByRole('list', { name: 'Morning oats food breakdown' }));
  const [oats, yogurt] = foods.getAllByRole('listitem').map((row) => within(row));
  expect(oats.getByRole('img').firstElementChild).toHaveStyle({ width: '100%' });
  expect(yogurt.getByRole('img').firstElementChild).toHaveStyle({ width: '50%' });
  expect(yogurt.getByText('0.5 × one cup')).toBeVisible();
  expect(yogurt.getByLabelText('Yogurt calories')).toHaveTextContent('150 kcal');
  expect(yogurt.getByLabelText('33% of meal calories')).toBeVisible();
  expect(yogurt.queryByText('Dairy kitchen')).not.toBeInTheDocument();
  const toggle = yogurt.getByRole('button', { name: 'Show macro breakdown for Yogurt' });
  act(() => toggle.focus());
  await user.keyboard(' ');
  expect(toggle).toHaveAttribute('aria-expanded', 'true');
  expect(oats.getByRole('button')).toHaveAttribute('aria-expanded', 'false');
  const details = within(yogurt.getByRole('group', { name: 'Yogurt share of meal macros' }));
  expect(details.getAllByText('10 g')).toHaveLength(2);
  expect(details.getByText('25%')).toBeVisible();
  expect(details.getByText('20%')).toBeVisible();
  expect(details.getByText('0 g')).toBeVisible();
  const extra = within(yogurt.getByLabelText('Additional food nutrients for Yogurt'));
  expect(extra.getByText('2 g')).toBeVisible();
  expect(extra.getByText('0 g')).toBeVisible();
  expect(extra.getByText('3.5 mg')).toBeVisible();
  const source = within(yogurt.getByLabelText('Yogurt source details'));
  expect(source.getByText('Official')).toBeVisible();
  expect(source.getByText('Dairy kitchen')).toBeVisible();
  expect(source.getByText('0%')).toBeVisible();
});
