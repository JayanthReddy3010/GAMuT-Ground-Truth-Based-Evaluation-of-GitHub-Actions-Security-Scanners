export default function GamutLogo({ size = 32 }: { size?: number }) {
  return (
    <svg
      className="gamut-brand-svg"
      width={size}
      height={size}
      viewBox="0 0 36 36"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <rect
        x="1.5"
        y="1.5"
        width="33"
        height="33"
        rx="8"
        fill="var(--accent-soft)"
        stroke="var(--accent)"
        strokeWidth="1.75"
      />
      {/* Shield + workflow DAG nodes + verification check */}
      <path
        d="M18 6.5L27 10.2V17.4C27 22.8 23.1 27.3 18 29.2C12.9 27.3 9 22.8 9 17.4V10.2L18 6.5Z"
        fill="var(--bg-surface)"
        stroke="var(--accent)"
        strokeWidth="1.6"
        strokeLinejoin="round"
      />
      <circle cx="13.5" cy="14" r="1.8" fill="var(--accent)" />
      <circle cx="22.5" cy="14" r="1.8" fill="var(--accent)" />
      <path
        d="M15.3 14H20.7M14.2 15.6L16.8 20.5L22.2 14.9"
        stroke="var(--accent)"
        strokeWidth="1.7"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
