import { Box, Skeleton, Typography } from '@mui/material';
import { visuallyHidden } from '@mui/utils';
import { formatNutritionAmount } from '../../utils/nutritionFormatting';
import { NUTRIENT_FIELDS } from './nutritionPresentation';

const summaryNutrients = ['fiber', 'sodium', 'sugar', 'cholesterol'].map((key) =>
  NUTRIENT_FIELDS.find((field) => field.key === key),
);

const foodNutrients = summaryNutrients.filter(({ key }) => key !== 'sodium');
const summaryLayout = {
  gridTemplateColumns: { xs: 'minmax(0, 0.9fr) minmax(0, 1.1fr)', sm: 'repeat(2, minmax(0, 1fr))' },
  mt: { xs: 1, sm: 2 },
  pt: { xs: 1, sm: 1.5 },
  gap: { xs: '4px 12px', sm: '5px 18px' },
  '@container (min-width: 620px)': {
    gridTemplateColumns: 'repeat(4, minmax(0, 1fr))',
    gap: 0,
    '& > div': { justifyContent: 'flex-start' },
    '& > div + div': {
      borderInlineStart: '1px solid var(--atlas-border)',
      paddingInlineStart: '10px',
    },
    '& > div:not(:last-child)': { paddingInlineEnd: '10px' },
  },
};
const foodLayout = {
  gridTemplateColumns: 'repeat(3, minmax(0, 1fr))',
  gap: '4px 12px',
  mt: 1,
  pt: 0.75,
  '& > div': { justifyContent: 'flex-start', gap: '0 4px' },
  '@container (max-width: 360px)': {
    gridTemplateColumns: 'repeat(3, minmax(min-content, 1fr))',
    columnGap: '8px',
    '& > div': { flexDirection: 'column' },
  },
};

export default function NutrientFooter({
  values,
  label,
  id,
  loading = false,
  variant = 'summary',
}) {
  const nutrients = variant === 'food' ? foodNutrients : summaryNutrients;
  return (
    <Box
      component="dl"
      id={id}
      aria-label={label}
      sx={{
        display: 'grid',
        m: 0,
        borderTop: '1px solid var(--atlas-border)',
        ...(variant === 'summary' ? summaryLayout : foodLayout),
        ...(variant === 'recipe' && {
          gridTemplateColumns: 'repeat(2, minmax(0, 1fr))',
          '@container (max-width: 360px)': { gridTemplateColumns: 'repeat(2, minmax(0, 1fr))' },
          '@container (max-width: 245px)': { '& > div': { flexDirection: 'column' } },
          '@container (min-width: 520px)': { gridTemplateColumns: 'repeat(4, minmax(0, 1fr))' },
        }),
      }}
    >
      {nutrients.map(({ key, label: name, unit }) => {
        const amount = formatNutritionAmount(values[key]);
        const unavailable = amount === '—';
        return (
          <Box
            key={key}
            sx={{
              minWidth: 0,
              display: 'flex',
              alignItems: 'baseline',
              justifyContent: { sm: 'space-between' },
              flexWrap: 'wrap',
              gap: { xs: 0.5, sm: 0.75 },
            }}
          >
            <Typography
              component="dt"
              variant="body2"
              sx={{
                fontSize: { xs: '0.8125rem', sm: '0.75rem' },
                color: { xs: 'var(--muted-text)', sm: 'var(--surface-text)' },
              }}
            >
              {name}
            </Typography>
            <Typography
              component="dd"
              variant="body2"
              className="numeric-data"
              sx={{
                m: 0,
                fontSize: unavailable ? '0.75rem' : '0.8125rem',
                fontWeight: unavailable ? 400 : { xs: 600, sm: 700 },
                color: unavailable ? 'var(--muted-text)' : 'var(--surface-text)',
                whiteSpace: 'nowrap',
              }}
            >
              {loading ? (
                <Skeleton width={32} />
              ) : unavailable ? (
                <>
                  <span aria-hidden="true">{amount}</span>
                  <Box component="span" sx={visuallyHidden}>
                    Unavailable
                  </Box>
                </>
              ) : (
                `${amount} ${unit}`
              )}
            </Typography>
          </Box>
        );
      })}
    </Box>
  );
}
