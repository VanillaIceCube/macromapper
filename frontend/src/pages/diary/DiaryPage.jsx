import useSession, { useSessionGuard } from '../../hooks/authentication/useSession';
import AddIcon from '@mui/icons-material/Add';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import AutoAwesomeIcon from '@mui/icons-material/AutoAwesome';
import DiaryDatePicker from '../../components/diary/DiaryDatePicker';
import ChevronLeftIcon from '@mui/icons-material/ChevronLeft';
import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import RefreshIcon from '@mui/icons-material/Refresh';
import RestaurantMenuOutlinedIcon from '@mui/icons-material/RestaurantMenuOutlined';
import TodayOutlinedIcon from '@mui/icons-material/TodayOutlined';
import {
  Alert,
  Box,
  Button,
  Chip,
  Container,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  IconButton,
  Paper,
  Skeleton,
  Stack,
  Typography,
  useMediaQuery,
} from '@mui/material';
import { visuallyHidden } from '@mui/utils';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { deleteMeal, fetchDailyDiary } from '../../services/meals/mealApiClient';
import { savedNutrientAmount } from '../../domain/nutrition';
import CalorieContributionChart from '../../components/nutrition/CalorieContributionChart';
import MacroCalorieSplit from '../../components/nutrition/MacroCalorieSplit';
import { NUTRIENT_FIELDS as launchNutrients } from '../../components/nutrition/nutritionPresentation';
import { formatNutritionAmount as formatAmount } from '../../utils/nutritionFormatting';
import DiaryMealCard from '../../components/diary/DiaryMealCard';
import MealEditorDialog from '../../components/meal-editor/MealEditorDialog';

const detailNutrients = ['fiber', 'sodium', 'sugar', 'cholesterol'].map((key) =>
  launchNutrients.find((nutrient) => nutrient.key === key),
);

const localDate = (value = new Date()) => {
  const offset = value.getTimezoneOffset() * 60_000;
  return new Date(value.getTime() - offset).toISOString().slice(0, 10);
};

const shiftDate = (date, days) => {
  const value = new Date(`${date}T12:00:00`);
  value.setDate(value.getDate() + days);
  return localDate(value);
};

const diaryDateParts = (date) => {
  const value = new Date(`${date}T12:00:00`);
  return {
    weekday: value.toLocaleDateString(undefined, { weekday: 'long' }),
    date: value.toLocaleDateString(undefined, { month: 'long', day: 'numeric' }),
  };
};

const compactDiaryDate = (date) =>
  new Date(`${date}T12:00:00`).toLocaleDateString(undefined, {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
  });

const mealNutrientAmount = (meal, nutrientKey) => {
  let found = false;
  const total = meal.items.reduce((sum, item) => {
    const amount = savedNutrientAmount(item.nutrients, nutrientKey);
    if (amount == null) return sum;
    found = true;
    return sum + amount;
  }, 0);
  return found ? total : null;
};

