import styles from "./Badge.module.css";

export default function Badge({ label, tone = "neutral" }) {
  const toneClass = styles[tone] || styles.neutral;
  return <span className={`${styles.badge} ${toneClass}`}>{label}</span>;
}
