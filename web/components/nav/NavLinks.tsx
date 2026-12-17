"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

const icon = (d: ReactNode) => (
  <svg
    viewBox="0 0 24 24"
    width="22"
    height="22"
    fill="none"
    stroke="currentColor"
    strokeWidth={1.8}
    strokeLinecap="round"
    strokeLinejoin="round"
    aria-hidden="true"
  >
    {d}
  </svg>
);

const NAV = [
  {
    href: "/",
    label: "Overview",
    icon: icon(
      <>
        <rect x={3.5} y={3.5} width="7" height="7" rx="2" />
        <rect x={13.5} y={3.5} width="7" height="7" rx="2" />
        <rect x={3.5} y={13.5} width="7" height="7" rx="2" />
        <rect x={13.5} y={13.5} width="7" height="7" rx="2" />
      </>,
    ),
  },
  {
    href: "/forecast",
    label: "Forecast",
    icon: icon(
      <>
        <path d="M3 17l5-5 4 3 8-9" />
        <path d="M15 6h5v5" />
      </>,
    ),
  },
  {
    href: "/methodology",
    label: "Methodology",
    icon: icon(
      <>
        <path d="M6 3.5h9l3.5 3.5v13.5H6z" />
        <path d="M9 12h6M9 16h6" />
      </>,
    ),
  },
];

function isActive(pathname: string | null, href: string): boolean {
  if (pathname === null) return href === "/";
  const clean = pathname.length > 1 ? pathname.replace(/\/$/, "") : pathname;
  return href === "/" ? clean === "/" : clean === href || clean.startsWith(`${href}/`);
}

/** Underline links for the top bar, shown from the md breakpoint up. */
export function TopLinks() {
  const pathname = usePathname();
  return (
    <ul className="hidden items-stretch gap-8 self-stretch md:flex">
      {NAV.map((item) => {
        const active = isActive(pathname, item.href);
        return (
          <li key={item.href} className="flex">
            <Link
              href={item.href}
              aria-current={active ? "page" : undefined}
              className={`relative flex items-center text-sm font-semibold transition-colors ${
                active ? "text-ink" : "text-muted hover:text-ink"
              }`}
            >
              {item.label}
              <span
                aria-hidden="true"
                className={`absolute inset-x-0 bottom-0 h-0.5 rounded-full bg-accent transition-opacity ${
                  active ? "opacity-100" : "opacity-0"
                }`}
              />
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

/** Fixed bottom tab bar for small screens. */
export function BottomTabs() {
  const pathname = usePathname();
  return (
    <nav
      aria-label="Primary"
      className="fixed inset-x-0 bottom-0 z-30 border-t border-line bg-canvas/95 pb-[env(safe-area-inset-bottom)] backdrop-blur md:hidden"
    >
      <ul className="mx-auto grid max-w-md grid-cols-3">
        {NAV.map((item) => {
          const active = isActive(pathname, item.href);
          return (
            <li key={item.href}>
              <Link
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={`relative flex flex-col items-center gap-1 px-2 pb-2 pt-3 text-[11px] font-semibold transition-colors ${
                  active ? "text-accent" : "text-muted"
                }`}
              >
                <span
                  aria-hidden="true"
                  className={`absolute left-1/2 top-0 h-0.5 w-8 -translate-x-1/2 rounded-full bg-accent transition-opacity ${
                    active ? "opacity-100" : "opacity-0"
                  }`}
                />
                {item.icon}
                {item.label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
