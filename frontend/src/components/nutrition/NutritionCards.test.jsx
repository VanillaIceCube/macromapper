import { screen, within } from '@testing-library/react';
import { NutritionCards } from './NutritionCards';
import { renderWithProviders } from '../../test-helpers/utils';

describe('NutritionCards', () => {
  test('distinguishes known zero from unavailable values in read-only cards', () => {
    renderWithProviders(
      <NutritionCards
        ariaLabel="Apple catalog nutrition"
        values={{ calories: 0, protein: 12.5, carbohydrates: null, fat: '' }}
      />,
    );

    const cards = within(screen.getByLabelText('Apple catalog nutrition'));
    expect(cards.getByText('0')).toBeVisible();
    expect(cards.getByText('12.5')).toBeVisible();
    expect(cards.getAllByText('—')).toHaveLength(2);
    expect(cards.getByText('kcal')).toBeVisible();
    expect(cards.getAllByText('g')).toHaveLength(3);
    expect(cards.queryByRole('spinbutton')).not.toBeInTheDocument();
  });
});
