import { ChevronRight } from 'lucide-react'
import { Link, useMatches } from 'react-router-dom'

interface RouteHandle {
  crumb?: string
}

export function Breadcrumbs() {
  const matches = useMatches()
  const crumbs = matches.flatMap((match) => {
    const handle = match.handle as RouteHandle | undefined
    return handle?.crumb ? [{ pathname: match.pathname, crumb: handle.crumb }] : []
  })

  const showHome = crumbs[0]?.pathname !== '/app/dashboard'

  return (
    <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-1.5 text-sm">
      {showHome ? (
        <>
          <Link
            to="/app/dashboard"
            className="shrink-0 text-muted-foreground transition-colors hover:text-foreground"
          >
            Home
          </Link>
          {crumbs.length > 0 ? (
            <ChevronRight
              className="size-4 shrink-0 text-muted-foreground"
              aria-hidden="true"
            />
          ) : null}
        </>
      ) : null}
      {crumbs.map((crumb, index) => {
        const isLast = index === crumbs.length - 1
        return (
          <span key={crumb.pathname} className="flex min-w-0 items-center gap-1.5">
            {index > 0 ? (
              <ChevronRight
                className="size-4 shrink-0 text-muted-foreground"
                aria-hidden="true"
              />
            ) : null}
            {isLast ? (
              <span
                className="truncate font-medium text-foreground"
                aria-current="page"
              >
                {crumb.crumb}
              </span>
            ) : (
              <Link
                to={crumb.pathname}
                className="truncate text-muted-foreground transition-colors hover:text-foreground"
              >
                {crumb.crumb}
              </Link>
            )}
          </span>
        )
      })}
    </nav>
  )
}
