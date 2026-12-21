const ROLE_LABELS: Record<string, string> = {
  SCHOOL_ADMIN: 'School administrator',
  HEAD_TEACHER: 'Head teacher',
  TEACHER: 'Teacher',
  ACCOUNTANT: 'Accountant',
  RECEPTIONIST: 'Receptionist',
}

export function formatRoles(roles: string[]): string {
  return roles.map((role) => ROLE_LABELS[role] ?? role.replaceAll('_', ' ')).join(', ')
}
