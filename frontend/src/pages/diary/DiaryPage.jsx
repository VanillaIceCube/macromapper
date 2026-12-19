import RequestStatus from '../../components/app-core/RequestStatus';
import useSession, { useSessionGuard } from '../../hooks/authentication/useSession';
import AddIcon from '@mui/icons-material/Add';
import AutoAwesomeIcon from '@mui/icons-material/AutoAwesome';
import CheckIcon from '@mui/icons-material/Check';
import DiaryDatePicker from '../../components/diary/DiaryDatePicker';
import ChevronLeftIcon from '@mui/icons-material/ChevronLeft';
import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import RestaurantMenuOutlinedIcon from '@mui/icons-material/RestaurantMenuOutlined';
import TodayOutlinedIcon from '@mui/icons-material/TodayOutlined';
import {
  Box,
  Button,
  Chip,
  Collapse,
  Container,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  IconButton,
  Paper,
  Skeleton,
  Stack,
  Switch,
  Typography,
  useMediaQuery,
} from '@mui/material';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { deleteMeal, fetchDailyDiary, setDayCompletion } from '../../services/meals/mealApiClient';
import { formatWholeNutritionAmount } from '../../utils/nutritionFormatting';
import { savedMealNutrientValues, savedNutrientValues } from '../../domain/nutrition';
import CalorieContributionChart from '../../components/nutrition/CalorieContributionChart';
import MacroBalance from '../../components/nutrition/MacroBalance';
import DiaryMealCard from '../../components/diary/DiaryMealCard';
import NutrientFooter from '../../components/nutrition/NutrientFooter';
import MealEditorDialog from '../../components/meal-editor/MealEditorDialog';
import PullToRefreshIndicator from '../../components/app-core/PullToRefreshIndicator';
import { usePageGestures } from '../../hooks/gestures/usePageGestures';

const emptyDiary = { meal_entries: [], totals: [] };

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

