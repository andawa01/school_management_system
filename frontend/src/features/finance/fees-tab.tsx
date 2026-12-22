import type { components } from '@/api/schema'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'

import { FeeCategoriesPanel } from './fee-categories-panel'
import { FeeDiscountsPanel } from './fee-discounts-panel'
import { FeeStructuresPanel } from './fee-structures-panel'

type AcademicYear = components['schemas']['AcademicYearResponse']

export function FeesTab({ year }: { year: AcademicYear }) {
  return (
    <Tabs defaultValue="structures">
      <div className="overflow-x-auto">
        <TabsList>
          <TabsTrigger value="structures">Fee structures</TabsTrigger>
          <TabsTrigger value="categories">Fee categories</TabsTrigger>
          <TabsTrigger value="discounts">Fee discounts</TabsTrigger>
        </TabsList>
      </div>
      <TabsContent value="structures">
        <FeeStructuresPanel year={year} />
      </TabsContent>
      <TabsContent value="categories">
        <FeeCategoriesPanel />
      </TabsContent>
      <TabsContent value="discounts">
        <FeeDiscountsPanel year={year} />
      </TabsContent>
    </Tabs>
  )
}
