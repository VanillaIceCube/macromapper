import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import MoreHorizIcon from '@mui/icons-material/MoreHoriz';
import { Box, ButtonBase, Divider, Paper, Stack, Typography, useMediaQuery } from '@mui/material';
import { useLayoutEffect, useRef, useState } from 'react';
import { draftItemContributions, servingsValue } from '../../domain/nutrition';
import { formatNutritionAmount } from '../../utils/nutritionFormatting';
import { foodPortionCalories } from './nutritionPresentation';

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
                '&:has(select) > svg': { display: 'none' },
                '&:has(select:focus-visible)': {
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
                <Box
                  sx={{
                    display: ancestors.length === 1 ? 'none' : 'grid',
                    '@container meal-items (max-width: 360px)': {
                      display: 'grid',
                      width: 18,
                      position: 'static',
                      '&:focus-within': { outline: 'none' },
                    },
                    position: 'relative',
                    placeItems: 'center',
                    flexShrink: 0,
                    width: { xs: 44, sm: 32 },
                    height: { xs: 44, sm: 28 },
                    borderRadius: 0.5,
                    color: 'var(--atlas-forest-dark)',
                    '&:focus-within': {
                      outline: '2px solid var(--atlas-forest)',
                      outlineOffset: -2,
                    },
                    '& select': {
                      position: 'absolute',
                      inset: 0,
                      width: '100%',
                      height: '100%',
                      opacity: 0,
                      cursor: 'pointer',
                    },
                  }}
                >
                  <MoreHorizIcon sx={{ fontSize: 18 }} />
                  <select
                    aria-label="Earlier recipes"
                    title="Earlier recipes"
                    value=""
                    onChange={(event) => onJump(Number(event.target.value))}
                  >
                    <option value="" disabled>
                      Earlier recipes
                    </option>
                    {ancestors.map(({ item }, index) => (
                      <option key={index} value={index + 1}>
                        {item.name}
                      </option>
                    ))}
                  </select>
                </Box>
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

export default function MealItemsSection({
  items = [],
  mealCalories,
  getFoods = draftItemContributions,
  renderFood,
  label = 'Meal Items',
  listLabel = 'Foods in this meal',
  children,
}) {
  const [path, setPath] = useState([]);
  const listRef = useRef(null);
  const currentCrumbRef = useRef(null);
  const previousHeightRef = useRef(null);
  const reduceMotion = useMediaQuery('(prefers-reduced-motion: reduce)');
  const trail = [];
  let rows = getFoods(items, mealCalories);
  let parentServings = 1;
  for (const key of path) {
    const parent = rows.find(({ item }) => item.key === key);
    if (!parent?.item.components?.length) break;
    trail.push(parent);
    parentServings *= servingsValue(parent.item);
    rows = getFoods(parent.item.components, mealCalories, parentServings);
  }
  // Removing a recipe or replacing a draft returns to its nearest surviving level.
  if (trail.length < path.length) setPath(path.slice(0, trail.length));
  const current = trail.at(-1);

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
      className="meal-items-section"
      sx={{ minWidth: 0, p: 1, container: 'meal-items / inline-size' }}
    >
      <MealItemsHeader
        trail={trail}
        onJump={(depth) => navigate(path.slice(0, depth))}
        currentRef={currentCrumbRef}
        hasFoods={items.length > 0}
        calories={current ? foodPortionCalories(current) : mealCalories}
      />
      <Divider aria-hidden="true" sx={{ mb: 0.5, borderColor: 'var(--atlas-border-strong)' }} />
      <Box ref={listRef}>
        {rows.length > 0 ? (
          <Box
            component="ul"
            key={JSON.stringify(['foods', ...path])}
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
              const count = item.components?.length ?? 0;
              const ingredientLabel = `${count} ${count === 1 ? 'ingredient' : 'ingredients'}`;
              return (
                <li key={item.key}>
                  {renderFood(food, {
                    recipe: Boolean(current || count),
                    parentServings,
                    ingredientLink: count > 0 && (
                      <ButtonBase
                        className="meal-ingredient-link"
                        aria-label={`${ingredientLabel} in ${item.name}`}
                        onClick={() => navigate([...path, item.key])}
                      >
                        <span aria-hidden="true">·</span>
                        {ingredientLabel}
                        <ChevronRightIcon className="meal-food-chevron" />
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
