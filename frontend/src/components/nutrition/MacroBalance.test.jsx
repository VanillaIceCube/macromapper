import { screen, within } from '@testing-library/react';
import { renderWithProviders } from '../../test-helpers/utils';
import MacroBalance from './MacroBalance';

test('shows recorded energy and the calorie-weighted split of the known macros', () => {
  renderWithProviders(
    <MacroBalance values={{ calories: 460, protein: 25, carbohydrates: 50, fat: 11.111 }} />,
  );
  const figure = within(screen.getByRole('figure', { name: 'Macro Balance' }));
  const arc = figure.getByRole('img', {
    name: 'Macro Balance: protein 25 percent, carbs 50 percent, fat 25 percent',
  });
  expect(arc).toHaveAccessibleDescription('460 kcal');
  const segments = arc.querySelectorAll('path[pathLength]');
  expect(segments).toHaveLength(3);
  expect(segments[0]).toHaveAttribute('stroke-dashoffset', '0');
  expect(figure.getByText('11.11 g')).toBeVisible();
});

test('draws a full single-color arc for one known positive macro', () => {
  renderWithProviders(
    <MacroBalance
      hideTitle
      label="Dinner Macro Balance"
      values={{ calories: 90, carbohydrates: '0', fat: 10 }}
    />,
  );
  const figure = within(screen.getByRole('figure', { name: 'Dinner Macro Balance' }));
  const arc = figure.getByRole('img', {
    name: 'Dinner Macro Balance: carbs 0 percent, fat 100 percent',
  });
  expect(arc.querySelector('path[pathLength]')).toHaveAttribute('stroke-dasharray', '100 101');
  for (const cap of arc.querySelectorAll('circle'))
    expect(cap).toHaveAttribute('fill', 'var(--fat-color)');
  expect(figure.getByText('0 g')).toBeVisible();
  expect(figure.queryByText('Macro Balance')).not.toBeInTheDocument();
});

test('shows a neutral arc when energy is recorded without a measurable macro mix', () => {
  renderWithProviders(
    <MacroBalance values={{ calories: 0, protein: '', carbohydrates: null, fat: 0 }} />,
  );
  const arc = screen.getByRole('img', { name: 'Macro Balance unavailable' });
  expect(arc).toHaveAccessibleDescription('0 kcal');
  expect(arc.querySelectorAll('path')).toHaveLength(1);
  expect(arc.querySelector('circle')).toBeNull();
  expect(screen.getByText('0 g')).toBeVisible();
});

test('keeps the loading placeholder separate from an empty day', () => {
  renderWithProviders(<MacroBalance values={{}} loading />);
  expect(screen.getByRole('figure')).toHaveAttribute('aria-busy', 'true');
  expect(screen.queryByRole('img')).not.toBeInTheDocument();
});
