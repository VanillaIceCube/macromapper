import { formatNutritionAmount, formatNutritionShare } from '../../utils/nutritionFormatting';
import { MACRO_CALORIE_FIELDS } from './nutritionPresentation';
import styles from './MacroLegend.module.css';

export default function MacroLegend({ values, percentages, showBars = false, renderGrams }) {
  return (
    <dl
      className={[
        styles.macroLegend,
        showBars && styles.macroLegendBars,
        !percentages && styles.macroLegendAmounts,
      ]
        .filter(Boolean)
        .join(' ')}
      data-macro-legend-bars={showBars || undefined}
    >
      {MACRO_CALORIE_FIELDS.map(({ key, label, color }) => {
        const grams = formatNutritionAmount(values[key]);
        const quantity = grams === '—' ? grams : `${grams} g`;
        const percentage = percentages?.[key];
        return (
          <div
            key={key}
            style={{
              '--macro-color': color,
              '--macro-width': `${Math.min(100, Math.max(0, percentage ?? 0))}%`,
            }}
          >
            <dt>{label}</dt>
            <dd className={`${styles.macroGrams} numeric-data`}>
              {renderGrams?.(key, label) ?? quantity}
            </dd>
            {percentages && (
              <dd className={`${styles.macroShare} numeric-data`} data-macro-share>
                {formatNutritionShare(percentage)}
              </dd>
            )}
          </div>
        );
      })}
    </dl>
  );
}
