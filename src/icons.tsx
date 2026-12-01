import type { ReactNode } from 'react';

const paths = {
 tools: <><path d="M4 7h16v13H4zM8 7V4h8v3M4 12h16M10 12v3h4v-3"/></>,
 games: <><path d="M7 8h10a3 3 0 0 1 3 2.5l1 6a2 2 0 0 1-3.4 1.7L15 16H9l-2.6 2.2A2 2 0 0 1 3 16.5l1-6A3 3 0 0 1 7 8Z"/><path d="M8 10v4M6 12h4M16 11h.01M18 13h.01"/></>,
 logs: <><path d="M14 3H5v18h14V8zM14 3v5h5M8 12h8M8 16h5"/></>,
 memory: <><rect x="6" y="6" width="12" height="12" rx="2"/><path d="M10 10h4v4h-4zM9 3v3M15 3v3M9 18v3M15 18v3M3 9h3M3 15h3M18 9h3M18 15h3"/></>,
 shield: <><path d="m12 3 8 3v6c0 5-8 9-8 9s-8-4-8-9V6z"/><path d="m8 12 3 3 5-6"/></>,
 download: <><path d="M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5"/></>,
 refresh: <><path d="M20 7v5h-5M4 17v-5h5"/><path d="M6 7a7 7 0 0 1 12-1l2 3M4 15l2 3a7 7 0 0 0 12-1"/></>,
 check: <path d="m5 12 4 4L19 6"/>,
 chevron: <path d="m9 5 7 7-7 7"/>,
 copy: <><rect x="8" y="8" width="12" height="13" rx="2"/><path d="M16 8V3H3v13h5"/></>,
 warning: <><path d="m12 3 10 18H2zM12 9v5M12 17h.01"/></>,
 info: <><circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7h.01"/></>,
 clock: <><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></>,
 restore: <><path d="M3 4v6h6M3 10a9 9 0 1 1 1 8"/><path d="M12 7v5l3 2"/></>,
 settings: <><path d="M4 7h16M4 17h16"/><circle cx="9" cy="7" r="3"/><circle cx="15" cy="17" r="3"/></>,
 search: <><circle cx="10" cy="10" r="6"/><path d="m15 15 6 6"/></>,
 folder: <path d="M3 6h7l2 3h9v11H3z"/>,
} satisfies Record<string, ReactNode>;
export type IconName = keyof typeof paths;
export function Icon({ name, size = 18 }: { name: IconName; size?: number }) {
 return <svg className="ac-icon" viewBox="0 0 24 24" width={size} height={size} fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">{paths[name]}</svg>;
}
