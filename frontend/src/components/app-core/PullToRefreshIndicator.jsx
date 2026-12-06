import Refresh from '@mui/icons-material/Refresh';
import styles from './PullToRefreshIndicator.module.css';

export default function PullToRefreshIndicator({ isPulling, refreshReady, isRefreshing }) {
  const active = isRefreshing || isPulling;
  const label = isRefreshing
    ? 'Refreshing'
    : refreshReady
      ? 'Release to refresh'
      : 'Pull to refresh';
  return (
    <div
      className={styles.indicator}
      data-pulling={isPulling || undefined}
      data-ready={refreshReady || undefined}
      data-refreshing={isRefreshing || undefined}
      data-testid="pull-to-refresh-indicator"
      role={active ? 'status' : undefined}
      aria-label={active ? label : undefined}
      aria-hidden={active ? undefined : true}
    >
      <span className={styles.badge}>
        <Refresh className={styles.icon} />
      </span>
    </div>
  );
}
