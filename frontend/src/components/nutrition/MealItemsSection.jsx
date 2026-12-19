import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import LayersOutlinedIcon from '@mui/icons-material/LayersOutlined';
import MoreHorizIcon from '@mui/icons-material/MoreHoriz';
import {
  Box,
  ButtonBase,
  Divider,
  Menu,
  MenuItem,
  Paper,
  Stack,
  Typography,
  useMediaQuery,
} from '@mui/material';
import { useId, useLayoutEffect, useRef, useState } from 'react';
import { draftItemContributions, servingsValue } from '../../domain/nutrition';
import { formatNutritionAmount } from '../../utils/nutritionFormatting';
import foodRowStyles from './MealFoodRow.module.css';

function RecipeHistoryMenu({ ancestors, onJump }) {
  const [anchor, setAnchor] = useState(null);
  const selectedDepthRef = useRef(null);
  const menuId = useId();
  return (
    <>
      <ButtonBase
        className="meal-recipe-history"
        aria-label="Earlier recipes"
        aria-haspopup="menu"
        aria-expanded={Boolean(anchor)}
        aria-controls={anchor ? menuId : undefined}
        onClick={(event) => setAnchor(event.currentTarget.parentElement)}
        sx={{
          display: ancestors.length === 1 ? 'none' : 'inline-flex',
          flexShrink: 0,
          width: { xs: 44, sm: 32 },
          color: 'var(--atlas-forest-dark)',
          '@container meal-items (max-width: 360px)': {
            display: 'inline-flex',
            width: 18,
            position: 'static',
            // The ellipsis and current recipe share one touch target in narrow panels.
            '&::after': { content: '""', position: 'absolute', inset: 0 },
          },
        }}
      >
        <MoreHorizIcon sx={{ fontSize: 18 }} />
      </ButtonBase>
      <Menu
        anchorEl={anchor}
        open={Boolean(anchor)}
        onClose={() => setAnchor(null)}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'left' }}
        transformOrigin={{ vertical: 'top', horizontal: 'left' }}
        slotProps={{
          transition: {
            onExited: () => {
              // The menu restores focus first, then the selected recipe receives it.
              const depth = selectedDepthRef.current;
              selectedDepthRef.current = null;
              if (depth !== null) onJump(depth);
            },
          },
          list: { id: menuId, 'aria-label': 'Earlier recipes', dense: true, sx: { p: 0.5 } },
          paper: {
            elevation: 3,
            sx: {
              minWidth: 168,
              maxWidth: 'min(20rem, calc(100vw - 32px))',
              border: '1px solid',
              borderColor: 'divider',
              borderRadius: 'var(--atlas-radius-surface)',
            },
          },
        }}
      >
        {ancestors.map(({ item }, index) => (
          <MenuItem
            key={index}
            onClick={() => {
              selectedDepthRef.current = index + 1;
              setAnchor(null);
            }}
            sx={{
              minHeight: 44,
              typography: 'body2',
              whiteSpace: 'normal',
              overflowWrap: 'anywhere',
              borderRadius: 'var(--atlas-radius-compact)',
              '&:hover, &.Mui-focusVisible': {
                bgcolor: 'var(--atlas-forest-soft)',
                color: 'var(--atlas-forest-dark)',
              },
            }}
          >
            {item.name}
          </MenuItem>
        ))}
      </Menu>
    </>
  );
}

