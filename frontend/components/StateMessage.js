import styles from "./StateMessage.module.css";

export default function StateMessage({ kind = "empty", title, message, onRetry }) {
  const className =
    kind === "error"
      ? `${styles.box} ${styles.error}`
      : kind === "loading"
      ? `${styles.box} ${styles.loading}`
      : styles.box;

  return (
    <div className={className} role={kind === "error" ? "alert" : "status"}>
      {title && <p className={styles.title}>{title}</p>}
      <p className={styles.message}>{message}</p>
      {onRetry && (
        <button type="button" className="btn btnSmall" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}
