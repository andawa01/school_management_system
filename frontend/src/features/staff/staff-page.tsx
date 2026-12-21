import { PageHeader } from '@/components/page-header'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useAuth } from '@/features/auth/use-auth'

import { DepartmentsTab } from './departments-tab'
import { StaffTab } from './staff-tab'

export function StaffPage() {
  const { user } = useAuth()
  const canManage = user?.permissions.includes('staff.manage') ?? false

  return (
    <div className="space-y-6">
      <PageHeader title="Staff" description="Staff records and departments." />

      <Tabs defaultValue="staff">
        <div className="overflow-x-auto">
          <TabsList>
            <TabsTrigger value="staff">Staff</TabsTrigger>
            <TabsTrigger value="departments">Departments</TabsTrigger>
          </TabsList>
        </div>
        <TabsContent value="staff">
          <StaffTab canManage={canManage} />
        </TabsContent>
        <TabsContent value="departments">
          <DepartmentsTab canManage={canManage} />
        </TabsContent>
      </Tabs>
    </div>
  )
}
