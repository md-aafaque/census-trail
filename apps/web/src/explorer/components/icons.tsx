/** Stroke icons on a 20-unit grid (design system: icons are SVG, 1.5 stroke). */
const PATHS = {
  search: (
    <>
      <circle cx="9" cy="9" r="5.5" />
      <path d="M13.2 13.2 17 17" />
    </>
  ),
  table: (
    <>
      <rect x="3" y="4" width="14" height="12" rx="1.5" />
      <path d="M3 8h14M3 12h14M8 8v8" />
    </>
  ),
  map: (
    <>
      <path d="M3 5.5 7.5 4l5 1.5L17 4v10.5L12.5 16l-5-1.5L3 16z" />
      <path d="M7.5 4v10.5M12.5 5.5V16" />
    </>
  ),
  book: (
    <path d="M3 4.5h4.5A2.5 2.5 0 0 1 10 7v9a2 2 0 0 0-2-2H3zM17 4.5h-4.5A2.5 2.5 0 0 0 10 7v9a2 2 0 0 1 2-2h5z" />
  ),
  theme: (
    <>
      <circle cx="10" cy="10" r="6.5" />
      <path d="M10 3.5a6.5 6.5 0 0 0 0 13z" fill="currentColor" />
    </>
  ),
  info: (
    <>
      <circle cx="10" cy="10" r="7" />
      <path d="M10 9v5" />
      <circle cx="10" cy="6.4" r=".6" fill="currentColor" />
    </>
  ),
  close: <path d="M5.5 5.5l9 9M14.5 5.5l-9 9" />,
  compare: <path d="M10 3v14M4 5.5h4v9H4zM12 5.5h4v9h-4" />,
  pin: <path d="M7.5 3.5h5l-.8 5 2.8 2.5h-9l2.8-2.5zM10 11v5.5" />,
  play: <path d="M7 4.8 15.2 10 7 15.2z" fill="currentColor" />,
  pause: <path d="M7 5v10M13 5v10" strokeWidth="2.25" />,
  prev: <path d="M12.5 5 7.5 10l5 5" />,
  next: <path d="M7.5 5l5 5-5 5" />,
  chev: <path d="M5.5 8 10 12.5 14.5 8" />,
  ext: (
    <>
      <path d="M8 12l6-6M9 6h5v5" />
      <path d="M14 13v2.5H4.5V6H7" />
    </>
  ),
  note: (
    <>
      <path d="M5 3.5h7l3 3v10H5z" />
      <path d="M12 3.5v3h3M7.5 10h5M7.5 13h5" />
    </>
  ),
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({
  name,
  size = 20,
  className,
}: {
  name: IconName;
  size?: number;
  className?: string;
}) {
  return (
    <svg
      className={className}
      width={size}
      height={size}
      viewBox="0 0 20 20"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.5}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      {PATHS[name]}
    </svg>
  );
}
