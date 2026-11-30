import { Box, Paper, Skeleton, Stack, Typography } from '@mui/material';
import { useId } from 'react';
import { formatWholeNutritionAmount } from '../../utils/nutritionFormatting';
import {
  MACRO_CALORIE_FIELDS,
  macroCalorieSegments,
  macroDonutBackground,
} from './nutritionPresentation';

export default function MacroCalorieSplit({
  values,
  loading = false,
  variant = 'compact',
  title = 'Macro Balance',
  chartAriaLabel,
}) {
  const comparison = variant === 'comparison';
  const dashboard = variant === 'dashboard' || comparison;
  const mealCard = variant === 'meal-card';
  const segments = macroCalorieSegments(values);
  const legend = dashboard
    ? MACRO_CALORIE_FIELDS.map(
        (field) =>
          segments.find((segment) => segment.key === field.key) ?? {
            ...field,
            grams: values[field.key],
          },
      )
    : segments;
  const calories = formatWholeNutritionAmount(values.calories);
  const calorieLabelId = useId();
  const direction = comparison ? { xs: 'row', md: 'column' } : 'row';

  return (
    <Paper
      component="figure"
      aria-label={chartAriaLabel || title}
      elevation={0}
      sx={{
        m: 0,
        p: comparison ? 0 : 1,
        border: comparison ? 0 : '1px solid var(--atlas-border)',
        borderRadius: comparison ? 0 : 'var(--atlas-radius-surface)',
        ...(comparison && {
          pr: { md: 2.5 },
          pb: { sm: 1.5, md: 0 },
          borderRight: { md: '1px solid var(--atlas-border)' },
          borderBottom: { sm: '1px solid var(--atlas-border)', md: 0 },
        }),
        bgcolor: 'var(--surface-background)',
        display: 'flex',
        flexDirection: 'column',
      }}
    >
      <Typography
        component="figcaption"
        variant="subtitle2"
        sx={{ fontWeight: 800, mb: comparison ? 1.5 : 0.75 }}
      >
        {title}
      </Typography>
      {loading ? (
        <Stack
          direction={direction}
          spacing={1.5}
          sx={{
            alignItems: 'center',
            justifyContent: comparison ? { xs: 'center', md: 'flex-start' } : 'center',
            flex: 1,
          }}
        >
          <Skeleton
            variant="circular"
            width={comparison ? 105 : dashboard ? 152 : 112}
            height={comparison ? 105 : dashboard ? 152 : 112}
          />
          <Stack spacing={0.5} sx={{ width: 120 }}>
            {[0, 1, 2].map((row) => (
              <Skeleton key={row} />
            ))}
          </Stack>
        </Stack>
      ) : (
        <Stack
          direction={direction}
          useFlexGap
          spacing={comparison ? 1.5 : dashboard ? 1 : mealCard ? { xs: 1.5, sm: 2 } : 1.5}
          sx={{
            alignItems: 'center',
            flexWrap: { xs: 'wrap', sm: 'nowrap' },
            justifyContent: comparison
              ? { xs: 'center', md: 'flex-start' }
              : dashboard
                ? 'space-evenly'
                : 'center',
            width: '100%',
            maxWidth: dashboard || mealCard ? undefined : 380,
            mx: 'auto',
            flex: 1,
          }}
        >
          <Box
            role="img"
            aria-label={
              segments.length
                ? `${chartAriaLabel || 'Macro Balance'}: ${segments
                    .map((macro) => `${macro.label} ${Math.round(macro.percentage)} percent`)
                    .join(', ')}`
                : `${chartAriaLabel || 'Macro Balance'} unavailable`
            }
            aria-describedby={dashboard ? calorieLabelId : undefined}
            sx={{
              position: 'relative',
              width: comparison
                ? 105
                : dashboard
                  ? 'clamp(136px, 48%, 190px)'
                  : mealCard
                    ? { xs: 120, sm: 140 }
                    : 'clamp(104px, 38%, 144px)',
              aspectRatio: '1 / 1',
              flex: '0 0 auto',
              borderRadius: '50%',
              background: macroDonutBackground(segments),
              display: 'grid',
              placeItems: 'center',
              '&::after': {
                content: '""',
                position: 'absolute',
                inset: comparison ? '14%' : dashboard || mealCard ? '21%' : '15%',
                borderRadius: '50%',
                bgcolor: 'var(--surface-background)',
              },
            }}
          >
            <Box id={calorieLabelId} sx={{ position: 'relative', zIndex: 1, textAlign: 'center' }}>
              <Typography
                variant="subtitle1"
                className="numeric-data"
                sx={{ fontWeight: 800, lineHeight: 1.1, ...(comparison && { fontSize: '1.2rem' }) }}
              >
                {calories}
              </Typography>
              <Typography variant="caption" sx={{ color: 'var(--muted-text)' }}>
                kcal
              </Typography>
            </Box>
          </Box>
          <Stack
            spacing={0.5}
            sx={{
              minWidth: 0,
              flex: '0 0 auto',
              ...(comparison && { width: '100%', maxWidth: 188 }),
            }}
          >
            {legend.map((macro) => {
              const grams = formatWholeNutritionAmount(macro.grams);
              const amount = grams === '—' ? grams : `${grams} g`;
              const share = macro.percentage == null ? '—' : `${Math.round(macro.percentage)}%`;
              return (
                <Box
                  key={macro.key}
                  sx={{
                    display: 'grid',
                    gridTemplateColumns: comparison
                      ? '8px minmax(0, 1fr) auto 4ch'
                      : '8px 48px auto',
                    columnGap: 0.75,
                    alignItems: 'center',
                  }}
                >
                  <Box
                    aria-hidden="true"
                    sx={{ width: 8, height: 8, borderRadius: '50%', bgcolor: macro.color }}
                  />
                  <Typography variant="caption">{macro.displayLabel}</Typography>
                  <Typography
                    variant="caption"
                    className="numeric-data"
                    sx={{ fontWeight: 800, textAlign: 'right', whiteSpace: 'nowrap' }}
                  >
                    {comparison || macro.percentage == null ? amount : `${amount} (${share})`}
                  </Typography>
                  {comparison && (
                    <Typography
                      variant="caption"
                      className="numeric-data"
                      sx={{ textAlign: 'right', color: 'var(--muted-text)' }}
                    >
                      {share}
                    </Typography>
                  )}
                </Box>
              );
            })}
          </Stack>
        </Stack>
      )}
    </Paper>
  );
}
