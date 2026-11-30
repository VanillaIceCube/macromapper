import { Box, Paper, Skeleton, Stack, Tooltip, Typography } from '@mui/material';
import { formatNutritionShare, formatWholeNutritionAmount } from '../../utils/nutritionFormatting';
import { scaleCalorieContributions, summarizeCalorieContributions } from '../../domain/nutrition';
import MacroCalorieBar from './MacroCalorieBar';

function OtherTooltipContent({ items }) {
  if (!items || !items.length) return null;

  return (
    <Box sx={{ p: 0.5, maxWidth: 280, minWidth: 160 }}>
      <Stack spacing={0.5}>
        {items.map((groupedItem, index) => (
          <Stack
            key={groupedItem.key || index}
            direction="row"
            spacing={1.5}
            sx={{
              justifyContent: 'space-between',
              alignItems: 'center',
              minWidth: 0,
            }}
          >
            <Typography
              variant="caption"
              noWrap
              sx={{ minWidth: 0, flex: 1, fontWeight: 600 }}
              title={groupedItem.name}
            >
              {groupedItem.name}
            </Typography>
            {groupedItem.calories != null && (
              <Typography
                variant="caption"
                sx={{ whiteSpace: 'nowrap', flex: '0 0 auto', opacity: 0.9 }}
              >
                {formatWholeNutritionAmount(groupedItem.calories)} kcal
              </Typography>
            )}
          </Stack>
        ))}
      </Stack>
    </Box>
  );
}

function ContributionName({ item, otherKey }) {
  const groupedItems = item.groupedItems ?? item.componentNames?.map((name) => ({ name }));
  const grouped = (item.isOther || item.key === otherKey) && groupedItems?.length > 0;
  const label = (
    <Typography
      component="span"
      variant="inherit"
      title={grouped ? undefined : item.name}
      tabIndex={grouped ? 0 : undefined}
      aria-label={grouped ? item.name : undefined}
      sx={{ cursor: grouped ? 'help' : undefined }}
    >
      {item.name}
    </Typography>
  );

  return grouped ? (
    <Tooltip title={<OtherTooltipContent items={groupedItems} />} arrow placement="top">
      {label}
    </Tooltip>
  ) : (
    label
  );
}

function MealComparisonRow({ item, slim, otherKey }) {
  const calories = formatWholeNutritionAmount(item.calories);
  const cell = slim ? 'span' : 'td';
  return (
    <Box
      component={slim ? 'li' : 'tr'}
      sx={
        slim
          ? {
              display: 'grid',
              boxSizing: 'border-box',
              gridTemplateColumns: 'minmax(0, 1fr) 4.25rem',
              gridTemplateAreas: '"name kcal" "bar share"',
              alignItems: 'center',
              minHeight: 44,
              columnGap: 0.75,
              rowGap: 0.25,
              py: 0.75,
              '& + li': { borderTop: '1px solid var(--atlas-border)' },
            }
          : undefined
      }
    >
      <Typography
        component={cell}
        variant="body2"
        sx={{
          gridArea: 'name',
          fontSize: '0.8125rem',
          fontWeight: 600,
          lineHeight: 1.25,
          overflowWrap: 'anywhere',
        }}
      >
        {slim ? item.name : <ContributionName item={item} otherKey={otherKey} />}
      </Typography>
      <Box component={slim ? 'div' : 'td'} sx={{ gridArea: 'bar' }}>
        <MacroCalorieBar
          name={item.name}
          values={item}
          widthPercentage={item.relativeBarWidth}
          height={slim ? 5 : 8}
          wholeNumbers={!slim}
        />
      </Box>
      <Typography
        component={cell}
        variant="caption"
        className="numeric-data"
        sx={{
          gridArea: 'share',
          textAlign: 'right',
          fontSize: slim ? '0.71875rem' : '0.8125rem',
          letterSpacing: 'normal',
          lineHeight: 1.3,
          color: 'var(--muted-text)',
        }}
      >
        {formatNutritionShare(item.percentage)}
      </Typography>
      <Typography
        component={cell}
        variant="body2"
        className="numeric-data"
        sx={{
          gridArea: 'kcal',
          fontSize: '0.8125rem',
          fontWeight: 750,
          textAlign: 'right',
          whiteSpace: 'nowrap',
        }}
      >
        {calories} kcal
      </Typography>
    </Box>
  );
}

function MealComparison({ rows, slim, chartAriaLabel, otherKey }) {
  const meals = rows.map((item) => (
    <MealComparisonRow key={item.key} item={item} slim={slim} otherKey={otherKey} />
  ));
  if (slim) {
    return (
      <Box component="ul" aria-label={chartAriaLabel} sx={{ m: 0, p: 0 }}>
        {meals}
      </Box>
    );
  }
  return (
    <Box
      component="table"
      aria-label={chartAriaLabel}
      sx={{
        width: '100%',
        tableLayout: 'fixed',
        borderCollapse: 'collapse',
        '& th': {
          pb: 0.75,
          textAlign: 'right',
          fontSize: '0.75rem',
          fontWeight: 500,
          color: 'var(--muted-text)',
          borderBottom: '1px solid var(--atlas-border)',
        },
        '& th:nth-of-type(-n+2)': { textAlign: 'left' },
        '& td': { height: 49, py: 1, verticalAlign: 'middle' },
        '& td + td, & th + th': { pl: 1.25 },
        '& tbody tr + tr': { borderTop: '1px solid var(--atlas-border)' },
      }}
    >
      <colgroup>
        <col style={{ width: '42%' }} />
        <col />
        <col style={{ width: '4.75rem' }} />
        <col style={{ width: '5.25rem' }} />
      </colgroup>
      <thead>
        <tr>
          <th scope="col">Meal</th>
          <th scope="col" aria-label="Calories relative to the largest meal">
            Relative calories
          </th>
          <th scope="col">Daily share</th>
          <th scope="col">Calories</th>
        </tr>
      </thead>
      <tbody>{meals}</tbody>
    </Box>
  );
}

export default function CalorieContributionChart({
  contributions,
  title,
  chartAriaLabel,
  emptyText,
  loading = false,
  slim = false,
  otherKey,
  otherLabel,
}) {
  const rows = scaleCalorieContributions(
    summarizeCalorieContributions(contributions, { otherKey, otherLabel }),
  );

  return (
    <Paper
      component="figure"
      aria-label={title}
      aria-description="Bars are scaled to the largest meal. Percentages show each meal’s share of daily calories."
      elevation={0}
      sx={{
        m: 0,
        minWidth: 0,
        p: slim ? 1.25 : 0,
        border: slim ? '1px solid var(--atlas-border)' : 0,
        borderRadius: slim ? 'var(--atlas-radius-surface)' : 0,
        bgcolor: 'var(--surface-background)',
      }}
    >
      <Typography
        component="figcaption"
        variant="subtitle2"
        sx={{ fontWeight: 800, mb: slim ? 0.375 : 1.5 }}
      >
        {title}
      </Typography>
      {loading ? (
        <Stack spacing={0.75}>
          {[0, 1, 2].map((row) => (
            <Skeleton key={row} variant="rounded" height={20} />
          ))}
        </Stack>
      ) : rows.length ? (
        <MealComparison
          rows={rows}
          slim={slim}
          chartAriaLabel={chartAriaLabel}
          otherKey={otherKey}
        />
      ) : emptyText ? (
        <Typography variant="body2" sx={{ color: 'var(--muted-text)' }}>
          {emptyText}
        </Typography>
      ) : null}
    </Paper>
  );
}
