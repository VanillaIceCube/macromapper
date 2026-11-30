import { Box, Skeleton, Typography } from '@mui/material';
import { visuallyHidden } from '@mui/utils';
import { formatNutritionAmount } from '../../utils/nutritionFormatting';
import { NUTRIENT_FIELDS } from '../nutrition/nutritionPresentation';

const nutrients = ['fiber', 'sodium', 'sugar', 'cholesterol'].map((key) =>
  NUTRIENT_FIELDS.find((field) => field.key === key),
);

export default function DiaryNutrientFooter({ values, label, id, loading = false }) {
  return (
    <Box
      component="dl"
      id={id}
      aria-label={label}
      sx={{
        display: 'grid',
        gridTemplateColumns: {
          xs: 'minmax(0, 0.9fr) minmax(0, 1.1fr)',
          sm: 'repeat(2, minmax(0, 1fr))',
        },
        m: 0,
        mt: { xs: 1, sm: 2 },
        pt: { xs: 1, sm: 1.5 },
        borderTop: '1px solid var(--atlas-border)',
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
