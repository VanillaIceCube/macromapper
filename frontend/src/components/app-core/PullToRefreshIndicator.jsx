import Refresh from '@mui/icons-material/Refresh';
import { REFRESH_PULL_PX } from '../../hooks/gestures/usePageGestures';
import styles from './PullToRefreshIndicator.module.css';

const PULL_RESISTANCE = 2.5;

export default function PullToRefreshIndicator({ pullDistance, refreshReady, isRefreshing }) {
  const active = isRefreshing || pullDistance > 0;
  const label = isRefreshing
    ? 'Refreshing'
    : refreshReady
      ? 'Release to refresh'
      : 'Pull to refresh';
  const progress = pullDistance / REFRESH_PULL_PX;

  return (
    <div
      className={styles.indicator}
      data-pulling={pullDistance > 0 || undefined}
      data-ready={refreshReady || undefined}
      data-testid="pull-to-refresh-indicator"
      style={{
        height: (isRefreshing ? REFRESH_PULL_PX : pullDistance) / PULL_RESISTANCE,
        '--pull-rotation': `${progress * 270}deg`,
      }}
      role={active ? 'status' : undefined}
      aria-label={active ? label : undefined}
      aria-hidden={active ? undefined : true}
    >
      <Refresh className={styles.icon} data-spinning={isRefreshing || undefined} />
    </div>
  );
}
