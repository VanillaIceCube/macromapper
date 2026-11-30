import { screen, within } from '@testing-library/react';
import { renderWithProviders } from '../../test-helpers/utils';
import DiaryNutrientFooter from './DiaryNutrientFooter';

test('pairs the four nutrients with their units and distinguishes zero from missing amounts', () => {
  renderWithProviders(
    <DiaryNutrientFooter
      label="Additional nutrients for lunch"
      values={{ fiber: '4.50', sodium: 85, sugar: null, cholesterol: 0 }}
    />,
  );

  const footer = within(screen.getByLabelText('Additional nutrients for lunch'));
  expect(footer.getAllByRole('term').map((term) => term.textContent)).toEqual([
    'Fiber',
    'Sodium',
    'Sugar',
    'Cholesterol',
  ]);
  const [fiber, sodium, sugar, cholesterol] = footer.getAllByRole('definition');
  expect(fiber).toHaveTextContent('4.5 g');
  expect(sodium).toHaveTextContent('85 mg');
  expect(within(sugar).getByText('—')).toHaveAttribute('aria-hidden', 'true');
  expect(within(sugar).getByText('Unavailable')).toBeInTheDocument();
  expect(cholesterol).toHaveTextContent('0 mg');
});

test('waits for saved totals before announcing nutrient values', () => {
  renderWithProviders(<DiaryNutrientFooter label="Daily totals" values={{}} loading />);
  const footer = within(screen.getByLabelText('Daily totals'));
  expect(footer.getAllByRole('definition')).toHaveLength(4);
  expect(footer.queryByText('Unavailable')).not.toBeInTheDocument();
});
