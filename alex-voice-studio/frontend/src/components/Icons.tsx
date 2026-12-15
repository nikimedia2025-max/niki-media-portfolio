// Minimal inline icon set (stroke icons, 16px).
import type { SVGProps } from "react";

const base = (d: string) => (props: SVGProps<SVGSVGElement>) => (
  <svg viewBox="0 0 24 24" width={16} height={16} fill="none" stroke="currentColor" strokeWidth={1.8}
    strokeLinecap="round" strokeLinejoin="round" aria-hidden {...props}>
    <path d={d} />
  </svg>
);

export const IconPlay = base("M7 5l12 7-12 7V5z");
export const IconPause = base("M8 5v14M16 5v14");
export const IconStop = base("M6 6h12v12H6z");
export const IconRetry = base("M3 12a9 9 0 1 0 3-6.7M3 4v5h5");
export const IconTrash = base("M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3");
export const IconDownload = base("M12 4v12M6 11l6 6 6-6M4 20h16");
export const IconFolder = base("M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z");
export const IconPlus = base("M12 5v14M5 12h14");
export const IconUpload = base("M12 20V8M6 13l6-6 6 6M4 4h16");
export const IconFile = base("M14 3H6a1 1 0 0 0-1 1v16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8l-5-5zM14 3v5h5");
export const IconStar = base("M12 3l2.8 5.7 6.2.9-4.5 4.4 1 6.2L12 17.3 6.5 20.2l1-6.2L3 9.6l6.2-.9L12 3z");
export const IconWave = base("M3 12h2M7 8v8M11 5v14M15 9v6M19 7v10M21 12h0");
export const IconChip = base("M9 3v3M15 3v3M9 18v3M15 18v3M3 9h3M3 15h3M18 9h3M18 15h3M6 6h12v12H6z");
export const IconSubtitle = base("M3 5h18v14H3zM7 13h4M13 13h4M7 16h10");
export const IconX = base("M6 6l12 12M18 6L6 18");
export const IconSparkle = base("M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5L18 18M6 18l2.5-2.5M15.5 8.5L18 6");
