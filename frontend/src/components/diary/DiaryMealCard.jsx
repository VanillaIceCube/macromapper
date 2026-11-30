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
import { selectedPortion, servingAmountValue } from '../../domain/meal-item';
import {
  nutrientArrayToValues as nutrientValues,
  savedNutrientAmount,
} from '../../domain/nutrition';
import {
  formatNutritionAmount as formatAmount,
  formatWholeNutritionAmount as formatWholeAmount,
} from '../../utils/nutritionFormatting';
import MacroCalorieBar from '../nutrition/MacroCalorieBar';
import MacroCalorieSplit from '../nutrition/MacroCalorieSplit';
import { foodEvidenceLabel } from '../nutrition/nutritionPresentation';
import DiaryNutrientFooter from './DiaryNutrientFooter';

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
  const dailyShare =
    nutrients.calories != null && Number.isFinite(dailyCalories) && dailyCalories > 0
      ? Math.round((nutrients.calories / dailyCalories) * 100)
      : null;
  const mealConfidence = Number(meal.confidence_score);
  const hasMealConfidence = meal.confidence_score !== null && Number.isFinite(mealConfidence);
  const macroBalance = (
    <MacroCalorieSplit
      values={nutrients}
      variant={compact ? 'mini' : 'meal-card'}
      chartAriaLabel={`${meal.name} Macro Balance`}
    />
  );
  const nutrientFooter = (
    <DiaryNutrientFooter values={nutrients} label={`Additional nutrients for ${meal.name}`} />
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
          <Box sx={{ px: 1.75 }}>{macroBalance}</Box>
        </Box>
      )}
      <Box id={detailsId} aria-hidden={!showDetails || undefined} inert={!showDetails}>
        <Collapse in={showDetails} timeout={compact && !reduceMotion ? 'auto' : 0} unmountOnExit>
          <Box sx={{ px: compact ? 1.75 : 0, pt: compact ? 1 : 0 }}>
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
                      label={`${dailyShare}% of daily ${compact ? 'kcal' : 'calories'}`}
                      sx={{
                        bgcolor: 'var(--atlas-persimmon-soft)',
                        color: 'var(--atlas-persimmon-dark)',
                      }}
                    />
                  )}
                  {hasMealConfidence && (
                    <Chip
                      size="small"
                      label={`${Math.round(mealConfidence * 100)}% Confidence`}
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
            <MealNutritionBreakdown meal={meal} compact={compact}>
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
                  {macroBalance}
                  {nutrientFooter}
                </Box>
              )}
            </MealNutritionBreakdown>
          </Box>
        </Collapse>
      </Box>
      {compact && <Box sx={{ px: 1.75, pb: 1.5 }}>{nutrientFooter}</Box>}
    </Paper>
  );
}

function MealNutritionBreakdown({ meal, compact, children }) {
  const highestFoodCalories = Math.max(
    ...meal.items.map((item) => savedNutrientAmount(item.nutrients, 'calories') ?? 0),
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
          <Box
            role="table"
            aria-label={`${meal.name} food breakdown`}
            sx={{
              border: '1px solid var(--atlas-border)',
              borderRadius: 'var(--atlas-radius-compact)',
              overflow: 'hidden',
            }}
          >
            <Box
              role="row"
              sx={{
                display: { xs: 'none', sm: 'grid' },
                gridTemplateColumns: 'minmax(0, 1fr) 104px 92px 122px',
                gap: 1,
                px: 1.25,
                py: 0.65,
                bgcolor: 'var(--page-background)',
                borderBottom: '1px solid var(--atlas-border)',
              }}
            >
              {['Food & Servings', 'Calories', 'Confidence', 'Provenance'].map((label) => (
                <Typography
                  key={label}
                  role="columnheader"
                  variant="caption"
                  sx={{ color: 'var(--muted-text)', fontWeight: 800 }}
                >
                  {label}
                </Typography>
              ))}
            </Box>
            {meal.items.map((item, itemIndex) => {
              const itemCalories = savedNutrientAmount(item.nutrients, 'calories');
              const confidence = Number(item.confidence_score);
              const hasConfidence = item.confidence_score !== null && Number.isFinite(confidence);
              const missingConfidence = compact ? 'No confidence score' : 'Not scored';
              const portion = selectedPortion(item);
              const isNaturalSize = portion.key.startsWith('size:');
              const count = isNaturalSize ? servingAmountValue(item) : item.servings;
              const itemContext = [
                item.provider_name,
                isNaturalSize ? portion.label : item.serving_label,
              ]
                .filter(Boolean)
                .join(' · ');

              return (
                <Box
                  key={item.id}
                  role="row"
                  sx={{
                    display: 'grid',
                    gridTemplateColumns: {
                      xs: 'minmax(0, 1fr) auto',
                      sm: 'minmax(0, 1fr) 104px 92px 122px',
                    },
                    gap: { xs: 0.75, sm: 1 },
                    alignItems: { sm: 'center' },
                    px: 1.25,
                    py: 1,
                    borderBottom:
                      itemIndex < meal.items.length - 1 ? '1px solid var(--atlas-border)' : 'none',
                  }}
                >
                  <Box
                    role="cell"
                    sx={{
                      minWidth: 0,
                      overflowWrap: 'anywhere',
                    }}
                  >
                    <Typography variant="body2" sx={{ fontWeight: 800, lineHeight: 1.25 }}>
                      {formatAmount(count)} × {item.food_name}
                    </Typography>
                    {itemContext && (
                      <Typography
                        variant="caption"
                        sx={{
                          display: 'block',
                          mt: 0.2,
                          color: 'var(--muted-text)',
                        }}
                      >
                        {itemContext}
                      </Typography>
                    )}
                  </Box>
                  <Box role="cell" sx={{ minWidth: 0, textAlign: { xs: 'right', sm: 'left' } }}>
                    <Typography
                      variant="body2"
                      className="numeric-data"
                      sx={{ fontWeight: 800, color: 'var(--calorie-color)' }}
                    >
                      {formatWholeAmount(itemCalories)} kcal
                    </Typography>
                    <Box sx={{ mt: 0.35 }}>
                      <MacroCalorieBar
                        name={item.food_name}
                        values={nutrientValues(item.nutrients)}
                        widthPercentage={
                          itemCalories !== null && highestFoodCalories > 0
                            ? (itemCalories / highestFoodCalories) * 100
                            : 0
                        }
                        height={4}
                        wholeNumbers
                      />
                    </Box>
                  </Box>
                  <Box
                    role="presentation"
                    sx={{
                      display: { xs: 'flex', sm: 'contents' },
                      gridColumn: '1 / -1',
                      alignItems: 'baseline',
                      flexWrap: 'wrap',
                      columnGap: 1,
                      color: { xs: 'var(--muted-text)', sm: 'inherit' },
                    }}
                  >
                    <Typography
                      role="cell"
                      variant={compact ? 'caption' : 'body2'}
                      className="numeric-data"
                      sx={{ fontWeight: compact ? 400 : 750 }}
                    >
                      {hasConfidence ? `${Math.round(confidence * 100)}%` : missingConfidence}
                      {compact && hasConfidence && ' confidence'}
                    </Typography>
                    <Typography
                      role="cell"
                      variant={compact ? 'caption' : 'body2'}
                      sx={{
                        fontWeight: compact ? 400 : 750,
                        ...(compact && {
                          pl: 1,
                          borderLeft: '1px solid var(--atlas-border-strong)',
                        }),
                      }}
                    >
                      {foodEvidenceLabel(item)}
                    </Typography>
                  </Box>
                </Box>
              );
            })}
          </Box>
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
