import useSession, { useSessionGuard } from '../../hooks/authentication/useSession';
import AutoAwesomeIcon from '@mui/icons-material/AutoAwesome';
import ArrowForwardIcon from '@mui/icons-material/ArrowForward';
import CalendarTodayOutlinedIcon from '@mui/icons-material/CalendarTodayOutlined';
import CheckIcon from '@mui/icons-material/Check';
import RestaurantMenuOutlinedIcon from '@mui/icons-material/RestaurantMenuOutlined';
import SendIcon from '@mui/icons-material/Send';
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  Collapse,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Stack,
  Tab,
  Tabs,
  TextField,
  Typography,
  useMediaQuery,
} from '@mui/material';
import { useEffect, useMemo, useRef, useState } from 'react';
import {
  acceptMealProposal,
  adjustMeal,
  createDraftAdjustment,
  createMealFromDraft,
  createMealProposal,
  fetchDailyDiary,
  followUpMealProposal,
  updateMealFromDraft,
  updateMealProposal,
} from '../../services/meals/mealApiClient';
import {
  catalogFoodToMealItem,
  changeMealItemPortion,
  changeMealPortionValue,
  mealItemToProposalItem,
  proposalItemToMealItem,
  removeMealItemFromTree,
  savedMealItemToEditableMealItem,
  undoMealItemRemoval,
} from '../../domain/meal-item';
import { randomMealEstimateExample } from '../../mealEstimateExamples';
import AppSnackbar, { useSnackbarState } from '../app-core/AppSnackbar';
import Calendar from '../app-core/Calendar';
import MealItemEditorList from './MealItemEditorList';
import MacroBalance from '../nutrition/MacroBalance';
import NutrientFooter from '../nutrition/NutrientFooter';
import NutritionSourceDetails from '../nutrition/NutritionSourceDetails';
import { mealProvenanceLabel } from '../nutrition/nutritionPresentation';
import FoodCatalogPicker from './FoodCatalogPicker';
import { mealNutrientValues, NUTRIENT_FIELDS } from '../../domain/nutrition';
import { formatWholeNutritionAmount } from '../../utils/nutritionFormatting';
import styles from './MealEditorDialog.module.css';

const mealDraftFingerprint = ({ title, notes, entryDate, category, items }) =>
  JSON.stringify({
    title,
    notes,
    entryDate,
    category,
    items,
  });

