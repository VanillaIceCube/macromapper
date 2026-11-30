import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlineOutlined';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import {
  Box,
  ButtonBase,
  Chip,
  Collapse,
  IconButton,
  Paper,
  Stack,
  Typography,
  useMediaQuery,
} from '@mui/material';
import { useState } from 'react';
import {
  portionOptionLabel,
  selectedPortion,
  servingAmountValue,
  standardPortionLabels,
} from '../../domain/meal-item';
import {
  nutrientArrayToValues as nutrientValues,
  percentageOf,
  scaleCalorieContributions,
} from '../../domain/nutrition';
import {
  formatConfidenceScore,
  formatNutritionAmount as formatAmount,
  formatNutritionShare,
  formatWholeNutritionAmount as formatWholeAmount,
} from '../../utils/nutritionFormatting';
import MealFoodRow from '../nutrition/MealFoodRow';
import MealItemsSection from '../nutrition/MealItemsSection';
import MacroBalance from '../nutrition/MacroBalance';
import { foodEvidenceLabel } from '../nutrition/nutritionPresentation';
import NutrientFooter from '../nutrition/NutrientFooter';
import NutritionSourceDetails from '../nutrition/NutritionSourceDetails';

const mealContextText = (notes) => notes.replace(/^Estimated from:\s*/i, '').trim() || notes;

export default function DiaryMealCard({
  meal,
  mealNumber,
  nutrients,
  dailyCalories,
  compact = false,
  onEdit,
  onDelete,
}) {
  const [expanded, setExpanded] = useState(false);
  const reduceMotion = useMediaQuery('(prefers-reduced-motion: reduce)');
  const showDetails = !compact || expanded;
  const detailsId = `meal-details-${meal.id}`;
  const foodCount = `${meal.items.length} ${meal.items.length === 1 ? 'food' : 'foods'}`;
  const calorieSummary =
    nutrients.calories == null
      ? 'Calories unavailable'
      : `${formatWholeAmount(nutrients.calories)} kcal`;
  const dailyShare = percentageOf(nutrients.calories, dailyCalories);
  const mealConfidence = formatConfidenceScore(meal.confidence_score);
  const nutritionSummary = (
    <>
      <MacroBalance values={nutrients} hideTitle={compact} label={`${meal.name} Macro Balance`} />
      <NutrientFooter values={nutrients} label={`Additional nutrients for ${meal.name}`} />
    </>
  );

  return (
    <Paper
      component="article"
      elevation={0}
      sx={{
        containerType: 'inline-size',
        p: compact ? 0 : 2,
        bgcolor: 'var(--surface-background)',
        border: '1px solid var(--atlas-border)',
        borderRadius: 'var(--atlas-radius-surface)',
      }}
    >
      {compact && (
        <Box sx={{ position: 'relative' }}>
          <Box component="h3" sx={{ m: 0 }}>
            <ButtonBase
              aria-label={`${meal.name}, ${calorieSummary}, ${foodCount}`}
              aria-expanded={expanded}
              aria-controls={detailsId}
              onClick={() => setExpanded((open) => !open)}
              sx={{
                position: 'static',
                width: '100%',
                justifyContent: 'space-between',
                gap: 1,
                px: 1.75,
                pt: 1.5,
                pb: 0.75,
                minHeight: 44,
                textAlign: 'left',
                borderRadius: 'var(--atlas-radius-surface)',
                '&::after': {
                  content: '""',
                  position: 'absolute',
                  inset: 0,
                  zIndex: 2,
                  borderRadius: 'inherit',
                },
                '&.Mui-focusVisible::after': {
                  outline: '2px solid var(--atlas-forest)',
                  outlineOffset: -2,
                },
              }}
            >
              <Box component="span" sx={{ minWidth: 0, flex: 1 }}>
                <Typography
                  component="span"
                  variant="h6"
                  sx={{
                    display: 'block',
                    fontWeight: 750,
                    lineHeight: 1.25,
                    overflowWrap: 'anywhere',
                  }}
                >
                  {meal.name}
                </Typography>
              </Box>
              <Typography
                component="span"
                variant="caption"
                sx={{ color: 'var(--muted-text)', whiteSpace: 'nowrap' }}
              >
                {foodCount}
              </Typography>
              <ExpandMoreIcon
                sx={{
                  flexShrink: 0,
                  color: 'var(--atlas-forest-dark)',
                  transform: expanded ? 'rotate(180deg)' : 'rotate(0deg)',
                  transition: (theme) =>
                    theme.transitions.create('transform', {
                      duration: theme.transitions.duration.short,
                    }),
                }}
              />
            </ButtonBase>
          </Box>
          <Box sx={{ px: 1.75, pb: 1.5 }}>{nutritionSummary}</Box>
        </Box>
      )}
      <Box id={detailsId} aria-hidden={!showDetails || undefined} inert={!showDetails}>
        <Collapse in={showDetails} timeout={compact && !reduceMotion ? 'auto' : 0} unmountOnExit>
          <Box sx={{ px: compact ? 1.75 : 0, pt: compact ? 1 : 0, pb: compact ? 1.5 : 0 }}>
            <Stack
              direction="row"
              spacing={1}
              sx={{
                justifyContent: 'space-between',
                alignItems: compact ? 'center' : 'flex-start',
              }}
            >
              <Box sx={{ minWidth: 0, flex: 1 }}>
                {!compact && (
                  <>
                    <Typography
                      variant="overline"
                      sx={{
                        color: 'var(--atlas-mineral-dark)',
                        fontWeight: 800,
                        lineHeight: 1,
                      }}
                    >
                      Meal {String(mealNumber).padStart(2, '0')}
                    </Typography>
                    <Typography
                      component="h3"
                      variant="h6"
                      sx={{ mt: 0.25, fontWeight: 750, lineHeight: 1.25, overflowWrap: 'anywhere' }}
                    >
                      {meal.name}
                    </Typography>
                  </>
                )}
                <Stack
                  direction="row"
                  spacing={0.75}
                  useFlexGap
                  sx={{
                    flexWrap: 'wrap',
                    mt: compact ? 0 : 1,
                  }}
                >
                  {!compact && (
                    <Chip
                      size="small"
                      label={foodCount}
                      sx={{
                        bgcolor: 'var(--atlas-mineral-soft)',
                        color: 'var(--surface-text)',
                      }}
                    />
                  )}
                  {dailyShare !== null && (
                    <Chip
                      size="small"
                      label={`${formatNutritionShare(dailyShare)} of daily ${compact ? 'kcal' : 'calories'}`}
                      sx={{
                        bgcolor: 'var(--atlas-persimmon-soft)',
                        color: 'var(--atlas-persimmon-dark)',
                      }}
                    />
                  )}
                  {mealConfidence && (
                    <Chip
                      size="small"
                      label={`${mealConfidence} Confidence`}
                      sx={{
                        bgcolor: 'var(--atlas-forest-soft)',
                        color: 'var(--atlas-forest-dark)',
                      }}
                    />
                  )}
                </Stack>
              </Box>
              <Stack
                direction="row"
                spacing={0.25}
                sx={{
                  alignItems: 'center',
                  justifyContent: 'flex-end',
                  flexShrink: 0,
                }}
              >
                <IconButton
                  aria-label={`edit ${meal.name}`}
                  onClick={() => onEdit(meal)}
                  sx={{ width: 44, height: 44, color: 'var(--atlas-forest-dark)' }}
                >
                  <EditOutlinedIcon />
                </IconButton>
                <IconButton
                  aria-label={`delete ${meal.name}`}
                  onClick={() => onDelete(meal)}
                  sx={{ width: 44, height: 44, color: 'var(--atlas-persimmon-dark)' }}
                >
                  <DeleteOutlineIcon />
                </IconButton>
              </Stack>
            </Stack>
            <MealNutritionBreakdown meal={meal} mealTotals={nutrients}>
              {!compact && (
                <Box
                  sx={{
                    containerType: 'inline-size',
                    minWidth: 0,
                    p: 1,
                    border: '1px solid var(--atlas-border)',
                    borderRadius: 'var(--atlas-radius-surface)',
                    '& > dl': { mt: 1, pt: 1 },
                  }}
                >
                  {nutritionSummary}
                </Box>
              )}
            </MealNutritionBreakdown>
          </Box>
        </Collapse>
      </Box>
    </Paper>
  );
}

