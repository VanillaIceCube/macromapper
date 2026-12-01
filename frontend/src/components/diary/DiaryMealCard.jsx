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
import { percentageOf, savedItemContributions } from '../../domain/nutrition';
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
  const badges = (
    <Stack
      direction="row"
      spacing={0.75}
      useFlexGap
      sx={{
        flexWrap: 'wrap',
        ...(compact && { '& .MuiChip-label': { px: 0.5 } }),
        mt: compact ? 0 : 1,
        mb: compact ? 0.75 : 0,
        '&:empty': { display: 'none' },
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
  );
  const actions = (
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
        <EditOutlinedIcon fontSize={compact ? 'small' : 'medium'} />
      </IconButton>
      <IconButton
        aria-label={`delete ${meal.name}`}
        onClick={() => onDelete(meal)}
        sx={{ width: 44, height: 44, color: 'var(--atlas-persimmon-dark)' }}
      >
        <DeleteOutlineIcon fontSize={compact ? 'small' : 'medium'} />
      </IconButton>
    </Stack>
  );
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
          <Box
            sx={{
              display: 'grid',
              gridTemplateColumns: 'minmax(0, 1fr) auto 44px',
              alignItems: 'center',
              px: 1,
              pt: 0.75,
            }}
          >
            <Box component="h3" sx={{ m: 0, gridArea: '1 / 1 / 2 / -1' }}>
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
                  pl: 0.75,
                  pr: 1.25,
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
                <Box component="span" sx={{ minWidth: 0, flex: 1, mr: '92px' }}>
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
            <Box sx={{ gridArea: '1 / 2', position: 'relative', zIndex: 3 }}>{actions}</Box>
          </Box>
          <Box sx={{ px: 1.75, pb: 1.5 }}>
            {badges}
            {nutritionSummary}
          </Box>
        </Box>
      )}
      <Box id={detailsId} aria-hidden={!showDetails || undefined} inert={!showDetails}>
        <Collapse in={showDetails} timeout={compact && !reduceMotion ? 'auto' : 0} unmountOnExit>
          <Box sx={{ px: compact ? 1.75 : 0, pt: compact ? 1 : 0, pb: compact ? 1.5 : 0 }}>
            {!compact && (
              <Stack
                direction="row"
                spacing={1}
                sx={{
                  justifyContent: 'space-between',
                  alignItems: 'flex-start',
                }}
              >
                <Box sx={{ minWidth: 0, flex: 1 }}>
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
                  {badges}
                </Box>
                {actions}
              </Stack>
            )}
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

function savedPortionText(item, consumedServings) {
  const portion = selectedPortion(item);
  const label = portionOptionLabel(portion);
  const count = formatAmount(servingAmountValue({ ...item, servings: consumedServings }));
  if (count === '—') return label;
  if (standardPortionLabels[portion.key]) return `${count} ${label}`;
  return count === '1' && portion.key === 'base' ? label : `${count} × ${label}`;
}

function MealNutritionBreakdown({ meal, mealTotals, children }) {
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
          <MealItemsSection
            label={`Meal items for ${meal.name}`}
            listLabel={`${meal.name} food breakdown`}
            items={meal.items}
            mealCalories={mealTotals.calories}
            getFoods={savedItemContributions}
            renderFood={(food, view) => {
              const { item } = food;
              return (
                <MealFoodRow
                  name={item.name}
                  food={food}
                  mealTotals={mealTotals}
                  portion={savedPortionText(item, food.consumedServings)}
                  {...view}
                >
                  <NutritionSourceDetails
                    label={`${item.name} source details`}
                    provenance={foodEvidenceLabel(item)}
                    provider={item.provider_name}
                    confidence={item.confidence_score}
                    sources={item.sources}
                  />
                </MealFoodRow>
              );
            }}
          />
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
