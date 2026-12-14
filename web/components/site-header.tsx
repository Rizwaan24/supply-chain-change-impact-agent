'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';

const LINKS = [
  { href: '/', label: 'Ask' },
  { href: '/stats', label: 'Monitoring' },
];

export function SiteHeader() {
  const path = usePathname();
  return (
    <header className="sticky top-0 z-20 border-b border-rule bg-ink/85 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-[1240px] items-center justify-between px-6 md:px-10">
        <Link href="/" className="group flex items-center gap-3" aria-label="Change Impact, home">
          <ChainMark />
          <span className="whitespace-nowrap text-[16px] font-semibold tracking-[-0.03em] sm:text-[17px]">Change Impact</span>
        </Link>
        <nav className="flex items-center text-[13.5px] sm:gap-1 sm:text-[14px]">
          {LINKS.map((l) => (
            <Link
              key={l.href}
              href={l.href}
              aria-current={path === l.href ? 'page' : undefined}
              className="rounded-full px-2.5 py-1.5 text-steel transition-colors hover:text-paper sm:px-3.5 aria-[current=page]:bg-raised aria-[current=page]:text-paper"
            >
              {l.label}
            </Link>
          ))}
          <a
            href="https://github.com/Rizwaan24/supply-chain-change-impact-agent"
            className="rounded-full px-2.5 py-1.5 text-steel transition-colors hover:text-paper sm:px-3.5"
          >
            Source
          </a>
        </nav>
      </div>
    </header>
  );
}

// Five linked nodes: the supplier to order chain the product is about
function ChainMark() {
  return (
    <svg width="34" className="hidden sm:block text-cobalt" height="14" viewBox="0 0 34 14" aria-hidden>
      <line x1="3" y1="7" x2="31" y2="7" stroke="currentColor" strokeWidth="1.5" />
      {[3, 10, 17, 24, 31].map((x, i) => (
        <circle key={x} cx={x} cy="7" r={i === 4 ? 3 : 2.25} fill={i === 4 ? 'var(--amber)' : 'currentColor'} />
      ))}
    </svg>
  );
}
