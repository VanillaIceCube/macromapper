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
      <MealFoodRow
        {...props}
        renderControls={() => <button onClick={changePortion}>Change portion</button>}
      />
      <MealFoodRow {...props} />
    </>,
  );
  const [editor, saved] = screen.getAllByRole('button', { name: 'Show macro breakdown for Apple' });
  expect(editor).toHaveAccessibleDescription('60 kcal');
  expect(saved).toHaveAccessibleDescription(/one apple.*60 kcal/);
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

test('expands and collapses saved and editable food details independently on desktop', async () => {
  vi.stubGlobal('matchMedia', (query) =>
    Object.assign(new EventTarget(), { media: query, matches: query.includes('min-width:900px') }),
  );
  const user = userEvent.setup();
  const changePortion = vi.fn();
  renderWithProviders(
    <>
      <MealFoodRow
        {...props}
        recipe
        renderControls={() => <button onClick={changePortion}>Change portion</button>}
      />
      <MealFoodRow {...props}>
        <span>Apple orchard</span>
      </MealFoodRow>
    </>,
  );

  const saved = screen.getByRole('button', { name: 'Show macro breakdown for Apple' });
  const editor = screen.getByRole('button', { name: 'Show details for Apple' });
  expect(saved).toHaveAttribute('aria-expanded', 'false');
  expect(editor).toHaveAttribute('aria-expanded', 'false');
  expect(screen.queryByText('Apple orchard')).not.toBeInTheDocument();
  expect(screen.getByLabelText('Apple calories')).toBeVisible();
  expect(screen.getByRole('button', { name: 'Details for Apple' })).toHaveAttribute(
    'aria-controls',
    editor.getAttribute('aria-controls'),
  );

  saved.focus();
  await user.keyboard('{Enter}');
  expect(screen.getByText('Apple orchard')).toBeVisible();
  expect(editor).toHaveAttribute('aria-expanded', 'false');
  await user.keyboard(' ');
  expect(saved).toHaveAttribute('aria-expanded', 'false');
  expect(document.getElementById(saved.getAttribute('aria-controls'))).toHaveAttribute('inert');

  await user.click(editor);
  expect(screen.getByRole('group', { name: 'Apple macro quantities' })).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'Change portion' }));
  expect(changePortion).toHaveBeenCalledOnce();
  expect(editor).toHaveAttribute('aria-expanded', 'true');
  await user.click(editor);
  expect(editor).toHaveAttribute('aria-expanded', 'false');
});
