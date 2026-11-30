import useSession, { useSessionGuard } from '../../hooks/authentication/useSession';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import SearchIcon from '@mui/icons-material/Search';
import TuneIcon from '@mui/icons-material/Tune';
import {
  Alert,
  Box,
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
import { visuallyHidden } from '@mui/utils';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { searchFoods } from '../../services/meals/mealApiClient';
import { foodProvenanceLabels } from '../nutrition/nutritionPresentation';
import CatalogFoodCard from './CatalogFoodCard';

const catalogPageSize = 20;
const catalogFilterDefaults = {
  scope: 'all',
  originType: 'all',
  provider: '',
  provenance: 'all',
};
const defaultCatalogFilters = { ...catalogFilterDefaults, query: '', sort: 'recommended' };
const newestFoodsFirst = '-created_at,-id';
const catalogOrdering = {
  name: 'name,id',
  recent: newestFoodsFirst,
  logged: '-has_logged,-last_logged_on,name,id',
};

const catalogScopeOptions = [
  { value: 'all', label: 'All' },
  { value: 'personal', label: 'My Foods' },
  { value: 'shared', label: 'Shared' },
];
const catalogOriginTypeOptions = [
  { value: 'generic', label: 'Common' },
  { value: 'branded', label: 'Branded' },
  { value: 'restaurant', label: 'Restaurant' },
];
const catalogSortOptions = [
  { value: 'recommended', label: 'Recommended' },
  { value: 'recent', label: 'Recently added' },
  { value: 'logged', label: 'Recently logged' },
  { value: 'name', label: 'Alphabetically' },
];

function hasCatalogFilters({ scope, originType, provider, provenance }) {
  return (
    scope !== 'all' || originType !== 'all' || Boolean(provider.trim()) || provenance !== 'all'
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
  mealItems,
  focusSearchOnOpen,
  onAddFood,
  onRemoveFood,
}) {
  const isSignedIn = Boolean(useSession().accessToken);
  const isCurrentSession = useSessionGuard();
  const [draftFilters, setDraftFilters] = useState(defaultCatalogFilters);
  const [appliedFilters, setAppliedFilters] = useState(null);
  const [catalogFiltersOpen, setCatalogFiltersOpen] = useState(false);
  const [catalogFeedback, setCatalogFeedback] = useState('');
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
  const {
    originType: appliedOriginType,
    provider: appliedProvider,
    provenance: appliedProvenance,
  } = filtersInUse;
  const showingRecentFoods = appliedFilters !== null && showsRecentFoods(appliedFilters);
  const searching = catalogLoading === 'search';
  const loadingMoreFoods = catalogLoading === 'more';
  const catalogHasMore = nextPageOffset !== null;
  const advancedCatalogFilterCount =
    Number(appliedOriginType !== 'all') +
    Number(Boolean(appliedProvider.trim())) +
    Number(appliedProvenance !== 'all');

  const loadCatalogPage = useCallback(
    async (filters, offset = 0) => {
      window.clearTimeout(searchTimerRef.current);
      if (!isSignedIn || !isCurrentSession()) return;
      const requestId = ++catalogRequestIdRef.current;
      const isLatestRequest = () => isCurrentSession() && requestId === catalogRequestIdRef.current;
      const append = offset > 0;
      const recent = showsRecentFoods(filters);
      const query = filters.query.trim();
      const provider = filters.provider.trim();
      const fallbackError = recent
        ? 'Could not load recent catalog foods.'
        : 'Could not search the food catalog.';

      setCatalogLoading(append ? 'more' : 'search');
      if (!append) setAppliedFilters(filters);
      if (!recent) setCatalogFeedback('');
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
        limit: catalogPageSize + 1,
        offset,
        ordering: catalogOrdering[filters.sort] ?? (query ? 'relevance,name,id' : newestFoodsFirst),
      };
      if (filters.scope !== 'all') options.scope = filters.scope;
      if (filters.originType !== 'all') options.originType = filters.originType;
      if (provider) options.provider = provider;
      if (filters.provenance !== 'all') options.provenance = filters.provenance;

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
    [isSignedIn, isCurrentSession],
  );

  const updateDraftFilter = (name, value) => {
    setDraftFilters((current) => ({ ...current, [name]: value }));
  };

  // Keep unapplied advanced filters out of scope changes and live searches.
  const applyFilterChanges = (changes) => {
    setDraftFilters((current) => ({ ...current, ...changes }));
    loadCatalogPage({ ...filtersInUse, query: draftFilters.query, ...changes });
  };

  const resetCatalogFilters = () => {
    setCatalogFeedback('');
    applyFilterChanges(catalogFilterDefaults);
  };

  const clearCatalogFilter = (name) => {
    applyFilterChanges({ [name]: catalogFilterDefaults[name] });
  };

  useEffect(() => {
    if (!open) return undefined;
    setDraftFilters(defaultCatalogFilters);
    setCatalogFiltersOpen(false);
    setCatalogFeedback('');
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
    if (!open || !focusSearchOnOpen || window.matchMedia?.('(pointer: coarse)').matches)
      return undefined;
    const frame = window.requestAnimationFrame(() => catalogSearchRef.current?.focus());
    return () => window.cancelAnimationFrame(frame);
  }, [open, focusSearchOnOpen]);

  const toggleFood = (food) => {
    const selected = selectedFoods.get(String(food.id));
    if (selected) onRemoveFood(selected.key);
    else onAddFood(food);
    setCatalogFeedback(
      selected ? `${food.name} removed from Meal Items.` : `${food.name} added to Meal Items.`,
    );
  };
  const toggleCatalogDetails = (foodId) => {
    setCatalogDetailFoodIds((current) => {
      const next = new Set(current);
      if (next.has(foodId)) next.delete(foodId);
      else next.add(foodId);
      return next;
    });
  };

  return (
    <Box component="section" aria-labelledby="food-search-heading">
      <div className="meal-editor-section-title">
        <Typography id="food-search-heading" component="h3" variant="h5">
          Food catalog
        </Typography>
        {appliedFilters && (
          <Typography variant="caption" color="text.secondary">
            {`${foods.length} ${showingRecentFoods ? 'recent' : 'shown'}`}
          </Typography>
        )}
      </div>
      <Box
        component="form"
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
          value={draftFilters.scope}
          aria-label="Catalog scope"
          onChange={(_, scope) => {
            if (scope) applyFilterChanges({ scope });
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
          {catalogScopeOptions.map(({ value, label }) => (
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
          Filters{advancedCatalogFilterCount ? ` (${advancedCatalogFilterCount})` : ''}
        </Button>
      </Stack>
      <Box id="catalog-advanced-filters">
        <Collapse in={catalogFiltersOpen} unmountOnExit>
          <Paper
            elevation={0}
            sx={{
              my: 0.75,
              p: 1.25,
              bgcolor: 'var(--page-background)',
              border: '1px solid var(--atlas-border)',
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
                label="Food type"
                value={draftFilters.originType}
                onChange={(event) => updateDraftFilter('originType', event.target.value)}
              >
                <MenuItem value="all">Any food type</MenuItem>
                {catalogOriginTypeOptions.map(({ value, label }) => (
                  <MenuItem key={value} value={value}>
                    {label}
                  </MenuItem>
                ))}
              </TextField>
              <TextField
                size="small"
                label="Provider or brand"
                value={draftFilters.provider}
                onChange={(event) => updateDraftFilter('provider', event.target.value)}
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
                value={draftFilters.provenance}
                onChange={(event) => updateDraftFilter('provenance', event.target.value)}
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
                disabled={!hasCatalogFilters(draftFilters) && !advancedCatalogFilterCount}
              >
                Clear all
              </Button>
            </Stack>
          </Paper>
        </Collapse>
      </Box>
      {advancedCatalogFilterCount > 0 && (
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
          {appliedOriginType !== 'all' && (
            <Chip
              size="small"
              label={`Type: ${catalogOriginTypeOptions.find((option) => option.value === appliedOriginType)?.label}`}
              onDelete={() => clearCatalogFilter('originType')}
            />
          )}
          {appliedProvider.trim() && (
            <Chip
              size="small"
              label={`Provider: ${appliedProvider.trim()}`}
              onDelete={() => clearCatalogFilter('provider')}
            />
          )}
          {appliedProvenance !== 'all' && (
            <Chip
              size="small"
              label={foodProvenanceLabels[appliedProvenance]}
              onDelete={() => clearCatalogFilter('provenance')}
            />
          )}
        </Stack>
      )}
      {catalogError && (
        <Alert
          severity="error"
          sx={{ mt: 1 }}
          action={
            <Button
              color="inherit"
              size="small"
              onClick={() => loadCatalogPage(catalogError.filters, catalogError.offset)}
              disabled={searching || loadingMoreFoods}
            >
              Retry
            </Button>
          }
        >
          {catalogError.message}
        </Alert>
      )}
      <Box role="status" sx={visuallyHidden}>
        {catalogFeedback}
      </Box>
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
              onToggleFood={toggleFood}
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
              ? 'No recent foods are available yet. Search the catalog or create a personal food.'
              : !appliedFilters
                ? 'Search by food or provider to see matching foods.'
                : 'No foods matched this search and filter combination. Clear a filter or try another term.'}
          </Typography>
        )
      )}
    </Box>
  );
}
