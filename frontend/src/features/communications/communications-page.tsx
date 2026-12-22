import { useState } from 'react'

import { PageHeader } from '@/components/page-header'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useAuth } from '@/features/auth/use-auth'

import { AcademicCalendarTab } from './academic-calendar-tab'
import { AnnouncementsTab } from './announcements-tab'
import { DeliveryTab } from './delivery-tab'
import { NotificationsTab } from './notifications-tab'

export function CommunicationsPage() {
  const { user } = useAuth()
  const permissions = user?.permissions ?? []
  const canReadNotifications = permissions.includes('notifications.read')
  const canReadAnnouncements = permissions.includes('announcements.read')
  const canReadCalendar = permissions.includes('academic_events.read')
  const canViewDelivery = permissions.includes('notifications.manage')

  const tabs: { value: string; label: string }[] = []
  if (canReadNotifications) {
    tabs.push({ value: 'notifications', label: 'Notifications' })
  }
  if (canReadAnnouncements) {
    tabs.push({ value: 'announcements', label: 'Announcements' })
  }
  if (canReadCalendar) {
    tabs.push({ value: 'calendar', label: 'Academic calendar' })
  }
  if (canViewDelivery) {
    tabs.push({ value: 'delivery', label: 'Delivery status' })
  }

  const [tab, setTab] = useState('')
  const activeTab = tabs.some((item) => item.value === tab)
    ? tab
    : (tabs[0]?.value ?? '')

  return (
    <div className="space-y-6">
      <PageHeader
        title="Communications"
        description="Notifications, announcements, the academic calendar and notification delivery status."
      />

      {tabs.length === 0 ? (
        <Alert>
          <AlertDescription>
            Your account has no communications permissions.
          </AlertDescription>
        </Alert>
      ) : (
        <Tabs value={activeTab} onValueChange={setTab}>
          <TabsList>
            {tabs.map((item) => (
              <TabsTrigger key={item.value} value={item.value}>
                {item.label}
              </TabsTrigger>
            ))}
          </TabsList>

          {canReadNotifications ? (
            <TabsContent value="notifications">
              <NotificationsTab />
            </TabsContent>
          ) : null}

          {canReadAnnouncements ? (
            <TabsContent value="announcements">
              <AnnouncementsTab />
            </TabsContent>
          ) : null}

          {canReadCalendar ? (
            <TabsContent value="calendar">
              <AcademicCalendarTab />
            </TabsContent>
          ) : null}

          {canViewDelivery ? (
            <TabsContent value="delivery">
              <DeliveryTab />
            </TabsContent>
          ) : null}
        </Tabs>
      )}
    </div>
  )
}
