export function BrandLogo({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white shadow-sm">
        <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round">
          <path d="M4 7.5L9.5 18L12 12.5L14.5 18L20 7.5" />
        </svg>
      </div>
      {!compact && (
        <div className="leading-tight">
          <span className="text-base font-bold tracking-tight text-slate-900 dark:text-white">WorkNest</span>
        </div>
      )}
    </div>
  );
}
