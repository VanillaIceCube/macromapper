import { formatNutritionAmount, formatNutritionShare } from '../../utils/nutritionFormatting';
import { MACRO_CALORIE_FIELDS } from './nutritionPresentation';
import './MacroLegend.css';

export default function MacroLegend({ values, percentages, showBars = false, renderGrams }) {
  return (
    <dl
      className={`macro-legend${showBars ? ' macro-legend-bars' : ''}${percentages ? '' : ' macro-legend-amounts'}`}
    >
      {MACRO_CALORIE_FIELDS.map(({ key, displayLabel, color }) => {
        const grams = formatNutritionAmount(values[key]);
        const percentage = percentages?.[key];
        return (
          <div
            key={key}
            style={{
              '--macro-color': color,
              '--macro-width': `${Math.min(100, Math.max(0, percentage ?? 0))}%`,
            }}
          >
            <dt>{displayLabel}</dt>
            <dd className="macro-grams numeric-data">
              {renderGrams ? renderGrams(key, displayLabel) : grams === '—' ? grams : `${grams} g`}
            </dd>
            {percentages && (
              <dd className="macro-share numeric-data">{formatNutritionShare(percentage)}</dd>
            )}
          </div>
        );
      })}
    </dl>
  );
}
