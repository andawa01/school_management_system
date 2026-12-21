import { PageHeader } from '@/components/page-header'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useAuth } from '@/features/auth/use-auth'

import { SchoolProfileForm } from './school-profile-form'
import { SystemSettings } from './system-settings'

export function SettingsPage() {
  const { user } = useAuth()
  const canManage = user?.permissions.includes('settings.manage') ?? false

  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings"
        description="Manage the school profile and system settings."
      />

      {canManage ? (
        <Tabs defaultValue="school">
          <TabsList>
            <TabsTrigger value="school">School profile</TabsTrigger>
            <TabsTrigger value="system">System settings</TabsTrigger>
          </TabsList>
          <TabsContent value="school">
            <SchoolProfileForm canManage />
          </TabsContent>
          <TabsContent value="system">
            <SystemSettings />
          </TabsContent>
        </Tabs>
      ) : (
        <SchoolProfileForm canManage={false} />
      )}
    </div>
  )
}
