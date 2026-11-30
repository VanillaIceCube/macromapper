import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../test-helpers/utils';
import MealFoodRow from './MealFoodRow';

test('gives repeated foods independent disclosures and keeps portion controls independent', async () => {
  const user = userEvent.setup();
  const food = {
    calories: 60,
    protein: 0,
    carbohydrates: 12,
    percentage: 50,
    relativeBarWidth: 100,
  };
  const props = {
    name: 'Apple',
    food,
    mealTotals: { calories: 120, protein: 1, carbohydrates: 24 },
    portion: 'one apple',
  };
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