export default function DiaryPage({ showSnackbar = () => {} }) {
  const isPhone = useMediaQuery((theme) => theme.breakpoints.down('sm'));
  const [date, setDate] = useState(localDate);
  const [data, setData] = useState({ meals: [], totals: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [mealEditor, setMealEditor] = useState({ open: false, meal: null, launchMode: 'add' });
  const [pendingDelete, setPendingDelete] = useState(null);
  const [detailsOpen, setDetailsOpen] = useState(false);
  const dateControlRef = useRef(null);
  const diaryRequestIdRef = useRef(0);
  const isSignedIn = Boolean(useSession().accessToken);
  const isCurrentSession = useSessionGuard();

  const loadDiary = useCallback(async () => {
    if (!isSignedIn || !isCurrentSession()) return;
    const requestId = ++diaryRequestIdRef.current;
    setData({ meals: [], totals: [] });
    setLoading(true);
    setError('');
    try {
      const result = await fetchDailyDiary(date);
      if (requestId === diaryRequestIdRef.current) setData(result);
    } catch (error) {
      if (requestId === diaryRequestIdRef.current) {
        setError(error.message);
      }
    } finally {
      if (requestId === diaryRequestIdRef.current) setLoading(false);
    }
  }, [date, isSignedIn, isCurrentSession]);

  useEffect(() => {
    loadDiary();
    return () => {
      diaryRequestIdRef.current += 1;
    };
  }, [loadDiary]);

  const totalsByKey = useMemo(
    () => Object.fromEntries(data.totals.map((item) => [item.key, item])),
    [data.totals],
  );

  const dailyNutrientValues = useMemo(
    () =>
      Object.fromEntries(launchNutrients.map(({ key }) => [key, totalsByKey[key]?.amount ?? null])),
    [totalsByKey],
  );

  const mealsWithNutrition = useMemo(
    () =>
      data.meals.map((meal) => ({
        meal,
        nutrients: Object.fromEntries(
          launchNutrients.map(({ key }) => [key, mealNutrientAmount(meal, key)]),
        ),
      })),
    [data.meals],
  );
  const mealCalorieContributions = mealsWithNutrition
    .filter(({ nutrients }) => nutrients.calories !== null)
    .map(({ meal, nutrients }) => ({
      ...nutrients,
      key: meal.id,
      name: meal.name,
      calories: Math.max(nutrients.calories, 0),
    }));

  const removeMeal = async () => {
    if (!isCurrentSession()) return;
    try {
      await deleteMeal(pendingDelete.id);
      if (!isCurrentSession()) return;
      setPendingDelete(null);
      showSnackbar('success', 'Meal deleted.');
      await loadDiary();
    } catch (error) {
      if (isCurrentSession()) {
        setPendingDelete(null);
        setError(error.message);
      }
    }
  };

  const dateParts = diaryDateParts(date);
  const isToday = date === localDate();

  return (
    <Box className="atlas-contours" sx={{ minHeight: 'calc(100vh - 65px)' }}>
      <Container maxWidth="lg" sx={{ py: { xs: 2.5, sm: 4.5 } }}>
        <Stack spacing={{ xs: 2.5, sm: 3 }}>
          {error && (
            <Alert
              severity="error"
              action={
                <Button
                  color="inherit"
                  size="small"
                  startIcon={<RefreshIcon />}
                  onClick={loadDiary}
                >
                  Try again
                </Button>
              }
            >
              {error}
            </Alert>
          )}

          <Box component="section" aria-labelledby="daily-totals-heading">
            <Stack
              direction="row"
              sx={{ alignItems: 'center', justifyContent: 'space-between', gap: 1, mb: 1.5 }}
            >
              <Box sx={{ minWidth: 0 }}>
                <Typography id="daily-totals-heading" component="h2" variant="h5">
                  Daily Summary
                </Typography>
                <Typography variant="body2" sx={{ mt: 0.25, color: 'var(--muted-text)' }}>
                  Saved nutrition for{' '}
                  {isToday ? 'today' : `${dateParts.weekday}, ${dateParts.date}`}
                </Typography>
              </Box>
              <Stack
                component="nav"
                aria-label="diary date navigation"
                direction="row"
                spacing={0.75}
                sx={{
                  alignItems: 'center',
                  flexShrink: 0,
                }}
              >
                <Box
                  data-testid="return-to-today-slot"
                  sx={{
                    width: 44,
                    height: 44,
                    flexShrink: 0,
                    display: { xs: isToday ? 'none' : 'block', sm: 'block' },
                  }}
                >
                  {!isToday && (
                    <IconButton
                      aria-label="return to today"
                      onClick={() => setDate(localDate())}
                      sx={{
                        width: 44,
                        height: 44,
                        color: 'var(--atlas-mineral-dark)',
                        border: '1px solid transparent',
                        '&:hover': { borderColor: 'var(--atlas-border)' },
                      }}
                    >
                      <TodayOutlinedIcon />
                    </IconButton>
                  )}
                </Box>
                <Paper
                  ref={dateControlRef}
                  data-testid="diary-date-control"
                  elevation={0}
                  sx={{
                    position: 'relative',
                    flexShrink: 0,
                    p: 0.375,
                    bgcolor: 'var(--surface-background)',
                    color: 'var(--surface-text)',
                    border: '1px solid var(--atlas-border)',
                    borderRadius: 'var(--atlas-radius-pill)',
                  }}
                >
                  <Stack direction="row" spacing={0.125} sx={{ alignItems: 'center' }}>
                    <IconButton
                      aria-label="previous day"
                      onClick={() => setDate((current) => shiftDate(current, -1))}
                      sx={{ width: 44, height: 44 }}
                    >
                      <ChevronLeftIcon />
                    </IconButton>
                    <DiaryDatePicker
                      controlRef={dateControlRef}
                      date={date}
                      label={isToday ? 'Today' : compactDiaryDate(date)}
                      onSelect={(day) => setDate(localDate(day))}
                    />
                    <IconButton
                      aria-label="next day"
                      onClick={() => setDate((current) => shiftDate(current, 1))}
                      sx={{ width: 44, height: 44 }}
                    >
                      <ChevronRightIcon />
                    </IconButton>
                  </Stack>
                </Paper>
              </Stack>
            </Stack>
            <Paper
              role="group"
              aria-label="Daily nutrition totals"
              elevation={0}
              sx={{
                containerType: 'inline-size',
                display: 'flex',
                flexDirection: 'column',
                gap: 1,
                p: { xs: 2, sm: 2.5 },
                bgcolor: 'var(--surface-background)',
                border: '1px solid var(--atlas-border)',
                borderRadius: 'var(--atlas-radius-prominent)',
              }}
            >
              <Box
                sx={{
                  display: 'grid',
                  gridTemplateColumns: {
                    xs: 'minmax(0, 1fr)',
                    md: 'minmax(170px, 0.8fr) minmax(0, 2.6fr)',
                  },
                  gap: { xs: 1, sm: 2, md: 2.75 },
                }}
              >
                <MacroCalorieSplit
                  values={dailyNutrientValues}
                  loading={loading}
                  variant={isPhone ? 'dashboard' : 'comparison'}
                />
                <CalorieContributionChart
                  contributions={mealCalorieContributions}
                  title="Calories by meal"
                  chartAriaLabel="Meal calorie chart"
                  emptyText="Add a meal to see its calorie contribution."
                  loading={loading}
                  variant={isPhone ? 'slim' : 'dashboard'}
                  otherKey="other-meals"
                  otherLabel={(count) => `Other meals (${count})`}
                />
              </Box>
              {isPhone && (
                <Button
                  aria-expanded={detailsOpen}
                  aria-controls="daily-nutrition-details"
                  onClick={() => setDetailsOpen((open) => !open)}
                  endIcon={
                    <ExpandMoreIcon
                      sx={{ transform: detailsOpen ? 'rotate(180deg)' : undefined }}
                    />
                  }
                  sx={{
                    minHeight: 44,
                    justifyContent: 'space-between',
                    px: 1,
                    color: 'var(--atlas-forest-dark)',
                  }}
                >
                  Nutrition details
                </Button>
              )}
              <Box
                component="dl"
                id="daily-nutrition-details"
                aria-label="Additional daily nutrients"
                sx={{
                  display: isPhone && !detailsOpen ? 'none' : 'grid',
                  gridTemplateColumns: 'repeat(2, minmax(0, 1fr))',
                  m: 0,
                  mt: { sm: 1 },
                  pt: { xs: 1, sm: 1.5 },
                  borderTop: '1px solid var(--atlas-border)',
                  gap: { xs: 1.25, sm: '5px 18px' },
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
                {detailNutrients.map(({ key, label, unit }) => {
                  const amount = formatAmount(dailyNutrientValues[key]);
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
                        gap: 0.75,
                      }}
                    >
                      <Typography
                        component="dt"
                        variant="body2"
                        sx={{
                          fontSize: { sm: '0.75rem' },
                          color: { xs: 'var(--muted-text)', sm: 'var(--surface-text)' },
                        }}
                      >
                        {label}
                      </Typography>
                      <Typography
                        component="dd"
                        variant="body2"
                        className="numeric-data"
                        sx={{
                          m: 0,
                          fontSize: { sm: unavailable ? '0.75rem' : '0.8125rem' },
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
            </Paper>
          </Box>

          <Box component="section" aria-labelledby="meals-heading">
            <Stack
              data-testid="meal-log-toolbar"
              direction={{ xs: 'column', md: 'row' }}
              spacing={1.5}
              sx={{
                justifyContent: 'space-between',
                alignItems: { md: 'flex-end' },
                mb: 1.5,
              }}
            >
              <Box>
                <Stack
                  direction="row"
                  spacing={1}
                  useFlexGap
                  sx={{
                    alignItems: 'center',
                    flexWrap: 'wrap',
                  }}
                >
                  <Typography id="meals-heading" component="h2" variant="h5">
                    Meal Log
                  </Typography>
                  {!loading && (
                    <Stack direction="row" spacing={0.75}>
                      <Chip
                        size="small"
                        label={`${data.meals.length} ${data.meals.length === 1 ? 'entry' : 'entries'}`}
                        sx={{
                          bgcolor: 'var(--atlas-forest-soft)',
                          color: 'var(--atlas-forest-dark)',
                        }}
                      />
                      {!isPhone && (
                        <Chip
                          size="small"
                          label={`${data.meals.reduce(
                            (total, meal) => total + meal.items.length,
                            0,
                          )} saved foods`}
                          sx={{
                            bgcolor: 'var(--atlas-mineral-soft)',
                            color: 'var(--surface-text)',
                          }}
                        />
                      )}
                    </Stack>
                  )}
                </Stack>
                {!isPhone && (
                  <Typography variant="body2" sx={{ mt: 0.25, color: 'var(--muted-text)' }}>
                    Food calories, serving context, confidence, provenance, and macro balance for
                    each meal.
                  </Typography>
                )}
              </Box>
              <Stack
                data-testid="meal-log-actions"
                direction="row"
                spacing={1}
                sx={{
                  flexShrink: 0,
                  '& > button': {
                    minHeight: 44,
                    flex: { xs: '1 1 0', sm: '0 0 auto' },
                    px: { xs: 0.75, sm: 2.5 },
                  },
                  '& .MuiButton-startIcon': { mr: { xs: 0.5, sm: 1 } },
                }}
              >
                <Button
                  name="estimate-meal"
                  variant={isPhone ? 'outlined' : 'contained'}
                  color="secondary"
                  startIcon={<AutoAwesomeIcon />}
                  onClick={() => setMealEditor({ open: true, meal: null, launchMode: 'estimate' })}
                  sx={isPhone ? { color: 'var(--atlas-persimmon-dark)' } : undefined}
                >
                  {isPhone ? 'AI estimate' : 'Map your Meal with AI'}
                </Button>
                <Button
                  name="add-meal"
                  variant="contained"
                  startIcon={<AddIcon />}
                  onClick={() => setMealEditor({ open: true, meal: null, launchMode: 'add' })}
                >
                  {isPhone ? 'Add manually' : 'Chart your Course Manually'}
                </Button>
              </Stack>
            </Stack>
            {loading ? (
              <Stack spacing={1} aria-label="loading diary">
                {[0, 1, 2].map((value) => (
                  <Skeleton key={value} variant="rounded" height={68} />
                ))}
              </Stack>
            ) : !data.meals.length ? (
              <Paper
                elevation={0}
                sx={{
                  display: { xs: 'flex', sm: 'block' },
                  alignItems: 'center',
                  gap: 1.5,
                  p: { xs: 1.75, sm: 4.5 },
                  textAlign: { xs: 'left', sm: 'center' },
                  bgcolor: 'var(--surface-background)',
                  color: 'var(--surface-text)',
                  border: '1px dashed var(--atlas-border-strong)',
                  borderRadius: 'var(--atlas-radius-prominent)',
                }}
              >
                <RestaurantMenuOutlinedIcon
                  sx={{ fontSize: { xs: 28, sm: 42 }, color: 'var(--atlas-forest)', mb: { sm: 1 } }}
                />
                <Box>
                  <Typography variant="h6">Nothing logged yet</Typography>
                  <Typography
                    variant={isPhone ? 'body2' : 'body1'}
                    sx={{ mt: 0.5, color: 'var(--muted-text)' }}
                  >
                    Estimate a meal or add foods manually to start this day’s log.
                  </Typography>
                </Box>
              </Paper>
            ) : (
              <Stack spacing={1.25} aria-label="meal log">
                {mealsWithNutrition.map(({ meal, nutrients }, index) => (
                  <DiaryMealCard
                    key={meal.id}
                    meal={meal}
                    mealNumber={index + 1}
                    nutrients={nutrients}
                    dailyCalories={Number(totalsByKey.calories?.amount)}
                    compact={isPhone}
                    onEdit={(selectedMeal) =>
                      setMealEditor({ open: true, meal: selectedMeal, launchMode: 'edit' })
                    }
                    onDelete={setPendingDelete}
                  />
                ))}
              </Stack>
            )}
          </Box>
        </Stack>

        <MealEditorDialog
          date={date}
          meal={mealEditor.meal}
          open={mealEditor.open}
          launchMode={mealEditor.launchMode}
          onClose={() => setMealEditor((current) => ({ ...current, open: false }))}
          onSaved={async (message) => {
            setMealEditor((current) => ({ ...current, open: false }));
            showSnackbar('success', message);
            await loadDiary();
          }}
        />

        <Dialog
          open={Boolean(pendingDelete)}
          onClose={() => setPendingDelete(null)}
          aria-describedby="delete-meal-description"
          sx={{
            '& .MuiDialog-paper': {
              bgcolor: 'var(--surface-background)',
              border: '1px solid var(--atlas-border-strong)',
            },
          }}
        >
          <DialogTitle>Delete {pendingDelete?.name}?</DialogTitle>
          <DialogContent>
            <Typography id="delete-meal-description">
              This removes the meal from {dateParts.weekday}, {dateParts.date}. This cannot be
              undone.
            </Typography>
          </DialogContent>
          <DialogActions>
            <Button onClick={() => setPendingDelete(null)}>Cancel</Button>
            <Button color="error" variant="contained" onClick={removeMeal}>
              Delete meal
            </Button>
          </DialogActions>
        </Dialog>
      </Container>
    </Box>
  );
}
