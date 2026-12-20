import { PageHeader } from '@/components/page-header'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'

export interface PlaceholderPageProps {
  title: string
  description: string
  phase: string
}

export function PlaceholderPage({ title, description, phase }: PlaceholderPageProps) {
  return (
    <div className="space-y-6">
      <PageHeader title={title} description={description} />
      <Card>
        <CardHeader>
          <CardTitle>{title}</CardTitle>
          <CardDescription>This screen is planned for {phase}.</CardDescription>
        </CardHeader>
        <CardContent className="text-sm text-muted-foreground">
          The layout is ready. The workflow will be connected to the backend API in{' '}
          {phase}.
        </CardContent>
      </Card>
    </div>
  )
}
