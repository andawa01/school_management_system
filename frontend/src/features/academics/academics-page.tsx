import { PageHeader } from '@/components/page-header'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'

import { AcademicYearsTab } from './academic-years-tab'
import { ClassSectionsTab } from './class-sections-tab'
import { GradeLevelsTab } from './grade-levels-tab'
import { RoomsTab } from './rooms-tab'
import { SubjectsTab } from './subjects-tab'

export function AcademicsPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Academics"
        description="Manage academic years, terms, grade levels, class sections, subjects and rooms."
      />

      <Tabs defaultValue="years">
        <div className="overflow-x-auto">
          <TabsList>
            <TabsTrigger value="years">Academic years</TabsTrigger>
            <TabsTrigger value="grades">Grade levels</TabsTrigger>
            <TabsTrigger value="sections">Class sections</TabsTrigger>
            <TabsTrigger value="subjects">Subjects</TabsTrigger>
            <TabsTrigger value="rooms">Rooms</TabsTrigger>
          </TabsList>
        </div>
        <TabsContent value="years">
          <AcademicYearsTab />
        </TabsContent>
        <TabsContent value="grades">
          <GradeLevelsTab />
        </TabsContent>
        <TabsContent value="sections">
          <ClassSectionsTab />
        </TabsContent>
        <TabsContent value="subjects">
          <SubjectsTab />
        </TabsContent>
        <TabsContent value="rooms">
          <RoomsTab />
        </TabsContent>
      </Tabs>
    </div>
  )
}