function savedPortionText(item) {
  const portion = selectedPortion(item);
  const label = portionOptionLabel(portion);
  const count = formatAmount(servingAmountValue(item));
  if (count === '—') return label;
  if (standardPortionLabels[portion.key]) return `${count} ${label}`;
  return count === '1' && portion.key === 'base' ? label : `${count} × ${label}`;
}

function MealNutritionBreakdown({ meal, mealTotals, children }) {
  const foods = scaleCalorieContributions(
    meal.items.map((item) => ({ item, ...nutrientValues(item.nutrients) })),
    mealTotals.calories,
  );
  return (
    <Box
      sx={{
        mt: { xs: 1, sm: 2 },
        pt: { xs: 1.5, sm: 2 },
        borderTop: '1px solid var(--atlas-border)',
      }}
    >
      <Box
        data-testid={`meal-${meal.id}-nutrition-columns`}
        sx={{
          display: 'grid',
          gridTemplateColumns: {
            xs: '1fr',
            md: 'minmax(0, 1.35fr) minmax(320px, 0.65fr)',
          },
          alignItems: 'start',
          gap: { xs: 1.5, md: 2.5 },
        }}
      >
        <Box sx={{ minWidth: 0 }}>
          <MealItemsSection label={`Meal items for ${meal.name}`}>
            <Box
              component="ul"
              aria-label={`${meal.name} food breakdown`}
              sx={{
                listStyle: 'none',
                m: 0,
                p: 0,
                '& > li': { py: 0.75, minWidth: 0 },
                '& > li + li': { borderTop: '1px solid var(--atlas-border)' },
              }}
            >
              {foods.map((food) => {
                const { item } = food;
                return (
                  <li key={item.id}>
                    <MealFoodRow
                      name={item.food_name}
                      food={food}
                      mealTotals={mealTotals}
                      portion={savedPortionText(item)}
                    >
                      <NutritionSourceDetails
                        label={`${item.food_name} source details`}
                        provenance={foodEvidenceLabel(item)}
                        provider={item.provider_name}
                        confidence={item.confidence_score}
                      />
                    </MealFoodRow>
                  </li>
                );
              })}
            </Box>
          </MealItemsSection>
          {meal.notes && (
            <Box
              sx={{
                mt: 1.25,
                px: 1.25,
                py: 1,
                bgcolor: 'var(--page-background)',
                borderLeft: '3px solid var(--atlas-mineral)',
                borderRadius: 'var(--atlas-radius-compact)',
              }}
            >
              <Typography
                variant="caption"
                sx={{
                  display: 'block',
                  color: 'var(--muted-text)',
                  fontWeight: 800,
                }}
              >
                Context
              </Typography>
              <Typography
                variant="body2"
                sx={{
                  mt: 0.15,
                  color: 'var(--muted-text)',
                  whiteSpace: 'pre-line',
                }}
              >
                {mealContextText(meal.notes)}
              </Typography>
            </Box>
          )}
        </Box>

        {children}
      </Box>
    </Box>
  );
}
