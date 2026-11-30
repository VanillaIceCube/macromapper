import {
  formatNutritionAmount,
  formatNutritionShare,
  formatWholeNutritionAmount,
} from './nutritionFormatting';

describe('nutrition formatting', () => {
  test('keeps invalid values unavailable and preserves fractional quantity labels', () => {
    expect(formatNutritionAmount(undefined)).toBe('—');
    expect(formatNutritionAmount('invalid')).toBe('—');
    expect(formatWholeNutritionAmount(Infinity)).toBe('—');
    expect(formatNutritionAmount('1.25')).toBe(
      (1.25).toLocaleString(undefined, { maximumFractionDigits: 2 }),
    );
    expect(formatWholeNutritionAmount('1.5')).toBe((2).toLocaleString());
  });
  test('preserves missing whole nutrition amounts as unavailable', () => {
    expect(formatWholeNutritionAmount(null)).toBe('—');
    expect(formatWholeNutritionAmount('')).toBe('—');
  });
});

test('reads trace shares consistently in the chart legend and its accessible name', () => {
  expect(formatNutritionShare(null)).toBe('—');
  expect(formatNutritionShare(0)).toBe('0%');
  expect(formatNutritionShare(0.25)).toBe('<1%');
  expect(formatNutritionShare(0.25, { spoken: true })).toBe('less than 1 percent');
  expect(formatNutritionShare(24.9, { spoken: true })).toBe('25 percent');
});
