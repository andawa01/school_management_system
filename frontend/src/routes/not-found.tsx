import { Link } from 'react-router-dom'

import { PageHeader } from '@/components/page-header'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'

export function NotFoundPage() {
  return (
    <div className="space-y-6">
      <PageHeader title="Page not found" description="This address does not exist." />
      <Card>
        <CardHeader>
          <CardTitle>404</CardTitle>
          <CardDescription>The page you requested could not be found.</CardDescription>
        </CardHeader>
        <CardContent>
          <Button asChild>
            <Link to="/app/dashboard">Go to dashboard</Link>
          </Button>
        </CardContent>
      </Card>
    </div>
  )
}
