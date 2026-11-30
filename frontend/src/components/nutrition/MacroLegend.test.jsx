import { screen, within } from '@testing-library/react';
import { renderWithProviders } from '../../test-helpers/utils';
import MacroLegend from './MacroLegend';

test('keeps gram amounts and shares distinct for a trace amount, a measured zero and an unknown', () => {
  renderWithProviders(
    <MacroLegend
      values={{ protein: 0.01, carbohydrates: 0 }}
      percentages={{ protein: 0.4, carbohydrates: 0 }}
      showBars
    />,
  );
  const [protein, carbs, fat] = screen
    .getAllByRole('term')
    .map((term) => within(term.parentElement));
  expect(protein.getByText('0.01 g')).toBeVisible();
  expect(protein.getByText('<1%')).toBeVisible();
  expect(carbs.getByText('0 g')).toBeVisible();
  expect(carbs.getByText('0%')).toBeVisible();
  expect(fat.getAllByText('—')).toHaveLength(2);
});
