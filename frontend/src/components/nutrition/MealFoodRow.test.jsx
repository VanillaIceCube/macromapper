import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../test-helpers/utils';
import MealFoodRow from './MealFoodRow';

const props = {
  name: 'Apple',
  food: {
    calories: 60,
    protein: 0,
    carbohydrates: 12,
    fiber: 2,
    percentage: 50,
    relativeBarWidth: 100,
  },
  mealTotals: { calories: 120, protein: 1, carbohydrates: 24 },
  portion: 'one apple',
};

test('gives repeated foods independent disclosures and keeps portion controls independent', async () => {
  const user = userEvent.setup();
  const changePortion = vi.fn();
  renderWithProviders(
    <>
      <MealFoodRow {...props} controls={<button onClick={changePortion}>Change portion</button>} />
      <MealFoodRow {...props} />
    </>,
  );
  const [editor, saved] = screen.getAllByRole('button', { name: 'Show macro breakdown for Apple' });
  expect(editor.getAttribute('aria-controls')).not.toBe(saved.getAttribute('aria-controls'));
  await user.click(screen.getByRole('button', { name: 'Change portion' }));
  expect(changePortion).toHaveBeenCalledOnce();
  expect(editor).toHaveAttribute('aria-expanded', 'false');
  saved.focus();
  await user.keyboard('{Enter}');
  expect(editor).toHaveAttribute('aria-expanded', 'false');
  const panel = document.getElementById(saved.getAttribute('aria-controls'));
  const [protein, carbs, fat] = within(panel)
    .getAllByRole('term')
    .map((term) => within(term.parentElement));
  expect(protein.getByText('0 g')).toBeVisible();
  expect(carbs.getByText('50%')).toBeVisible();
  expect(fat.getAllByText('—')).toHaveLength(2);
});

test('keeps saved and editable food details visible on desktop', async () => {
  vi.stubGlobal('matchMedia', (query) =>
    Object.assign(new EventTarget(), { media: query, matches: query.includes('min-width:900px') }),
  );
  const user = userEvent.setup();
  const changePortion = vi.fn();
  renderWithProviders(
    <>
      <MealFoodRow {...props} controls={<button onClick={changePortion}>Change portion</button>} />
      <MealFoodRow {...props}>
        <span>Apple orchard</span>
      </MealFoodRow>
    </>,
  );

  expect(screen.getAllByRole('button')).toEqual([
    screen.getByRole('button', { name: 'Change portion' }),
  ]);
  for (const group of screen.getAllByRole('group', { name: 'Apple share of meal macros' })) {
    expect(group).toBeVisible();
  }
  expect(screen.getAllByLabelText('Additional food nutrients for Apple')).toHaveLength(2);
  expect(screen.getByText('Apple orchard')).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'Change portion' }));
  expect(changePortion).toHaveBeenCalledOnce();
  await user.click(screen.getAllByText('Apple')[0]);
  for (const amount of screen.getAllByText('2 g')) expect(amount).toBeVisible();
});
