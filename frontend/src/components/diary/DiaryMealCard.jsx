import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlineOutlined';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import MoreHorizIcon from '@mui/icons-material/MoreHoriz';
import {
  Box,
  ButtonBase,
  Chip,
  Collapse,
  Menu,
  MenuItem,
  Paper,
  Stack,
  Typography,
  useMediaQuery,
} from '@mui/material';
import { useRef, useState } from 'react';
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
import { MealItemsView, useMealItems } from '../nutrition/MealItemsSection';
import MacroBalance from '../nutrition/MacroBalance';
import { foodEvidenceLabel } from '../nutrition/nutritionPresentation';
import NutrientFooter from '../nutrition/NutrientFooter';
import NutritionSourceDetails from '../nutrition/NutritionSourceDetails';

const mealContextText = (notes) => notes.replace(/^Estimated from:\s*/i, '').trim() || notes;

function MealActions({ meal, onEdit, onDelete }) {
  const label = meal.category === 'snack' ? 'snacks' : 'meal';
  const [anchor, setAnchor] = useState(null);
  const selectedActionRef = useRef(null);
  const menuId = `meal-actions-${meal.id}`;

  function selectAction(action) {
    selectedActionRef.current = action;
    setAnchor(null);
  }

  return (
    <>
      <ButtonBase
        aria-label={`More actions for ${meal.title}`}
        aria-haspopup="menu"
        aria-expanded={Boolean(anchor)}
        aria-controls={anchor ? menuId : undefined}
        onClick={(event) => setAnchor(event.currentTarget)}
      >
        <MoreHorizIcon />
      </ButtonBase>
      <Menu
        anchorEl={anchor}
        open={Boolean(anchor)}
        onClose={() => setAnchor(null)}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }}
        transformOrigin={{ vertical: 'top', horizontal: 'right' }}
        slotProps={{
          transition: {
            onExited: () => {
              // Restore focus to More before the chosen dialog takes focus.
              const action = selectedActionRef.current;
              selectedActionRef.current = null;
              action?.(meal);
            },
          },
          list: {
            id: menuId,
            'aria-label': `Actions for ${meal.title}`,
            dense: true,
            sx: { p: 0.5 },
          },
          paper: {
            elevation: 3,
            sx: {
              minWidth: 156,
              border: '1px solid var(--atlas-border)',
              borderRadius: 'var(--atlas-radius-surface)',
              '& .MuiMenuItem-root': {
                minHeight: 44,
                gap: 1,
                typography: 'body2',
                borderRadius: 'var(--atlas-radius-compact)',
              },
            },
          },
        }}
      >
        <MenuItem onClick={() => selectAction(onEdit)}>
          <EditOutlinedIcon fontSize="small" /> Edit {label}
        </MenuItem>
        <MenuItem
          onClick={() => selectAction(onDelete)}
          sx={{ color: 'var(--atlas-persimmon-dark)' }}
        >
          <DeleteOutlineIcon fontSize="small" /> Delete {label}
        </MenuItem>
      </Menu>
    </>
  );
}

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
  const view = useMealItems(meal.meal_items, nutrients.calories, savedItemContributions);
  const [openRows, setOpenRows] = useState(() => new Set());
  const rowKey = (item) => JSON.stringify([...view.path, item.key]);
  const visibleKeys = view.rows.map(({ item }) => rowKey(item));
  const allOpen = visibleKeys.length > 0 && visibleKeys.every((key) => openRows.has(key));
  const listId = `meal-foods-${meal.id}`;

  function setRowsOpen(keys, open) {
    setOpenRows((previous) => {
      const next = new Set(previous);
      for (const key of keys) {
        if (open) next.add(key);
        else next.delete(key);
      }
      return next;
    });
  }

  function toggleDetails() {
    if (compact) {
      if (expanded) view.setPath([]);
      setExpanded(!expanded);
    } else {
      setRowsOpen(visibleKeys, !allOpen);
    }
  }

  const showDetails = !compact || expanded;
  const detailsId = `meal-details-${meal.id}`;
  const isSnacks = meal.category === 'snack';
  const foodCount = `${meal.meal_items.length} ${meal.meal_items.length === 1 ? 'food' : 'foods'}`;
  const calorieSummary =
    nutrients.calories == null
      ? 'Calories unavailable'
      : `${formatWholeAmount(nutrients.calories)} kcal`;
  const dailyShare = percentageOf(nutrients.calories, dailyCalories);
  const mealConfidence = formatConfidenceScore(meal.confidence_score);
  const nutritionSummary = (
    <>
      <MacroBalance values={nutrients} hideTitle={compact} label={`${meal.title} Macro Balance`} />
      <NutrientFooter values={nutrients} label={`Additional nutrients for ${meal.title}`} />
    </>
  );

  return (
    <Paper
      component={isSnacks ? 'section' : 'article'}
      aria-label={isSnacks ? 'Snacks' : undefined}
      variant="outlined"
      sx={{
        containerType: 'inline-size',
        p: compact ? 0 : 2,
      }}
    >
      <Box sx={compact ? { px: 1.75, pb: 1.5 } : undefined}>
        <Box component="header">
          <Stack
            direction="row"
            sx={{
              alignItems: compact ? 'center' : 'flex-end',
              justifyContent: 'space-between',
              ...(compact && { minHeight: 44, mt: '-1px' }),
            }}
          >
            <Typography
              variant="overline"
              component={isSnacks && meal.title === 'Snacks' ? 'h3' : 'span'}
              sx={{
                mb: compact ? 0 : '4px',
                color: 'var(--atlas-mineral-dark)',
                fontSize: '0.6875rem',
                fontWeight: 800,
                letterSpacing: '0.1em',
                lineHeight: 1.1,
              }}
            >
              {isSnacks ? 'Snacks' : `Meal ${String(mealNumber).padStart(2, '0')}`}
            </Typography>
            <Stack
              direction="row"
              sx={{
                ...(compact && { gap: '5px', mr: '-1px' }),
                '& > button': {
                  alignItems: 'center',
                  justifyContent: compact ? 'center' : 'flex-end',
                  height: compact ? 24 : 26,
                  minWidth: compact ? 24 : 32,
                  p: compact ? '2px' : 0,
                  color: 'var(--atlas-forest-dark)',
                  '&:hover': { color: 'var(--atlas-forest)' },
                  '&.Mui-focusVisible svg': {
                    outline: '2px solid currentColor',
                    outlineOffset: 2,
                  },
                },
                '& svg': { fontSize: 20 },
              }}
            >
              <MealActions meal={meal} onEdit={onEdit} onDelete={onDelete} />
              {(compact || visibleKeys.length > 0) && (
                <ButtonBase
                  aria-label={
                    compact
                      ? `Details for ${meal.title}, ${calorieSummary}, ${foodCount}`
                      : `${allOpen ? 'Collapse' : 'Expand'} all meal items for ${meal.title}`
                  }
                  aria-controls={compact ? detailsId : listId}
                  aria-expanded={compact ? expanded : allOpen}
                  onClick={toggleDetails}
                >
                  <ExpandMoreIcon
                    sx={{
                      transform: (compact ? expanded : allOpen) ? 'rotate(180deg)' : undefined,
                      transition: (theme) =>
                        theme.transitions.create('transform', {
                          duration: theme.transitions.duration.short,
                        }),
                      '@media (prefers-reduced-motion: reduce)': { transition: 'none' },
                    }}
                  />
                </ButtonBase>
              )}
            </Stack>
          </Stack>
          {(!isSnacks || meal.title !== 'Snacks') && (
            <Typography
              component="h3"
              variant="h6"
              sx={{
                m: 0,
                fontWeight: 750,
                lineHeight: 1.2,
                overflowWrap: 'anywhere',
                ...(compact && { mt: '-6px', fontSize: '1.1875rem' }),
                ...(compact &&
                  !expanded && {
                    display: '-webkit-box',
                    WebkitBoxOrient: 'vertical',
                    WebkitLineClamp: 2,
                    overflow: 'hidden',
                  }),
              }}
            >
              {meal.title}
            </Typography>
          )}
          <Stack
            direction="row"
            spacing={0.75}
            useFlexGap
            sx={{
              flexWrap: 'wrap',
              ...(compact && { '& .MuiChip-label': { px: 0.5 } }),
              mt: 0.75,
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
        </Box>
        {compact && nutritionSummary}
      </Box>
      <Box id={detailsId} aria-hidden={!showDetails || undefined} inert={!showDetails}>
        <Collapse in={showDetails} timeout={compact && !reduceMotion ? 'auto' : 0} unmountOnExit>
          <Box sx={{ px: compact ? 1.75 : 0, pt: compact ? 1 : 0, pb: compact ? 1.5 : 0 }}>
            <MealNutritionBreakdown
              meal={meal}
              mealTotals={nutrients}
              view={view}
              listId={listId}
              rowDetails={(item) => {
                if (compact) return {};
                const key = rowKey(item);
                const open = openRows.has(key);
                return { expanded: open, onToggle: () => setRowsOpen([key], !open) };
              }}
            >
              {!compact && (
                <Paper
                  variant="outlined"
                  sx={{
                    containerType: 'inline-size',
                    minWidth: 0,
                    p: 1,
                    '& > dl': { mt: 1, pt: 1 },
                  }}
                >
                  {nutritionSummary}
                </Paper>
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
  if (count === '-') return label;
  if (standardPortionLabels[portion.key]) return `${count} ${label}`;
  return count === '1' && portion.key === 'base' ? label : `${count} × ${label}`;
}

function MealNutritionBreakdown({ meal, mealTotals, view, listId, rowDetails, children }) {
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
          <MealItemsView
            label={`Meal items for ${meal.title}`}
            listLabel={`${meal.title} food breakdown`}
            view={view}
            listId={listId}
            renderFood={(food, rowProps) => {
              const { item } = food;
              return (
                <MealFoodRow
                  food={food}
                  mealTotals={mealTotals}
                  portion={savedPortionText(item, food.consumedServings)}
                  {...rowProps}
                  {...rowDetails(item)}
                >
                  <NutritionSourceDetails
                    label={`${item.name} source details`}
                    provenanceLabel={foodEvidenceLabel(item)}
                    producer={item.producer}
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