export default function DiaryPage({
  showSnackbar = () => {},
  gesturesEnabled = true,
  onOpenDrawer,
  drawerGestureRef,
}) {
  const isPhone = useMediaQuery((theme) => theme.breakpoints.down('sm'));
  const reduceMotion = useMediaQuery('(prefers-reduced-motion: reduce)');
  const [date, setDate] = useState(localDate);
  const [diary, setDiary] = useState(null);
  const [savingCompletion, setSavingCompletion] = useState(false);
  const [error, setError] = useState('');
  const loading = !diary && !error;
  const { meal_entries: entries, totals } = diary ?? emptyDiary;
  const [mealEditor, setMealEditor] = useState({ open: false, meal: null, launchMode: 'add' });
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState('');
  const [deleteDialog, setDeleteDialog] = useState({ open: false, meal: null });
  const dateControlRef = useRef(null);
  const selectedDateRef = useRef(date);
  const requestRef = useRef(null);
  const isSignedIn = Boolean(useSession().accessToken);
  const isCurrentSession = useSessionGuard();

  const loadDiary = useCallback(
    async ({ keepContent = false } = {}) => {
      if (!isSignedIn || !isCurrentSession() || selectedDateRef.current !== date) return;
      requestRef.current?.abort();
      const request = new AbortController();
      requestRef.current = request;
      const canPublish = () =>
        requestRef.current === request && !request.signal.aborted && isCurrentSession();
      if (!keepContent) setDiary(null);
      setError('');
      try {
        const result = await fetchDailyDiary(date, request.signal);
        if (canPublish()) setDiary(result);
      } catch (error) {
        if (canPublish()) setError(error.message);
      }
    },
    [date, isSignedIn, isCurrentSession],
  );

  useEffect(() => {
    void loadDiary();
    return () => requestRef.current?.abort();
  }, [loadDiary]);

  function selectDate(nextDate) {
    if (nextDate === selectedDateRef.current) return;
    selectedDateRef.current = nextDate;
    requestRef.current?.abort();
    setDiary(null);
    setDate(nextDate);
  }

  const refreshDiary = () => loadDiary({ keepContent: true });
  const { gestureRef, ...pull } = usePageGestures({
    active: isSignedIn,
    enabled: gesturesEnabled && !mealEditor.open && !deleteDialog.open,
    refreshEnabled: !loading && !savingCompletion,
    onOpenDrawer,
    drawerGestureRef,
    onRefresh: refreshDiary,
  });

  const savedFoodCount = entries.reduce((total, meal) => total + meal.meal_items.length, 0);
  const dailyNutrientValues = useMemo(() => savedNutrientValues(totals), [totals]);

  const meals = useMemo(
    () =>
      entries
        .toSorted((a, b) => Number(a.category === 'snack') - Number(b.category === 'snack'))
        .map((meal) => ({ meal, nutrients: savedMealNutrientValues(meal.meal_items) })),
    [entries],
  );
  const mealCalorieContributions = meals.map(({ meal, nutrients }) => ({
    ...nutrients,
    key: meal.id,
    name: meal.category === 'snack' ? 'Snacks' : meal.title,
  }));

  async function changeCompletion(event) {
    if (savingCompletion || !isCurrentSession()) return;
    const request = requestRef.current;
    request?.abort();
    setSavingCompletion(true);
    try {
      const complete = await setDayCompletion(date, event.target.checked);
      if (!isCurrentSession() || selectedDateRef.current !== date) return;
      if (requestRef.current !== request) {
        await refreshDiary();
        return;
      }
      setDiary((current) => ({ ...current, is_complete: complete }));
    } catch (error) {
      if (isCurrentSession() && selectedDateRef.current === date) {
        showSnackbar('error', error.message);
      }
    } finally {
      if (isCurrentSession()) setSavingCompletion(false);
    }
  }

  function openEditor(launchMode, meal = null) {
    const dailySnacks = entries.find((entry) => entry.category === 'snack');
    setMealEditor({ open: true, meal, launchMode, dailySnacks });
  }

  function editEntry(meal) {
    openEditor('edit', meal);
  }

  function confirmDeleteEntry(meal) {
    setDeleteError('');
    setDeleteDialog({ open: true, meal });
  }

  const deletionLabel = deleteDialog.meal?.category === 'snack' ? 'snacks' : 'meal';

  function cancelDelete() {
    if (deleting) return;
    setDeleteDialog((current) => ({ ...current, open: false }));
  }

  async function removeMeal() {
    if (!deleteDialog.open || deleting || !isCurrentSession()) return;
    setDeleting(true);
    setDeleteError('');
    try {
      await deleteMeal(deleteDialog.meal.id, deleteDialog.meal.updated_at);
      if (!isCurrentSession()) return;
      setDeleteDialog((current) => ({ ...current, open: false }));
      showSnackbar('success', `${deletionLabel === 'snacks' ? 'Snacks' : 'Meal'} deleted.`);
      await loadDiary();
    } catch (error) {
      if (!isCurrentSession()) return;
      if (error.status === 409 || error.status === 404) {
        setDeleteDialog((current) => ({ ...current, open: false }));
        showSnackbar(
          'warning',
          error.status === 409
            ? 'Entry changed. Review it before deleting.'
            : 'This entry is no longer available.',
        );
        await loadDiary();
        return;
      }
      setDeleteError(error.message || `Could not delete this ${deletionLabel}.`);
    } finally {
      if (isCurrentSession()) setDeleting(false);
    }
  }

  const dateParts = diaryDateParts(date);
  const isToday = date === localDate();

  return (
    <Box ref={gestureRef} className="atlas-contours" sx={{ minHeight: 'calc(100vh - 65px)' }}>
      <Container maxWidth="lg" sx={{ py: { xs: 2.5, sm: 4.5 } }}>
        <PullToRefreshIndicator {...pull} />
        <Collapse in={Boolean(error)} timeout={reduceMotion ? 0 : 160} unmountOnExit>
          <Box sx={{ mb: { xs: 2.5, sm: 3 } }}>
            <RequestStatus onRetry={refreshDiary}>{error}</RequestStatus>
          </Box>
        </Collapse>
        <Stack spacing={{ xs: 2.5, sm: 3 }}>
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
                data-page-gestures-ignore
                direction="row"
                spacing={0.75}
                sx={{
                  alignItems: 'center',
                  flexShrink: 0,
                  alignSelf: { xs: 'flex-start', sm: 'center' },
                }}
              >
                {!isPhone && (
                  <Box
                    data-testid="return-to-today-slot"
                    sx={{
                      width: 44,
                      height: 44,
                      flexShrink: 0,
                    }}
                  >
                    {!isToday && (
                      <IconButton
                        aria-label="return to today"
                        onClick={() => selectDate(localDate())}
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
                )}
                <Paper
                  ref={dateControlRef}
                  data-testid="diary-date-control"
                  variant="outlined"
                  sx={{
                    position: 'relative',
                    flexShrink: 0,
                    p: 0.375,
                    borderRadius: 'var(--atlas-radius-pill)',
                  }}
                >
                  <Stack direction="row" spacing={0.125} sx={{ alignItems: 'center' }}>
                    <IconButton
                      aria-label="previous day"
                      onClick={() => selectDate(shiftDate(date, -1))}
                      sx={{ width: 44, height: 44 }}
                    >
                      <ChevronLeftIcon />
                    </IconButton>
                    <DiaryDatePicker
                      controlRef={dateControlRef}
                      showTodayShortcut={isPhone}
                      date={date}
                      label={isToday ? 'Today' : compactDiaryDate(date)}
                      onSelect={selectDate}
                    />
                    <IconButton
                      aria-label="next day"
                      onClick={() => selectDate(shiftDate(date, 1))}
                      sx={{ width: 44, height: 44 }}
                    >
                      <ChevronRightIcon />
                    </IconButton>
                  </Stack>
                </Paper>
              </Stack>
            </Stack>
            {(diary || loading) && (
              <Paper
                role="group"
                aria-label="Daily nutrition totals"
                variant="outlined"
                sx={{
                  containerType: 'inline-size',
                  p: { xs: 2, sm: 2.5 },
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
                  <Box
                    sx={{
                      minWidth: 0,
                      p: { xs: 1.25, sm: 0 },
                      pr: { md: 2.5 },
                      pb: { sm: 1.5, md: 0 },
                      border: { xs: '1px solid var(--atlas-border)', sm: 0 },
                      borderRadius: { xs: 'var(--atlas-radius-surface)', sm: 0 },
                      borderRight: { md: '1px solid var(--atlas-border)' },
                      borderBottom: { sm: '1px solid var(--atlas-border)', md: 0 },
                    }}
                  >
                    <MacroBalance values={dailyNutrientValues} loading={loading} />
                  </Box>
                  <CalorieContributionChart
                    contributions={mealCalorieContributions}
                    loading={loading}
                    slim={isPhone}
                  />
                </Box>
                <NutrientFooter
                  id="daily-nutrition-details"
                  label="Additional daily nutrients"
                  values={dailyNutrientValues}
                  loading={loading}
                />
              </Paper>
            )}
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
                  {diary && (
                    <Stack direction="row" spacing={0.75}>
                      <Chip
                        size="small"
                        label={`${entries.length} ${entries.length === 1 ? 'entry' : 'entries'}`}
                        sx={{
                          bgcolor: 'var(--atlas-forest-soft)',
                          color: 'var(--atlas-forest-dark)',
                        }}
                      />
                      {!isPhone && (
                        <Chip
                          size="small"
                          label={`${savedFoodCount} saved foods`}
                          sx={{
                            bgcolor: 'var(--atlas-mineral-soft)',
                            color: 'var(--surface-text)',
                          }}
                        />
                      )}
                    </Stack>
                  )}
                </Stack>
                <Typography variant="body2" sx={{ mt: 0.25, color: 'var(--muted-text)' }}>
                  Calories, macros, and food details.
                </Typography>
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
                  onClick={() => openEditor('estimate')}
                  sx={isPhone ? { color: 'var(--atlas-persimmon-dark)' } : undefined}
                >
                  {isPhone ? 'AI estimate' : 'Map your Meal with AI'}
                </Button>
                <Button
                  name="add-meal"
                  variant="contained"
                  startIcon={<AddIcon />}
                  onClick={() => openEditor('add')}
                >
                  {isPhone ? 'Add manually' : 'Chart your Course Manually'}
                </Button>
              </Stack>
            </Stack>
            {loading && (
              <Stack spacing={1} aria-label="loading diary">
                {[0, 1, 2].map((value) => (
                  <Skeleton key={value} variant="rounded" height={68} />
                ))}
              </Stack>
            )}
            {diary && entries.length === 0 && (
              <Paper
                elevation={0}
                sx={{
                  display: { xs: 'flex', sm: 'block' },
                  alignItems: 'center',
                  gap: 1.5,
                  p: { xs: 1.75, sm: 4.5 },
                  textAlign: { xs: 'left', sm: 'center' },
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
            )}
            {entries.length > 0 && (
              <Stack spacing={1.25} aria-label="meal log">
                {meals.map(({ meal, nutrients }, index) => (
                  <DiaryMealCard
                    key={meal.id}
                    meal={meal}
                    mealNumber={index + 1}
                    nutrients={nutrients}
                    dailyCalories={Number(dailyNutrientValues.calories)}
                    compact={isPhone}
                    onEdit={editEntry}
                    onDelete={confirmDeleteEntry}
                  />
                ))}
              </Stack>
            )}
            {diary && (
              <Stack
                direction="row"
                sx={{
                  mt: 2,
                  pt: 1.5,
                  borderTop: '1px solid var(--atlas-border-strong)',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: 1,
                  flexWrap: 'wrap',
                }}
              >
                <Box>
                  <Typography variant="body2" sx={{ color: 'var(--muted-text)' }}>
                    Daily total
                  </Typography>
                  <Typography component="p" variant="h6">
                    {formatWholeNutritionAmount(entries.length ? dailyNutrientValues.calories : 0)}{' '}
                    kcal
                  </Typography>
                </Box>
                <FormControlLabel
                  label="Day complete"
                  labelPlacement="start"
                  sx={{ m: 0, minHeight: 44, gap: 0.5 }}
                  slotProps={{ typography: { variant: 'body2', sx: { fontWeight: 700 } } }}
                  control={
                    <Switch
                      name="day-complete"
                      checked={diary.is_complete === true}
                      disabled={savingCompletion}
                      onChange={changeCompletion}
                      slotProps={{ input: { role: 'switch' } }}
                      checkedIcon={<CheckIcon sx={{ fontSize: 20, p: '2px' }} />}
                      sx={{
                        width: 56,
                        height: 36,
                        p: '4px',
                        '& .MuiSwitch-switchBase': { p: '8px' },
                        '& .MuiSwitch-track': {
                          borderRadius: '14px',
                          bgcolor: 'var(--muted-text)',
                          opacity: 1,
                        },
                        '& .MuiSwitch-thumb, & .MuiSvgIcon-root': {
                          bgcolor: 'var(--surface-background)',
                          borderRadius: '50%',
                        },
                        '& .MuiSwitch-switchBase.Mui-checked + .MuiSwitch-track': {
                          bgcolor: 'var(--atlas-forest)',
                          opacity: 1,
                        },
                      }}
                    />
                  }
                />
              </Stack>
            )}
          </Box>
        </Stack>

        <MealEditorDialog
          date={date}
          meal={mealEditor.meal}
          dailySnacks={mealEditor.dailySnacks}
          onConflict={refreshDiary}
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
          open={deleteDialog.open}
          onClose={cancelDelete}
          aria-describedby="delete-meal-description"
          sx={{
            '& .MuiDialog-paper': {
              bgcolor: 'var(--surface-background)',
              border: '1px solid var(--atlas-border-strong)',
            },
          }}
        >
          <DialogTitle>Delete {deleteDialog.meal?.title}?</DialogTitle>
          <DialogContent>
            <Typography id="delete-meal-description" sx={{ mb: deleteError ? 2 : 0 }}>
              This removes {deletionLabel === 'snacks' ? 'all snacks' : 'the meal'} from{' '}
              {dateParts.weekday}, {dateParts.date}. This cannot be undone.
            </Typography>
            {deleteError && <RequestStatus error>{deleteError}</RequestStatus>}
          </DialogContent>
          <DialogActions>
            <Button onClick={cancelDelete} disabled={deleting}>
              Cancel
            </Button>
            <Button color="error" variant="contained" disabled={deleting} onClick={removeMeal}>
              {deleting ? 'Deleting…' : deleteError ? 'Retry' : `Delete ${deletionLabel}`}
            </Button>
          </DialogActions>
        </Dialog>
      </Container>
    </Box>
  );
}