function MealItemsHeader({ trail, onJump, currentRef, hasFoods, calories }) {
  const current = trail.at(-1)?.item;
  const ancestors = trail.slice(0, -1);
  return (
    <Box
      component="header"
      sx={{
        display: 'grid',
        gridTemplateColumns: 'minmax(0, 1fr) auto',
        alignItems: 'center',
        columnGap: 1,
      }}
    >
      <Stack
        component={hasFoods ? 'nav' : 'div'}
        aria-label={hasFoods ? 'Recipe path' : undefined}
        direction="row"
        sx={{
          alignItems: 'center',
          gap: 0.5,
          minWidth: 0,
          typography: 'caption',
          color: 'text.secondary',
          '& .meal-recipe-trail > svg': { fontSize: 14, flexShrink: 0 },
          '& button': {
            minHeight: { xs: 44, sm: 28 },
            borderRadius: 0.5,
            font: 'inherit',
            '&:hover': { textDecoration: 'underline', textUnderlineOffset: '2px' },
            '&:focus-visible': { outline: '2px solid var(--atlas-forest)' },
          },
        }}
      >
        <Typography
          component="h4"
          variant="subtitle2"
          ref={current ? undefined : currentRef}
          tabIndex={current ? undefined : -1}
          aria-current={hasFoods && !current ? 'page' : undefined}
          sx={{
            m: 0,
            display: 'flex',
            alignItems: 'center',
            minHeight: { xs: 44, sm: 34 },
            flexShrink: 0,
            color: 'text.primary',
            fontWeight: 800,
          }}
        >
          {current ? (
            <ButtonBase onClick={() => onJump(0)} sx={{ color: 'inherit' }}>
              Meal items
            </ButtonBase>
          ) : (
            'Meal items'
          )}
        </Typography>
        {current && (
          <Stack
            className="meal-recipe-trail"
            direction="row"
            sx={{
              alignItems: 'center',
              minWidth: 0,
              maxWidth: '100%',
              gap: 0.5,
              minHeight: { xs: 44, sm: 34 },
              position: 'relative',
              '@container meal-items (max-width: 360px)': {
                flexGrow: 1,
                '&:has(.meal-recipe-history) > svg': { display: 'none' },
                '&:has(.meal-recipe-history:focus-visible)': {
                  outline: '2px solid var(--atlas-forest)',
                  borderRadius: 0.5,
                },
              },
            }}
          >
            <ChevronRightIcon />
            {ancestors.length > 0 && (
              <>
                {ancestors.length === 1 && (
                  <ButtonBase
                    title={ancestors[0].item.name}
                    onClick={() => onJump(1)}
                    sx={{
                      maxWidth: '36%',
                      color: 'var(--atlas-forest-dark)',
                      '&.MuiButtonBase-root': { fontWeight: 650 },
                      '@container meal-items (max-width: 360px)': { display: 'none' },
                    }}
                  >
                    <Typography component="span" variant="inherit" noWrap>
                      {ancestors[0].item.name}
                    </Typography>
                  </ButtonBase>
                )}
                <RecipeHistoryMenu ancestors={ancestors} onJump={onJump} />
                <ChevronRightIcon />
              </>
            )}
            <Typography
              ref={currentRef}
              component="h5"
              tabIndex={-1}
              aria-current="page"
              title={current.name}
              variant="caption"
              noWrap
              sx={{
                minWidth: 0,
                '@container meal-items (max-width: 360px)': {
                  whiteSpace: 'normal',
                  display: '-webkit-box',
                  WebkitBoxOrient: 'vertical',
                  WebkitLineClamp: 2,
                  overflowWrap: 'anywhere',
                  lineHeight: 1.25,
                },
              }}
            >
              {current.name}
            </Typography>
          </Stack>
        )}
      </Stack>
      {hasFoods && (
        <Typography
          component="span"
          variant="subtitle2"
          className="numeric-data"
          aria-label={current ? `Total calories for ${current.name}` : 'Total meal calories'}
          sx={{
            whiteSpace: 'nowrap',
            textAlign: 'end',
            '@container meal-items (max-width: 250px)': {
              lineHeight: 1.15,
              '& > span': { display: 'block', fontSize: '0.6875rem' },
            },
          }}
        >
          {formatNutritionAmount(calories)} <span>kcal</span>
        </Typography>
      )}
    </Box>
  );
}

export function useMealItems(items, mealCalories, getFoods) {
  const [path, setPath] = useState([]);
  const trail = [];
  let rows = getFoods(items, mealCalories);
  let parentServings = 1;
  for (const key of path) {
    const parent = rows.find(({ item }) => item.key === key);
    if (!parent?.item.ingredients?.length) break;
    trail.push(parent);
    parentServings *= servingsValue(parent.item);
    rows = getFoods(parent.item.ingredients, mealCalories, parentServings);
  }
  // Removing a recipe or replacing a draft returns to its nearest surviving level.
  if (trail.length < path.length) setPath(path.slice(0, trail.length));
  const current = trail.at(-1);

  return {
    path,
    setPath,
    trail,
    rows,
    parentServings,
    calories: current ? current.portionCalories : mealCalories,
  };
}

