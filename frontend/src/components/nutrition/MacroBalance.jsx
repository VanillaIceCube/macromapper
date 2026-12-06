import { Skeleton, Typography } from '@mui/material';
import { useId } from 'react';
import { formatNutritionShare, formatWholeNutritionAmount } from '../../utils/nutritionFormatting';
import MacroLegend from './MacroLegend';
import { macroCalorieSegments } from './nutritionPresentation';
import styles from './MacroBalance.module.css';
import legendStyles from './MacroLegend.module.css';

const arc = 'M 14 79 A 66 66 0 0 1 146 79';

function MacroArc({ segments, calories, label }) {
  const id = useId();
  const amount = formatWholeNutritionAmount(calories);
  const positive = segments.filter(({ percentage }) => percentage > 0);
  const split = segments
    .map(
      (segment) =>
        `${segment.label.toLowerCase()} ${formatNutritionShare(segment.percentage, { spoken: true })}`,
    )
    .join(', ');
  let end = 0;

  return (
    <div
      className={styles.macroArc}
      role="img"
      aria-label={split ? `${label}: ${split}` : `${label} unavailable`}
      aria-describedby={`${id}-amount ${id}-unit`}
    >
      <svg viewBox="0 0 160 88" aria-hidden="true" focusable="false">
        <path
          d={arc}
          fill="none"
          stroke="var(--atlas-border)"
          strokeWidth="12"
          strokeLinecap="round"
        />
        {positive.length > 0 && (
          <>
            <circle cx="14" cy="79" r="6" fill={positive[0].color} />
            <circle cx="146" cy="79" r="6" fill={positive.at(-1).color} />
          </>
        )}
        {positive.map(({ key, percentage, color }, index) => {
          const start = end;
          end += percentage;
          const gap = Math.min(0.6, percentage / 4);
          const lead = index === 0 ? 0 : gap;
          const trail = index === positive.length - 1 ? 0 : gap;
          return (
            <path
              key={key}
              className={styles.macroArcSegment}
              d={arc}
              fill="none"
              stroke={color}
              strokeWidth="12"
              pathLength="100"
              strokeDasharray={`${percentage - lead - trail} 101`}
              strokeDashoffset={-(start + lead)}
            />
          );
        })}
      </svg>
      <div className={`${styles.macroArcTotal} numeric-data`}>
        <strong id={`${id}-amount`}>{amount}</strong>
        <span id={`${id}-unit`}>kcal</span>
      </div>
    </div>
  );
}

export default function MacroBalance({
  values,
  loading = false,
  hideTitle = false,
  label = 'Macro Balance',
}) {
  const segments = macroCalorieSegments(values);
  const percentages = Object.fromEntries(segments.map(({ key, percentage }) => [key, percentage]));
  return (
    <figure className={styles.macroBalance} aria-label={label} aria-busy={loading}>
      {!hideTitle && (
        <Typography component="figcaption" variant="subtitle2" sx={{ fontWeight: 800, mb: 1 }}>
          Macro Balance
        </Typography>
      )}
      <div className={styles.macroBalanceBody}>
        {loading ? (
          <>
            <Skeleton variant="rounded" className={styles.macroArcSkeleton} />
            <div className={legendStyles.macroLegend}>
              {[0, 1, 2].map((row) => (
                <Skeleton key={row} height={18} />
              ))}
            </div>
          </>
        ) : (
          <>
            <MacroArc segments={segments} calories={values.calories} label={label} />
            <MacroLegend values={values} percentages={percentages} />
          </>
        )}
      </div>
    </figure>
  );
}
