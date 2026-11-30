import { formatNutritionAmount, formatNutritionShare } from '../../utils/nutritionFormatting';
import { MACRO_CALORIE_FIELDS } from './nutritionPresentation';
import './MacroLegend.css';

export default function MacroLegend({ values, percentages, showBars = false }) {
  return (
    <dl className={showBars ? 'macro-legend macro-legend-bars' : 'macro-legend'}>
      {MACRO_CALORIE_FIELDS.map(({ key, displayLabel, color }) => {
        const grams = formatNutritionAmount(values[key]);
        const percentage = percentages[key];
        return (
          <div
            key={key}
            style={{
              '--macro-color': color,
              '--macro-width': `${Math.min(100, Math.max(0, percentage ?? 0))}%`,
            }}
          >
            <dt>{displayLabel}</dt>
            <dd className="macro-grams numeric-data">{grams === '—' ? grams : `${grams} g`}</dd>
            <dd className="macro-share numeric-data">{formatNutritionShare(percentage)}</dd>
          </div>
        );
      })}
    </dl>
  );
}
