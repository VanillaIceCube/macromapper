import { Box, Paper, Stack, Typography } from '@mui/material';
import { PRIMARY_NUTRIENT_FIELDS } from './nutritionPresentation';
import { formatNutritionAmount } from '../../utils/nutritionFormatting';

export function NutritionCards({ values, ariaLabel }) {
  return (
    <Box
      aria-label={ariaLabel}
      sx={{
        display: 'grid',
        width: '100%',
        gridTemplateColumns: {
          xs: 'repeat(2, minmax(0, 1fr))',
          sm: 'repeat(4, minmax(0, 1fr))',
        },
        gap: 0.5,
      }}
    >
      {PRIMARY_NUTRIENT_FIELDS.map(({ key, label, unit, color }) => (
        <Paper
          key={key}
          elevation={0}
          sx={{
            minWidth: 0,
            minHeight: 58,
            height: '100%',
            p: 0.75,
            border: '1px solid var(--atlas-border)',
            borderTop: `2px solid ${color}`,
            bgcolor: 'var(--surface-background)',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'center',
          }}
        >
          <Typography
            variant="caption"
            sx={{ color: 'var(--muted-text)', lineHeight: 1.1, fontWeight: 700 }}
          >
            {label}
          </Typography>
          <Stack
            direction="row"
            spacing={0.4}
            sx={{
              alignItems: 'baseline',
              minWidth: 0,
            }}
          >
            <Typography variant="subtitle1" noWrap sx={{ lineHeight: 1.15 }}>
              {formatNutritionAmount(values[key])}
            </Typography>
            <Typography variant="caption" noWrap sx={{ color: 'var(--muted-text)' }}>
              {unit}
            </Typography>
          </Stack>
        </Paper>
      ))}
    </Box>
  );
}