export default function MealEditorDialog({
  date,
  meal,
  dailySnacks,
  open,
  launchMode,
  onClose,
  onSaved,
  onConflict,
}) {
  const narrow = useMediaQuery((theme) => theme.breakpoints.down('md'));
  const [pane, setPane] = useState(meal ? 'draft' : 'catalog');
  const [foodMode, setFoodMode] = useState('catalog');
  const creatingFood = foodMode !== 'catalog';
  const [dateNotesOpen, setDateNotesOpen] = useState(false);
  const [aiOpen, setAiOpen] = useState(false);
  const draftTabRef = useRef(null);
  const draftPaneRef = useRef(null);
  const undoButtonRef = useRef(null);
  const { showSnackbar, hideSnackbar, snackbar } = useSnackbarState();
  const { version: sessionVersion } = useSession();
  const isCurrentSession = useSessionGuard();
  const [estimateDescription, setEstimateDescription] = useState('');
  const [estimatePlaceholder, setEstimatePlaceholder] = useState(randomMealEstimateExample);
  const [estimating, setEstimating] = useState(false);
  const [title, setTitle] = useState('');
  const [notes, setNotes] = useState('');
  const [entryDate, setEntryDate] = useState(date);
  const [category, setCategory] = useState('meal');
  const entryLabel = category === 'snack' ? 'Snack' : 'Meal';
  const [snacksByDate, setSnacksByDate] = useState({});
  const [snackNotes, setSnackNotes] = useState({});
  const [snackLoadError, setSnackLoadError] = useState('');
  const checkingSnacks = Boolean(
    open && category === 'snack' && entryDate && !Object.hasOwn(snacksByDate, entryDate),
  );
  const target = category === 'snack' ? snacksByDate[entryDate] : null;
  const addingToSnacks = target && target.id !== meal?.id;
  const entryTitle = addingToSnacks ? target.title : title;
  const entryNotes = addingToSnacks
    ? (snackNotes[entryDate] ?? [target.notes, notes].filter(Boolean).join('\n\n'))
    : notes;
  const noteLength = Array.from(entryNotes.trim()).length;
  const notesTooLong = noteLength > 2000;
  const [draftItems, setDraftItems] = useState([]);
  const [lastRemoval, setLastRemoval] = useState(null);
  const [portionPreview, setPortionPreview] = useState(null);
  // Compute every keystroke from the committed recipe. A transient zero must
  // not erase ingredient nutrition while the user is replacing its calories.
  const items = useMemo(
    () => (portionPreview ? changeMealPortionValue(draftItems, portionPreview) : draftItems),
    [draftItems, portionPreview],
  );
  const nutrition = useMemo(() => mealNutrientValues(items, NUTRIENT_FIELDS), [items]);
  const [proposalId, setProposalId] = useState(null);
  const [proposalContext, setProposalContext] = useState(null);
  const [adjustment, setAdjustment] = useState('');
  const [adjustmentBusy, setAdjustmentBusy] = useState(false);
  const [adjustmentFeedback, setAdjustmentFeedback] = useState(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [discardOpen, setDiscardOpen] = useState(false);
  const [baselineFingerprint, setBaselineFingerprint] = useState('');

  useEffect(() => {
    hideSnackbar();
    if (!open) return;
    const initialTitle = meal?.title ?? '';
    const initialNotes = meal?.notes ?? '';
    const initialDate = meal?.entry_date ?? date;
    const initialCategory = meal?.category ?? 'meal';
    const initialItems = meal ? meal.meal_items.map(savedMealItemToEditableMealItem) : [];
    setPane(meal ? 'draft' : 'catalog');
    setFoodMode('catalog');
    setDateNotesOpen(false);
    setAiOpen(false);
    setEstimateDescription('');
    setEstimating(false);
    setTitle(initialTitle);
    setNotes(initialNotes);
    setSnacksByDate({ [date]: dailySnacks });
    setSnackNotes({});
    setSnackLoadError('');
    setEntryDate(initialDate);
    setCategory(initialCategory);
    setDraftItems(initialItems);
    setLastRemoval(null);
    setPortionPreview(null);
    setProposalId(null);
    setProposalContext(null);
    setAdjustment('');
    setAdjustmentBusy(false);
    setAdjustmentFeedback(null);
    setBaselineFingerprint(
      mealDraftFingerprint({
        title: initialTitle,
        notes: initialNotes,
        entryDate: initialDate,
        category: initialCategory,
        items: initialItems,
      }),
    );
    setError('');
    setDiscardOpen(false);
    if (launchMode === 'estimate' && !meal) {
      setEstimatePlaceholder(randomMealEstimateExample());
    }
  }, [dailySnacks, date, hideSnackbar, launchMode, meal, open, sessionVersion]);

  useEffect(() => {
    if (!checkingSnacks) return;
    const controller = new AbortController();
    setSnackLoadError('');
    fetchDailyDiary(entryDate, controller.signal)
      .then(({ meal_entries }) => {
        if (controller.signal.aborted) return;
        const snacks = meal_entries.find((entry) => entry.category === 'snack');
        setSnacksByDate((current) => ({ ...current, [entryDate]: snacks }));
      })
      .catch((error) => {
        if (!controller.signal.aborted) setSnackLoadError(error.message);
      });
    return () => controller.abort();
  }, [checkingSnacks, entryDate]);

  useEffect(() => {
    if (lastRemoval && !lastRemoval.trigger?.isConnected) {
      undoButtonRef.current?.focus({ preventScroll: true });
    }
  }, [lastRemoval]);

  const createEstimate = async () => {
    if (!isCurrentSession()) return;
    const request = estimateDescription.trim();
    if (!request) {
      setError('Describe the meal you want to estimate.');
      return;
    }
    setEstimating(true);
    setError('');
    try {
      const proposal = await createMealProposal({
        original_description: request,
        entry_date: date,
      });
      if (!isCurrentSession()) return;
      const proposalTitle = proposal.title ?? '';
      const proposalNotes = proposal.notes ?? '';
      const proposalDate = proposal.entry_date ?? date;
      const proposalCategory = proposal.category ?? 'meal';
      const proposalItems = proposal.meal_items?.map(proposalItemToMealItem) ?? [];
      setTitle(proposalTitle);
      setNotes(proposalNotes);
      setEntryDate(proposalDate);
      setCategory(proposalCategory);
      setDraftItems(proposalItems);
      setLastRemoval(null);
      setPane('draft');
      setProposalId(proposal.id);
      setProposalContext({
        estimation_provider: proposal.estimation_provider,
        estimation_method: proposal.estimation_method,
        confidence_score: proposal.confidence_score,
      });
      setBaselineFingerprint(
        mealDraftFingerprint({
          title: proposalTitle,
          notes: proposalNotes,
          entryDate: proposalDate,
          category: proposalCategory,
          items: proposalItems,
        }),
      );
    } catch (error) {
      setError(error.message);
    } finally {
      setEstimating(false);
    }
  };

  const addFood = (food) => {
    if (lastRemoval?.catalogId != null && String(lastRemoval.catalogId) === String(food.id)) {
      setLastRemoval(null);
    }
    setDraftItems((current) => [...current, catalogFoodToMealItem(food)]);
    if (creatingFood) setPane('draft');
    showSnackbar('success', `${food.name} added to meal.`);
  };

  const editPortion = (edit, commit = false) => {
    if (commit && edit) setDraftItems((current) => changeMealPortionValue(current, edit));
    setPortionPreview(commit ? null : edit);
  };

  const changePortion = (key, portionKey) => {
    setDraftItems((current) => changeMealItemPortion(current, key, portionKey));
  };

  const removeItem = (item) => {
    hideSnackbar();
    const after = removeMealItemFromTree(draftItems, item.key);
    const catalogId = draftItems.find((root) => root.key === item.key)?.food_item_id;
    const trigger = document.activeElement?.closest('button');
    setLastRemoval({ item, catalogId, before: draftItems, after, trigger });
    setDraftItems(after);
  };

  const undoRemoval = () => {
    const { item, before, after, trigger } = lastRemoval;
    setDraftItems((current) => undoMealItemRemoval(current, before, after));
    setLastRemoval(null);
    showSnackbar('success', `${item.name} restored.`);
    requestAnimationFrame(() => {
      const pane = draftPaneRef.current;
      if (!pane) return;
      if (trigger?.isConnected && !trigger.closest('[hidden]')) {
        trigger.focus({ preventScroll: true });
        return;
      }
      if (pane.hidden) {
        pane
          .closest('[role="dialog"]')
          ?.querySelector('[role="tab"][aria-selected="true"]')
          ?.focus({ preventScroll: true });
        return;
      }
      const row = Array.from(pane.querySelectorAll('[data-meal-item-key]')).find(
        (node) => node.dataset.mealItemKey === String(item.key),
      );
      const target =
        row?.querySelector('[data-meal-edit-details]') ??
        pane.querySelector('[aria-current="page"]');
      target?.focus({ preventScroll: true });
    });
  };

  const applyAdjustment = async () => {
    if (!isCurrentSession()) return;
    if (!entryDate) {
      setDateNotesOpen(true);
      return;
    }
    const request = adjustment.trim();
    if (!request) {
      setAdjustmentFeedback({
        severity: 'warning',
        message: 'Describe what you want to add, remove, or correct.',
      });
      return;
    }
    setAdjustmentBusy(true);
    setError('');
    setAdjustmentFeedback(null);
    try {
      const draft = {
        entry_date: entryDate,
        category,
        title: entryTitle.trim(),
        notes: notes.trim(),
        meal_items: items.map(mealItemToProposalItem),
      };
      let result;
      if (meal) {
        result = await adjustMeal(meal.id, { change_request: request, ...draft });
      } else if (proposalId) {
        result = await followUpMealProposal(proposalId, { change_request: request, ...draft });
      } else {
        result = await createDraftAdjustment({ change_request: request, ...draft });
      }
      if (!isCurrentSession()) return;
      const updatedProposal = result.proposal;
      if (!meal) {
        setProposalId(updatedProposal.id);
      }
      if (result.applied) {
        hideSnackbar();
        setTitle(updatedProposal.title);
        if (updatedProposal.notes !== undefined) setNotes(updatedProposal.notes || '');
        if (updatedProposal.entry_date) setEntryDate(updatedProposal.entry_date);
        if (updatedProposal.category) setCategory(updatedProposal.category);
        setDraftItems(updatedProposal.meal_items.map(proposalItemToMealItem));
        setLastRemoval(null);
        setProposalContext({
          estimation_provider: updatedProposal.estimation_provider,
          estimation_method: updatedProposal.estimation_method,
          confidence_score: updatedProposal.confidence_score,
        });
        setAdjustment('');
        setAdjustmentFeedback({ severity: 'success', message: result.change_summary });
      } else {
        setAdjustmentFeedback({ severity: 'warning', message: result.change_summary });
      }
    } catch (error) {
      setAdjustmentFeedback({ severity: 'error', message: error.message });
    } finally {
      setAdjustmentBusy(false);
    }
  };

  const currentFingerprint = mealDraftFingerprint({
    title,
    notes: entryNotes,
    entryDate,
    category,
    items,
  });
  const hasUnsavedChanges = Boolean(
    baselineFingerprint && currentFingerprint !== baselineFingerprint,
  );
  const requestClose = () => {
    if (hasUnsavedChanges) {
      setDiscardOpen(true);
    } else {
      onClose();
    }
  };

  const save = async () => {
    if (!isCurrentSession()) return;
    hideSnackbar();
    if (!entryDate || !items.length) {
      if (!entryDate) setDateNotesOpen(true);
      setError('Choose a date and add at least one food.');
      return;
    }
    if (checkingSnacks) return;
    if (notesTooLong) {
      setDateNotesOpen(true);
      setError('Shorten the notes to 2,000 characters.');
      return;
    }
    if ((meal || proposalId) && !entryTitle.trim()) {
      setError(`Enter a ${entryLabel.toLowerCase()} title before saving.`);
      return;
    }
    if (
      items.some((item) => !Number.isFinite(Number(item.servings)) || Number(item.servings) <= 0)
    ) {
      setError('Each meal item needs a quantity greater than zero.');
      return;
    }
    setSaving(true);
    setError('');
    try {
      const review =
        category === 'snack' && (!target || addingToSnacks)
          ? { expected_snacks_updated_at: target?.updated_at ?? null }
          : null;
      if (proposalId) {
        await updateMealProposal(proposalId, {
          title: entryTitle.trim(),
          notes: entryNotes.trim(),
          entry_date: entryDate,
          category,
          meal_items: items.map(mealItemToProposalItem),
        });
        if (!isCurrentSession()) return;
        if (review) await acceptMealProposal(proposalId, review);
        else await acceptMealProposal(proposalId);
        if (isCurrentSession()) onSaved(`${entryLabel} added.`);
        return;
      }
      const payload = {
        ...review,
        entry_date: entryDate,
        category,
        title: entryTitle.trim(),
        notes: entryNotes.trim(),
        meal_items: items.map(mealItemToProposalItem),
      };
      if (meal)
        await updateMealFromDraft(meal.id, { ...payload, expected_updated_at: meal.updated_at });
      else await createMealFromDraft(payload);
      if (isCurrentSession()) onSaved(`${entryLabel} ${meal ? 'updated' : 'added'}.`);
    } catch (error) {
      if (!isCurrentSession()) return;
      setError(error.message);
      if (error.status === 409) onConflict?.();
    } finally {
      setSaving(false);
    }
  };

  const isEstimateStep = launchMode === 'estimate' && !meal && !proposalId;
  const headerTitle = isEstimateStep
    ? 'Map it with AI'
    : meal
      ? `Edit ${meal.category === 'snack' ? 'snacks' : 'meal'}`
      : 'Map Your Meal';
  const HeaderIcon =
    isEstimateStep || proposalContext ? AutoAwesomeIcon : RestaurantMenuOutlinedIcon;
  const estimate = proposalContext ?? meal?.estimate_source;
  const busy = estimating || saving || adjustmentBusy || foodMode === 'saving';
  const reviewing = narrow && pane === 'catalog' && !isEstimateStep;
  const foodCount = `${items.length} ${items.length === 1 ? 'food' : 'foods'}`;

  return (
    <>
      <Dialog
        open={open}
        onClose={busy ? undefined : creatingFood ? () => setFoodMode('catalog') : requestClose}
        fullScreen={narrow}
        maxWidth={false}
        aria-labelledby="map-your-meal-header-title"
        slotProps={{
          paper: {
            className: isEstimateStep
              ? `${styles.mealEditor} ${styles.mealEditorEstimate}`
              : styles.mealEditor,
            'data-editing': meal ? true : undefined,
          },
        }}
      >
        <header className={styles.mealEditorHeader}>
          <Box className={styles.mealEditorMark}>
            <HeaderIcon fontSize="small" />
          </Box>
          <Typography id="map-your-meal-header-title" component="h2" variant="h4">
            {headerTitle}
          </Typography>
        </header>
        {narrow && !isEstimateStep && (
          <Tabs
            className={styles.mealEditorTabs}
            value={pane}
            variant="fullWidth"
            aria-label="Meal editor"
            onChange={(_, value) => setPane(value)}
          >
            <Tab
              value="catalog"
              id="meal-catalog-tab"
              aria-controls="meal-catalog-pane"
              label={creatingFood ? 'Create food' : 'Find food'}
            />
            <Tab
              value="draft"
              ref={draftTabRef}
              id="meal-draft-tab"
              aria-controls="meal-draft-pane"
              label={`Your ${entryLabel.toLowerCase()} (${items.length})`}
            />
          </Tabs>
        )}
        <DialogContent className={styles.mealEditorBody}>
          {isEstimateStep ? (
            <Stack spacing={2} className={styles.mealEditorEstimatePrompt}>
              <TextField
                label="Describe what you ate"
                value={estimateDescription}
                onChange={(event) => setEstimateDescription(event.target.value)}
                placeholder={estimatePlaceholder}
                multiline
                minRows={3}
                autoFocus
              />
              <Typography variant="body2" color="text.secondary">
                MacroMapper checks your visible food catalog first. Matched foods use their existing
                nutrition data, while unmatched foods are estimated by GPT with web sources and
                remain editable before saving.
              </Typography>
              {estimating && (
                <Typography role="status" variant="body2" color="text.secondary">
                  Estimation can take up to two minutes. Keep this dialog open while we check
                  sources.
                </Typography>
              )}
            </Stack>
          ) : (
            <div className={styles.mealEditorColumns}>
              <div
                id="meal-catalog-pane"
                className={styles.mealEditorPane}
                role={narrow ? 'tabpanel' : undefined}
                aria-labelledby={narrow ? 'meal-catalog-tab' : undefined}
                hidden={narrow && pane !== 'catalog'}
              >
                <FoodCatalogPicker
                  open={open}
                  mode={foodMode}
                  onModeChange={setFoodMode}
                  disabled={busy}
                  mealItems={items}
                  focusSearchOnOpen={!meal && launchMode === 'add'}
                  onAddFood={addFood}
                  onRemoveFood={removeItem}
                />
              </div>
              <div
                id="meal-draft-pane"
                ref={draftPaneRef}
                className={`${styles.mealEditorPane} ${styles.mealEditorDraft}`}
                role={narrow ? 'tabpanel' : undefined}
                aria-labelledby={narrow ? 'meal-draft-tab' : undefined}
                hidden={narrow && pane !== 'draft'}
              >
                <section aria-labelledby="meal-identity-heading">
                  <div className={styles.mealEditorSectionTitle}>
                    <Typography id="meal-identity-heading" component="h3" variant="h5">
                      Your {entryLabel.toLowerCase()}
                    </Typography>
                    <Chip size="small" label={foodCount} className={styles.mealEditorCount} />
                  </div>
                  <Stack direction="row" spacing={1}>
                    <TextField
                      label={`${entryLabel} title`}
                      size="small"
                      value={entryTitle}
                      disabled={Boolean(addingToSnacks)}
                      fullWidth
                      onChange={(event) => setTitle(event.target.value)}
                      required={Boolean(meal || proposalId)}
                      placeholder={
                        meal || proposalId ? undefined : 'Optional · named automatically'
                      }
                      slotProps={{ inputLabel: { shrink: true } }}
                    />
                    <TextField
                      id="meal-entry-category"
                      label="Entry type"
                      size="small"
                      select
                      value={category}
                      onChange={(event) => setCategory(event.target.value)}
                      slotProps={{ select: { native: true } }}
                      sx={{ flexShrink: 0, minWidth: '6.5rem' }}
                    >
                      <option value="meal">Meal</option>
                      <option value="snack">Snack</option>
                    </TextField>
                  </Stack>
                  {checkingSnacks &&
                    (snackLoadError ? (
                      <Alert severity="error">{snackLoadError}</Alert>
                    ) : (
                      <Typography variant="body2">Loading snack notes...</Typography>
                    ))}
                  {addingToSnacks && (
                    <Typography variant="body2" color="text.secondary" sx={{ mt: 0.75 }}>
                      These foods will join the day's Snacks entry.
                    </Typography>
                  )}
                  {(meal || proposalContext) && (
                    <NutritionSourceDetails
                      label="Meal source details"
                      provenanceLabel={mealProvenanceLabel(estimate)}
                      estimationProvider={estimate?.estimation_provider}
                      confidence={
                        proposalContext ? proposalContext.confidence_score : meal.confidence_score
                      }
                    />
                  )}
                </section>
                <section aria-label="Meal macro breakdown" className={styles.mealEditorNutrition}>
                  <MacroBalance values={nutrition} />
                  <NutrientFooter values={nutrition} label="Additional meal nutrients" />
                </section>
                <MealItemEditorList
                  items={items}
                  mealTotals={nutrition}
                  onEditPortion={editPortion}
                  onPortionChange={changePortion}
                  onRemove={removeItem}
                />
                <section
                  aria-label="Date, notes and AI adjustments"
                  className={styles.mealEditorTools}
                >
                  <div className={styles.mealEditorToolActions}>
                    <Button
                      className={styles.mealEditorDisclosure}
                      aria-label="Date & notes"
                      aria-expanded={dateNotesOpen}
                      aria-controls="meal-date-notes"
                      startIcon={<CalendarTodayOutlinedIcon />}
                      onClick={() => setDateNotesOpen((open) => !open)}
                    >
                      Date &amp; notes
                      {entryDate ? (
                        <time dateTime={entryDate} className={styles.mealEditorToolDate}>
                          {new Date(`${entryDate}T12:00:00`).toLocaleDateString(undefined, {
                            month: 'short',
                            day: 'numeric',
                          })}
                        </time>
                      ) : (
                        <span className={styles.mealEditorToolDate}>Date required</span>
                      )}
                    </Button>
                    <Button
                      className={styles.mealEditorDisclosure}
                      startIcon={<AutoAwesomeIcon />}
                      aria-expanded={aiOpen}
                      aria-controls="meal-ai-adjustment"
                      onClick={() => setAiOpen((value) => !value)}
                    >
                      Adjust with AI
                    </Button>
                  </div>
                  <div id="meal-date-notes">
                    <Collapse in={dateNotesOpen} mountOnEnter>
                      <Stack spacing={1.5} sx={{ pt: 0.75, pb: 1.5 }}>
                        <Calendar
                          label="Date"
                          value={entryDate}
                          onChange={setEntryDate}
                          onInvalidDate={() => setEntryDate(null)}
                          textFieldProps={
                            !entryDate
                              ? { error: true, helperText: 'Enter a valid meal date.' }
                              : undefined
                          }
                          required
                        />
                        <TextField
                          label="Notes (optional)"
                          value={entryNotes}
                          disabled={checkingSnacks}
                          error={notesTooLong}
                          helperText={
                            category === 'snack' || notesTooLong
                              ? `${noteLength.toLocaleString('en-US')} / 2,000`
                              : undefined
                          }
                          onChange={(event) => {
                            const value = event.target.value;
                            if (addingToSnacks)
                              setSnackNotes((current) => ({ ...current, [entryDate]: value }));
                            else setNotes(value);
                          }}
                          size="small"
                          multiline
                          minRows={2}
                        />
                      </Stack>
                    </Collapse>
                  </div>
                  <div id="meal-ai-adjustment">
                    <Collapse in={aiOpen} unmountOnExit>
                      <Stack spacing={1} sx={{ py: 1 }}>
                        <TextField
                          label="Describe an AI adjustment"
                          value={adjustment}
                          onChange={(event) => {
                            setAdjustment(event.target.value);
                            setAdjustmentFeedback(null);
                          }}
                          onKeyDown={(event) => {
                            if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
                              event.preventDefault();
                              if (!adjustmentBusy) applyAdjustment();
                            }
                          }}
                          placeholder="Add a medium chocolate milkshake"
                          multiline
                          minRows={1}
                          maxRows={3}
                          size="small"
                          slotProps={{ htmlInput: { maxLength: 500 } }}
                          disabled={adjustmentBusy || creatingFood}
                          fullWidth
                        />
                        <Button
                          variant="outlined"
                          color="secondary"
                          startIcon={
                            adjustmentBusy ? (
                              <CircularProgress size={16} color="inherit" />
                            ) : (
                              <SendIcon />
                            )
                          }
                          onClick={applyAdjustment}
                          disabled={
                            adjustmentBusy || creatingFood || !adjustment.trim() || !entryDate
                          }
                          sx={{ alignSelf: 'flex-start' }}
                        >
                          {adjustmentBusy ? 'Adjusting…' : 'Apply adjustment'}
                        </Button>
                        {adjustmentFeedback && (
                          <Alert severity={adjustmentFeedback.severity}>
                            {adjustmentFeedback.message}
                          </Alert>
                        )}
                      </Stack>
                    </Collapse>
                  </div>
                </section>
              </div>
            </div>
          )}
        </DialogContent>
        {snackbar}
        {lastRemoval && (
          <AppSnackbar
            open
            severity="info"
            duration={null}
            message={`${lastRemoval.item.name} removed.`}
            action={
              <Button ref={undoButtonRef} size="small" onClick={undoRemoval} disabled={busy}>
                Undo
              </Button>
            }
          />
        )}
        {error && (
          <Alert severity="error" sx={{ mx: 2, my: 0.5 }}>
            {error}
          </Alert>
        )}
        {!creatingFood && (
          <DialogActions className={styles.mealEditorFooter} disableSpacing>
            {!isEstimateStep && (
              <Box className={styles.mealEditorTotal}>
                <Typography variant="body2" className="numeric-data" sx={{ fontWeight: 750 }}>
                  {formatWholeNutritionAmount(nutrition.calories)} kcal
                </Typography>
                <Typography variant="caption" color="text.secondary">
                  {foodCount}
                </Typography>
              </Box>
            )}
            <Button onClick={requestClose} disabled={busy}>
              Cancel
            </Button>
            {isEstimateStep ? (
              <Button
                variant="contained"
                color="secondary"
                onClick={createEstimate}
                disabled={busy}
              >
                {estimating ? 'Estimating…' : 'Create estimate'}
              </Button>
            ) : reviewing ? (
              <Button
                variant="contained"
                endIcon={<ArrowForwardIcon />}
                onClick={() => {
                  setPane('draft');
                  draftTabRef.current?.focus();
                }}
              >
                Review meal
              </Button>
            ) : (
              <Button
                variant="contained"
                startIcon={<CheckIcon />}
                onClick={save}
                disabled={busy || checkingSnacks || !items.length || !entryDate}
              >
                {saving ? 'Saving…' : meal ? 'Save changes' : `Save ${entryLabel.toLowerCase()}`}
              </Button>
            )}
          </DialogActions>
        )}
      </Dialog>
      <Dialog
        open={discardOpen}
        onClose={() => setDiscardOpen(false)}
        aria-labelledby="discard-meal-title"
      >
        <DialogTitle id="discard-meal-title">Discard meal changes?</DialogTitle>
        <DialogContent>
          <Typography>Your meal draft will be lost if you close the builder.</Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDiscardOpen(false)}>Keep editing</Button>
          <Button
            color="secondary"
            onClick={() => {
              setDiscardOpen(false);
              onClose();
            }}
          >
            Discard changes
          </Button>
        </DialogActions>
      </Dialog>
    </>
  );
}