export default function MealItemsSection({
  items = [],
  mealCalories,
  getFoods = draftItemContributions,
  ...props
}) {
  const view = useMealItems(items, mealCalories, getFoods);
  return <MealItemsView view={view} {...props} />;
}

export function MealItemsView({
  view,
  listId,
  renderFood,
  ingredientShortcut = false,
  label = 'Meal Items',
  listLabel = 'Foods in this meal',
  children,
}) {
  const { path, setPath, trail, rows, parentServings, calories } = view;
  const current = trail.at(-1);
  const listRef = useRef(null);
  const currentCrumbRef = useRef(null);
  const previousHeightRef = useRef(null);
  const reduceMotion = useMediaQuery('(prefers-reduced-motion: reduce)');

  function navigate(nextPath) {
    previousHeightRef.current = listRef.current.getBoundingClientRect().height;
    setPath(nextPath);
  }

  useLayoutEffect(() => {
    const from = previousHeightRef.current;
    if (from === null) return;
    previousHeightRef.current = null;
    const list = listRef.current;
    const to = list.getBoundingClientRect().height;
    const animation =
      !reduceMotion && from !== to
        ? list.animate?.(
            [
              { height: `${from}px`, overflow: 'clip' },
              { height: `${to}px`, overflow: 'clip' },
            ],
            { duration: 280, easing: 'cubic-bezier(0.4, 0, 0.2, 1)' },
          )
        : null;
    currentCrumbRef.current?.focus({ preventScroll: true });
    currentCrumbRef.current?.scrollIntoView?.({
      block: 'nearest',
      inline: 'nearest',
      behavior: reduceMotion ? 'instant' : 'smooth',
    });
    return () => animation?.cancel();
  }, [path, reduceMotion]);

  return (
    <Paper
      component="section"
      variant="outlined"
      aria-label={label}
      data-meal-items-section
      sx={{ minWidth: 0, p: 1, container: 'meal-items / inline-size' }}
    >
      <MealItemsHeader
        trail={trail}
        onJump={(depth) => navigate(path.slice(0, depth))}
        currentRef={currentCrumbRef}
        hasFoods={rows.length > 0}
        calories={calories}
      />
      <Divider aria-hidden="true" sx={{ mb: 0.5, borderColor: 'var(--atlas-border-strong)' }} />
      <Box ref={listRef} id={listId}>
        {rows.length > 0 ? (
          <Box
            component="ul"
            key={JSON.stringify(path)}
            aria-label={current ? `Ingredients in ${current.item.name}` : listLabel}
            sx={{
              listStyle: 'none',
              m: 0,
              p: 0,
              '& > li': { py: 0.75, minWidth: 0 },
              '& > li + li': { borderTop: '1px solid var(--atlas-border)' },
            }}
          >
            {rows.map((food) => {
              const { item } = food;
              const count = item.ingredients?.length ?? 0;
              const noun = count === 1 ? 'ingredient' : 'ingredients';
              const ingredientLabel = `${count} ${noun}`;
              return (
                <li key={item.key} data-meal-item-key={item.key}>
                  {renderFood(food, {
                    recipe: Boolean(current || count),
                    parentServings,
                    ingredientLink: count > 0 && (
                      <ButtonBase
                        className={foodRowStyles.mealIngredientLink}
                        aria-label={`${ingredientLabel} in ${item.name}`}
                        onClick={() => navigate([...path, item.key])}
                      >
                        {ingredientShortcut ? (
                          <span className={foodRowStyles.mealIngredientBadge} aria-hidden="true">
                            <LayersOutlinedIcon />
                            <span>
                              {count}
                              <span className={foodRowStyles.mealIngredientWord}> {noun}</span>
                            </span>
                          </span>
                        ) : (
                          <>
                            <span aria-hidden="true">·</span>
                            {ingredientLabel}
                            <ChevronRightIcon className={foodRowStyles.mealFoodChevron} />
                          </>
                        )}
                      </ButtonBase>
                    ),
                  })}
                </li>
              );
            })}
          </Box>
        ) : (
          children
        )}
      </Box>
    </Paper>
  );
}
