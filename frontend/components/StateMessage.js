import Link from "next/link";
import styles from "./StateMessage.module.css";

export default function StateMessage({
  kind = "empty",
  title,
  message,
  onRetry,
  actionLabel,
  actionHref,
  onAction,
}) {
  if (kind === "loading") {
    return (
      <div className={`${styles.box} ${styles.loading}`} role="status" aria-live="polite">
        <div className={styles.skeletonWrap} aria-hidden="true">
          <div className={`${styles.skeletonLine} ${styles.skeletonWide}`} />
          <div className={`${styles.skeletonLine} ${styles.skeletonMid}`} />
          <div className={`${styles.skeletonLine} ${styles.skeletonShort}`} />
        </div>
        <p className={styles.loadingText}>{message || "Loading..."}</p>
      </div>
    );
  }

  const className = kind === "error" ? `${styles.box} ${styles.error}` : styles.box;

  return (
    <div className={className} role={kind === "error" ? "alert" : "status"}>
      {title && <p className={styles.title}>{title}</p>}
      <p className={styles.message}>{message}</p>
      <div className={styles.actions}>
        {onRetry && (
          <button type="button" className="btn btnSmall" onClick={onRetry}>
            Try again
          </button>
        )}
        {actionLabel && actionHref && (
          <Link href={actionHref} className="btn btnPrimary btnSmall">
            {actionLabel}
          </Link>
        )}
        {actionLabel && !actionHref && onAction && (
          <button type="button" className="btn btnPrimary btnSmall" onClick={onAction}>
            {actionLabel}
          </button>
        )}
      </div>
    </div>
  );
}
