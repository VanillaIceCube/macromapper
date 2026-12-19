import useSession, { useSessionGuard } from '../../hooks/authentication/useSession';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import AddIcon from '@mui/icons-material/Add';
import SearchIcon from '@mui/icons-material/Search';
import TuneIcon from '@mui/icons-material/Tune';
import {
  Box,
  Alert,
  Button,
  Chip,
  CircularProgress,
  Collapse,
  IconButton,
  InputAdornment,
  List,
  MenuItem,
  Paper,
  Skeleton,
  Stack,
  TextField,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from '@mui/material';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { searchFoods } from '../../services/meals/mealApiClient';
import { foodProvenanceLabels } from '../nutrition/nutritionPresentation';
import RequestStatus from '../app-core/RequestStatus';
import CatalogFoodCard from './CatalogFoodCard';
import FoodCreationForm from '../foods/FoodCreationForm';
import { newFood } from '../../domain/food/foodDraft';
import editorStyles from './MealEditorDialog.module.css';

const catalogPageSize = 20;
const catalogFilterDefaults = {
  visibility: 'all',
  origin: 'all',
  producer: '',
  holistic_provenance: 'all',
};
const defaultCatalogFilters = { ...catalogFilterDefaults, query: '', sort: 'recommended' };
const newestFoodsFirst = '-created_at,-id';
const catalogOrdering = {
  name: 'name,id',
  recent: newestFoodsFirst,
  logged: '-has_logged,-last_logged_on,name,id',
};

const catalogVisibilityOptions = [
  { value: 'all', label: 'All' },
  { value: 'private', label: 'Private' },
  { value: 'public', label: 'Public' },
];
const catalogOriginOptions = [
  { value: 'generic', label: 'Common' },
  { value: 'branded', label: 'Branded' },
  { value: 'restaurant', label: 'Restaurant' },
  { value: 'homemade', label: 'Homemade' },
];
const catalogSortOptions = [
  { value: 'recommended', label: 'Recommended' },
  { value: 'recent', label: 'Recently added' },
  { value: 'logged', label: 'Recently logged' },
  { value: 'name', label: 'Alphabetically' },
];

function hasCatalogFilters({ visibility, origin, producer, holistic_provenance: provenance }) {
  return (
    visibility !== 'all' || origin !== 'all' || Boolean(producer.trim()) || provenance !== 'all'
  );
}

function showsRecentFoods(filters) {
  return (
    !filters.query.trim() &&
    !hasCatalogFilters(filters) &&
    (filters.sort === 'recommended' || filters.sort === 'recent')
  );
}

export default function FoodCatalogPicker({
  open,
  mealItems = [],
  mine = false,
  mode = 'catalog',
  onModeChange,
  disabled,
  focusSearchOnOpen,
  onAddFood,
  onRemoveFood,
}) {
  const isSignedIn = Boolean(useSession().accessToken);
  const isCurrentSession = useSessionGuard();
  const [draftFilters, setDraftFilters] = useState(defaultCatalogFilters);
  const [foodDraft, setFoodDraft] = useState(null);
  const [notice, setNotice] = useState('');
  const [appliedFilters, setAppliedFilters] = useState(null);
  const [catalogFiltersOpen, setCatalogFiltersOpen] = useState(false);
  const [catalogError, setCatalogError] = useState(null);
  const [foods, setFoods] = useState([]);
  const [catalogLoading, setCatalogLoading] = useState(null);
  const [nextPageOffset, setNextPageOffset] = useState(null);
  const [catalogDetailFoodIds, setCatalogDetailFoodIds] = useState(() => new Set());
  const catalogSearchRef = useRef(null);
  const catalogRequestIdRef = useRef(0);
  const searchTimerRef = useRef(null);
  const selectedFoods = useMemo(
    () =>
      new Map(
        mealItems
          .filter((item) => item.food_item_id != null)
          .map((item) => [String(item.food_item_id), item]),
      ),
    [mealItems],
  );
  const filtersInUse = appliedFilters ?? defaultCatalogFilters;
  const { origin, producer, holistic_provenance: provenance } = filtersInUse;
  const activeFilters = [];
  if (origin !== 'all') {
    const option = catalogOriginOptions.find((option) => option.value === origin);
    activeFilters.push({ key: 'origin', label: `Origin: ${option?.label ?? origin}` });
  }
  if (producer.trim())
    activeFilters.push({ key: 'producer', label: `Producer: ${producer.trim()}` });
  if (provenance !== 'all') {
    activeFilters.push({
      key: 'holistic_provenance',
      label: foodProvenanceLabels[provenance] ?? provenance,
    });
  }
  const showingRecentFoods = appliedFilters !== null && showsRecentFoods(appliedFilters);
  const searching = catalogLoading === 'search';
  const loadingMoreFoods = catalogLoading === 'more';
  const catalogHasMore = nextPageOffset !== null;

  const loadCatalogPage = useCallback(
    async (filters, offset = 0) => {
      window.clearTimeout(searchTimerRef.current);
      if (!isSignedIn || !isCurrentSession()) return;
      const requestId = ++catalogRequestIdRef.current;
      const isLatestRequest = () => isCurrentSession() && requestId === catalogRequestIdRef.current;
      const append = offset > 0;
      const recent = showsRecentFoods(filters);
      const query = filters.query.trim();
      const producer = filters.producer.trim();
      const fallbackError = recent
        ? 'Could not load recent catalog foods.'
        : 'Could not search the food catalog.';

      setCatalogLoading(append ? 'more' : 'search');
      if (!append) setAppliedFilters(filters);
      setCatalogError(null);

      const showLoadError = (message) => {
        if (!isLatestRequest()) return;
        if (!append) {
          setFoods([]);
          setNextPageOffset(null);
        }
        setCatalogError({ message, filters, offset });
      };

      const options = {
        ...(mine && { mine: true }),
        limit: catalogPageSize + 1,
        offset,
        ordering: catalogOrdering[filters.sort] ?? (query ? 'relevance,name,id' : newestFoodsFirst),
      };
      if (filters.visibility !== 'all') options.visibility = filters.visibility;
      if (filters.origin !== 'all') options.origin = filters.origin;
      if (producer) options.producer = producer;
      if (filters.holistic_provenance !== 'all')
        options.holistic_provenance = filters.holistic_provenance;

      try {
        const results = await searchFoods(query, options);
        if (!isLatestRequest()) return;
        const page = results.slice(0, catalogPageSize);
        setFoods((current) => {
          if (!append) return page;
          const loadedIds = new Set(current.map((food) => String(food.id)));
          return [...current, ...page.filter((food) => !loadedIds.has(String(food.id)))];
        });
        setNextPageOffset(results.length > catalogPageSize ? offset + page.length : null);
      } catch (error) {
        showLoadError(error.message || fallbackError);
      } finally {
        if (isLatestRequest()) setCatalogLoading(null);
      }
    },
    [isSignedIn, isCurrentSession, mine],
  );

  const updateDraftFilter = (name, value) => {
    setDraftFilters((current) => ({ ...current, [name]: value }));
  };

  // Keep unapplied advanced filters out of visibility changes and live searches.
  const applyFilterChanges = (changes) => {
    setDraftFilters((current) => ({ ...current, ...changes }));
    loadCatalogPage({ ...filtersInUse, query: draftFilters.query, ...changes });
  };

  const resetCatalogFilters = () => {
    applyFilterChanges(catalogFilterDefaults);
  };

  useEffect(() => {
    if (!open) return undefined;
    setDraftFilters(defaultCatalogFilters);
    setFoodDraft(null);
    setNotice('');
    setCatalogFiltersOpen(false);
    setFoods([]);
    setNextPageOffset(null);
    setCatalogDetailFoodIds(new Set());
    loadCatalogPage(defaultCatalogFilters);

    return () => {
      catalogRequestIdRef.current += 1;
      window.clearTimeout(searchTimerRef.current);
    };
  }, [open, loadCatalogPage]);

  useEffect(() => {
    if (
      !open ||
      mode !== 'catalog' ||
      !focusSearchOnOpen ||
      window.matchMedia?.('(pointer: coarse)').matches
    )
      return undefined;
    const frame = window.requestAnimationFrame(() => catalogSearchRef.current?.focus());
    return () => window.cancelAnimationFrame(frame);
  }, [open, focusSearchOnOpen, mode]);

  const toggleFood = (food) => {
    const selected = selectedFoods.get(String(food.id));
    if (selected) onRemoveFood(selected);
    else onAddFood(food);
  };
  const toggleCatalogDetails = (foodId) => {
    setCatalogDetailFoodIds((current) => {
      const next = new Set(current);
      if (next.has(foodId)) next.delete(foodId);
      else next.add(foodId);
      return next;
    });
  };

  function completeCreation(food, existing) {
    setFoodDraft(null);
    onModeChange('catalog');
    if (mine) {
      setNotice(
        food.in_my_foods === false
          ? `${food.name} already matches a public version. No new version was added to My Foods.`
          : `${food.name} saved · ${food.visibility === 'private' ? 'Private' : 'Public'}`,
      );
    } else {
      onAddFood(food);
    }
    if (!existing) {
      setDraftFilters(defaultCatalogFilters);
      setCatalogFiltersOpen(false);
      loadCatalogPage(defaultCatalogFilters);
    }
  }

  if (mode !== 'catalog') {
    return (
      <FoodCreationForm
        inMeal={!mine}
        food={foodDraft ?? newFood(draftFilters.query.trim())}
        onChange={setFoodDraft}
        saving={mode === 'saving'}
        onSavingChange={(saving) => onModeChange(saving ? 'saving' : 'create')}
        onCancel={() => onModeChange('catalog')}
        onComplete={completeCreation}
      />
    );
  }

  return (
    <Box component="section" aria-labelledby="food-search-heading">
      <div className={editorStyles.mealEditorSectionTitle}>
        <Typography id="food-search-heading" component="h3" variant="h5">
          {mine ? 'My Foods' : 'Food catalog'}
        </Typography>
        {onModeChange && (
          <Button
            size="small"
            variant="outlined"
            startIcon={<AddIcon />}
            disabled={disabled}
            sx={{ px: 1, flexShrink: 0 }}
            onClick={() => {
              setNotice('');
              onModeChange('create');
            }}
          >
            Create food
          </Button>
        )}
      </div>
      {notice && (
        <Alert severity="success" onClose={() => setNotice('')} sx={{ mb: 1 }}>
          {notice}
        </Alert>
      )}
      {appliedFilters && !searching && !catalogError && (
        <Typography variant="caption" color="text.secondary">
          {`${foods.length} ${showingRecentFoods ? 'recent' : 'shown'}`}
        </Typography>
      )}
      <Box
        component="form"
        sx={{ mt: 0.5 }}
        onSubmit={(event) => {
          event.preventDefault();
          loadCatalogPage(draftFilters);
        }}
      >
        <TextField
          inputRef={catalogSearchRef}
          size="small"
          fullWidth
          placeholder="Search foods"
          value={draftFilters.query}
          slotProps={{
            htmlInput: { 'aria-label': 'Search catalog' },
            input: {
              startAdornment: (
                <InputAdornment position="start">
                  <IconButton type="submit" size="small" aria-label="search foods" edge="start">
                    {searching ? <CircularProgress size={17} /> : <SearchIcon fontSize="small" />}
                  </IconButton>
                </InputAdornment>
              ),
            },
          }}
          onChange={(event) => {
            const query = event.target.value;
            updateDraftFilter('query', query);
            window.clearTimeout(searchTimerRef.current);
            if (!query.trim()) loadCatalogPage({ ...filtersInUse, query: '' });
            else
              searchTimerRef.current = window.setTimeout(
                () => loadCatalogPage({ ...filtersInUse, query }),
                300,
              );
          }}
        />
      </Box>
      <Stack
        direction="row"
        data-testid="catalog-filter-toolbar"
        sx={{
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: 0.25,
          mt: 0.75,
        }}
      >
        <ToggleButtonGroup
          exclusive
          size="small"
          value={draftFilters.visibility}
          aria-label="Catalog visibility"
          onChange={(_, visibility) => {
            if (visibility) applyFilterChanges({ visibility });
          }}
          sx={{
            gap: 0.5,
            '& .MuiToggleButton-root': {
              minHeight: 44,
              px: 1,
              py: 0.5,
              border: 0,
              borderRadius: 'var(--atlas-radius-compact)',
              fontWeight: 650,
            },
            '& .MuiToggleButton-root.Mui-selected': {
              color: 'var(--atlas-forest-dark)',
              bgcolor: 'var(--atlas-forest-soft)',
            },
          }}
        >
          {catalogVisibilityOptions.map(({ value, label }) => (
            <ToggleButton key={value} value={value}>
              {label}
            </ToggleButton>
          ))}
        </ToggleButtonGroup>
        <Button
          size="small"
          startIcon={<TuneIcon />}
          aria-expanded={catalogFiltersOpen}
          aria-controls="catalog-advanced-filters"
          onClick={() => setCatalogFiltersOpen((value) => !value)}
          sx={{ px: 1, color: 'text.secondary' }}
        >
          Filters{activeFilters.length ? ` (${activeFilters.length})` : ''}
        </Button>
      </Stack>
      <Box id="catalog-advanced-filters">
        <Collapse in={catalogFiltersOpen} unmountOnExit>
          <Paper
            variant="outlined"
            sx={{
              my: 0.75,
              p: 1.25,
              bgcolor: 'var(--page-background)',
            }}
          >
            <Box
              data-testid="catalog-advanced-filter-controls"
              sx={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit,minmax(min(100%, 150px),1fr))',
                gap: 1.25,
                pt: 0.5,
              }}
            >
              <TextField
                select
                size="small"
                label="Sort"
                value={draftFilters.sort}
                onChange={(event) => applyFilterChanges({ sort: event.target.value })}
              >
                {catalogSortOptions.map(({ value, label }) => (
                  <MenuItem key={value} value={value}>
                    {label}
                  </MenuItem>
                ))}
              </TextField>
              <TextField
                select
                size="small"
                label="Origin"
                value={draftFilters.origin}
                onChange={(event) => updateDraftFilter('origin', event.target.value)}
              >
                <MenuItem value="all">Any origin</MenuItem>
                {catalogOriginOptions.map(({ value, label }) => (
                  <MenuItem key={value} value={value}>
                    {label}
                  </MenuItem>
                ))}
              </TextField>
              <TextField
                size="small"
                label="Producer"
                value={draftFilters.producer}
                onChange={(event) => updateDraftFilter('producer', event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter') {
                    event.preventDefault();
                    loadCatalogPage(draftFilters);
                  }
                }}
              />
              <TextField
                select
                size="small"
                label="Provenance"
                value={draftFilters.holistic_provenance}
                onChange={(event) => updateDraftFilter('holistic_provenance', event.target.value)}
              >
                <MenuItem value="all">Any provenance</MenuItem>
                {Object.entries(foodProvenanceLabels).map(([value, label]) => (
                  <MenuItem key={value} value={value}>
                    {label}
                  </MenuItem>
                ))}
              </TextField>
            </Box>
            <Stack direction="row" spacing={0.5} sx={{ mt: 1 }}>
              <Button
                size="small"
                variant="contained"
                onClick={() => loadCatalogPage(draftFilters)}
              >
                Apply filters
              </Button>
              <Button
                size="small"
                onClick={resetCatalogFilters}
                disabled={!hasCatalogFilters(draftFilters) && !activeFilters.length}
              >
                Clear all
              </Button>
            </Stack>
          </Paper>
        </Collapse>
      </Box>
      {activeFilters.length > 0 && (
        <Stack
          direction="row"
          spacing={0.75}
          useFlexGap
          aria-label="Active catalog filters"
          sx={{ my: 1, flexWrap: 'wrap', alignItems: 'center' }}
        >
          <Typography variant="caption" color="text.secondary">
            Active filters
          </Typography>
          {activeFilters.map(({ key, label }) => (
            <Chip
              key={key}
              size="small"
              label={label}
              onDelete={() => applyFilterChanges({ [key]: catalogFilterDefaults[key] })}
            />
          ))}
        </Stack>
      )}
      {catalogError && (
        <Box sx={{ mt: 1 }}>
          <RequestStatus
            onRetry={() => loadCatalogPage(catalogError.filters, catalogError.offset)}
            disabled={searching || loadingMoreFoods}
          >
            {catalogError.message}
          </RequestStatus>
        </Box>
      )}
      {searching && !foods.length ? (
        <Stack spacing={1} sx={{ mt: 1 }} aria-label="Loading food results">
          {[0, 1].map((value) => (
            <Skeleton key={value} variant="rounded" height={52} />
          ))}
        </Stack>
      ) : foods.length || catalogHasMore ? (
        <List
          disablePadding
          aria-label="Food search results"
          aria-busy={searching}
          sx={{ mt: 0.5, opacity: searching ? 0.55 : 1, transition: 'opacity 120ms ease' }}
        >
          {foods.map((food) => (
            <CatalogFoodCard
              key={food.id}
              food={food}
              selected={selectedFoods.has(String(food.id))}
              disabled={searching}
              detailsOpen={catalogDetailFoodIds.has(food.id)}
              onToggleFood={mine ? undefined : toggleFood}
              onToggleDetails={toggleCatalogDetails}
            />
          ))}
          {catalogHasMore && (
            <Box component="li" sx={{ display: 'flex', justifyContent: 'center', py: 0.25 }}>
              <Button
                size="small"
                onClick={() => loadCatalogPage(filtersInUse, nextPageOffset)}
                disabled={searching || loadingMoreFoods}
                endIcon={loadingMoreFoods ? <CircularProgress size={16} /> : <ExpandMoreIcon />}
              >
                {loadingMoreFoods ? 'Loading…' : `Show ${catalogPageSize} more`}
              </Button>
            </Box>
          )}
        </List>
      ) : (
        !catalogError && (
          <Typography variant="body2" color="text.secondary" sx={{ mt: 1.5 }}>
            {showingRecentFoods
              ? mine
                ? 'Create a food to see it here.'
                : 'No recent foods are available yet. Search the catalog or create a food.'
              : !appliedFilters
                ? 'Search by food or producer to see matching foods.'
                : 'No foods matched this search and filter combination. Clear a filter or try another term.'}
          </Typography>
        )
      )}
    </Box>
  );
}
