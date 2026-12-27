# Phase 07 — Frontend Architecture

> **Abundance Zone Youth Management Platform**
> Framework: Next.js 15 (App Router) | Language: TypeScript | UI: ShadCN + Tailwind

---

## 1. Complete Folder Structure

```
frontend/
├── src/
│   ├── app/                            # Next.js App Router
│   │   ├── (auth)/                     # Auth route group (no dashboard layout)
│   │   │   ├── login/
│   │   │   │   └── page.tsx
│   │   │   ├── forgot-password/
│   │   │   │   └── page.tsx
│   │   │   ├── reset-password/
│   │   │   │   └── page.tsx
│   │   │   └── verify-email/
│   │   │       └── page.tsx
│   │   │
│   │   ├── (dashboard)/                # Protected dashboard route group
│   │   │   ├── layout.tsx              # Dashboard shell: sidebar + topbar
│   │   │   │
│   │   │   ├── overview/               # Role-adaptive home page
│   │   │   │   └── page.tsx
│   │   │   │
│   │   │   ├── branches/               # Super Admin only
│   │   │   │   ├── page.tsx            # Branch list
│   │   │   │   ├── create/
│   │   │   │   │   └── page.tsx
│   │   │   │   └── [branchId]/
│   │   │   │       ├── page.tsx        # Branch detail
│   │   │   │       └── edit/
│   │   │   │           └── page.tsx
│   │   │   │
│   │   │   ├── youths/                 # SA + BC
│   │   │   │   ├── page.tsx            # Youth list with filters
│   │   │   │   ├── add/
│   │   │   │   │   └── page.tsx
│   │   │   │   └── [youthId]/
│   │   │   │       ├── page.tsx        # Youth profile
│   │   │   │       └── edit/
│   │   │   │           └── page.tsx
│   │   │   │
│   │   │   ├── departments/            # SA + BC + DL
│   │   │   │   ├── page.tsx
│   │   │   │   ├── create/
│   │   │   │   │   └── page.tsx
│   │   │   │   └── [departmentId]/
│   │   │   │       ├── page.tsx
│   │   │   │       ├── attendance/
│   │   │   │       │   └── page.tsx
│   │   │   │       └── schedules/
│   │   │   │           └── page.tsx
│   │   │   │
│   │   │   ├── attendance/             # SA + BC + DL
│   │   │   │   ├── page.tsx            # Attendance overview
│   │   │   │   ├── record/
│   │   │   │   │   └── page.tsx        # Take attendance form
│   │   │   │   └── history/
│   │   │   │       └── page.tsx
│   │   │   │
│   │   │   ├── events/                 # All roles
│   │   │   │   ├── page.tsx            # Event calendar/list
│   │   │   │   ├── create/
│   │   │   │   │   └── page.tsx        # SA + BC only
│   │   │   │   └── [eventId]/
│   │   │   │       └── page.tsx
│   │   │   │
│   │   │   ├── finance/                # SA + BC
│   │   │   │   ├── page.tsx            # Finance overview
│   │   │   │   ├── pledges/
│   │   │   │   │   ├── page.tsx
│   │   │   │   │   └── [pledgeId]/
│   │   │   │   │       └── page.tsx
│   │   │   │   └── leaderboard/
│   │   │   │       └── page.tsx        # SA only
│   │   │   │
│   │   │   ├── analytics/              # SA + BC
│   │   │   │   ├── page.tsx            # Main analytics dashboard
│   │   │   │   ├── attendance/
│   │   │   │   │   └── page.tsx
│   │   │   │   └── departments/
│   │   │   │       └── page.tsx
│   │   │   │
│   │   │   ├── notifications/          # All roles
│   │   │   │   └── page.tsx
│   │   │   │
│   │   │   └── profile/                # All roles
│   │   │       └── page.tsx
│   │   │
│   │   ├── (youth-portal)/             # Youth Member portal
│   │   │   ├── layout.tsx              # Simplified layout for youth
│   │   │   ├── my-profile/
│   │   │   │   └── page.tsx
│   │   │   ├── my-attendance/
│   │   │   │   └── page.tsx
│   │   │   ├── events/
│   │   │   │   └── page.tsx
│   │   │   ├── notifications/
│   │   │   │   └── page.tsx
│   │   │   └── ai-bible/               # Youth AI features
│   │   │       └── page.tsx
│   │   │
│   │   ├── unauthorized/
│   │   │   └── page.tsx
│   │   ├── not-found.tsx
│   │   ├── error.tsx
│   │   ├── loading.tsx
│   │   ├── layout.tsx                  # Root layout (ThemeProvider, QueryProvider)
│   │   └── globals.css
│   │
│   ├── components/
│   │   ├── ui/                         # ShadCN generated components (Glass Theme UI)
│   │   │   ├── button.tsx
│   │   │   ├── input.tsx
│   │   │   ├── card.tsx
│   │   │   ├── table.tsx
│   │   │   ├── chart.tsx
│   │   │   └── ...
│   │   │
│   │   ├── layout/                     # Dashboard layout components
│   │   │   ├── Sidebar.tsx
│   │   │   ├── SidebarNav.tsx
│   │   │   ├── Topbar.tsx
│   │   │   ├── NotificationBell.tsx
│   │   │   └── UserMenu.tsx
│   │   │
│   │   ├── shared/                     # Reusable across all features
│   │   │   ├── DataTable.tsx           # TanStack Table wrapper
│   │   │   ├── PageHeader.tsx          # Page title + breadcrumb + actions
│   │   │   ├── StatCard.tsx            # Dashboard stat widget
│   │   │   ├── EmptyState.tsx
│   │   │   ├── LoadingSpinner.tsx
│   │   │   ├── ConfirmDialog.tsx
│   │   │   ├── FileUpload.tsx
│   │   │   ├── SearchInput.tsx
│   │   │   ├── Pagination.tsx
│   │   │   └── RoleGuard.tsx           # Conditional render by role
│   │   │
│   │   ├── charts/                     # Recharts wrappers
│   │   │   ├── AttendanceLineChart.tsx
│   │   │   ├── AttendanceHeatmap.tsx
│   │   │   ├── BranchComparisonBar.tsx
│   │   │   ├── DepartmentRadarChart.tsx
│   │   │   └── FinancialAreaChart.tsx
│   │   │
│   │   ├── features/                   # Feature-specific components
│   │   │   ├── auth/
│   │   │   │   ├── LoginForm.tsx
│   │   │   │   ├── ForgotPasswordForm.tsx
│   │   │   │   └── ResetPasswordForm.tsx
│   │   │   │
│   │   │   ├── youths/
│   │   │   │   ├── YouthCard.tsx
│   │   │   │   ├── YouthForm.tsx
│   │   │   │   ├── YouthProfileHeader.tsx
│   │   │   │   ├── YouthStatusBadge.tsx
│   │   │   │   └── YouthFilters.tsx
│   │   │   │
│   │   │   ├── attendance/
│   │   │   │   ├── AttendanceRoster.tsx
│   │   │   │   ├── AttendanceStatusSelect.tsx
│   │   │   │   └── BulkAttendanceForm.tsx
│   │   │   │
│   │   │   ├── finance/
│   │   │   │   ├── PledgeCard.tsx
│   │   │   │   ├── ReceiptUpload.tsx
│   │   │   │   └── FinancialLeaderboard.tsx
│   │   │   │
│   │   │   └── ai/
│   │   │       ├── AIFloatingButton.tsx     # Fixed floating AI button
│   │   │       ├── AIChatPanel.tsx          # Slide-over chat panel
│   │   │       ├── AIMessageBubble.tsx
│   │   │       └── BibleVerseCard.tsx
│   │   │
│   │   └── providers/
│   │       ├── QueryProvider.tsx
│   │       ├── ThemeProvider.tsx
│   │       └── AuthProvider.tsx
│   │
│   ├── hooks/                          # Custom React hooks
│   │   ├── useAuth.ts
│   │   ├── useYouths.ts
│   │   ├── useBranches.ts
│   │   ├── useDepartments.ts
│   │   ├── useAttendance.ts
│   │   ├── useEvents.ts
│   │   ├── usePledges.ts
│   │   ├── useNotifications.ts
│   │   ├── useAnalytics.ts
│   │   └── useAI.ts
│   │
│   ├── stores/                         # Zustand stores
│   │   ├── auth.store.ts
│   │   ├── ui.store.ts
│   │   └── notifications.store.ts
│   │
│   ├── lib/
│   │   ├── api-client.ts               # Axios instance + interceptors
│   │   ├── api/                        # API function modules
│   │   │   ├── auth.api.ts
│   │   │   ├── branches.api.ts
│   │   │   ├── youths.api.ts
│   │   │   ├── departments.api.ts
│   │   │   ├── attendance.api.ts
│   │   │   ├── events.api.ts
│   │   │   ├── finance.api.ts
│   │   │   ├── notifications.api.ts
│   │   │   ├── analytics.api.ts
│   │   │   └── ai.api.ts
│   │   ├── utils.ts                    # cn(), formatDate(), formatCurrency()
│   │   ├── validations/                # Zod schemas
│   │   │   ├── auth.schema.ts
│   │   │   ├── youth.schema.ts
│   │   │   └── pledge.schema.ts
│   │   └── constants.ts
│   │
│   └── types/
│       ├── auth.types.ts
│       ├── branch.types.ts
│       ├── youth.types.ts
│       ├── department.types.ts
│       ├── attendance.types.ts
│       ├── event.types.ts
│       ├── finance.types.ts
│       ├── notification.types.ts
│       ├── analytics.types.ts
│       └── api.types.ts
│
├── public/
│   ├── logo.svg
│   ├── logo-dark.svg
│   └── images/
│
├── middleware.ts                       # Auth + route protection
├── next.config.ts
├── tailwind.config.ts
├── tsconfig.json
├── .env.local
└── package.json
```

---

## 2. Dashboard Layout Architecture

### Layout Component (`(dashboard)/layout.tsx`)

```tsx
// app/(dashboard)/layout.tsx
import { Sidebar } from '@/components/layout/Sidebar'
import { Topbar } from '@/components/layout/Topbar'
import { AIFloatingButton } from '@/components/features/ai/AIFloatingButton'

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex h-screen bg-background overflow-hidden">
      <Sidebar />
      <div className="flex-1 flex flex-col overflow-hidden">
        <Topbar />
        <main className="flex-1 overflow-y-auto p-6">
          {children}
        </main>
      </div>
      <AIFloatingButton />
    </div>
  )
}
```

### Role-Adaptive Sidebar Navigation

```tsx
// components/layout/SidebarNav.tsx
const NAV_ITEMS: Record<UserRole, NavItem[]> = {
  SUPER_ADMIN: [
    { icon: LayoutDashboard, label: 'Overview', href: '/overview' },
    { icon: GitBranch, label: 'Branches', href: '/branches' },
    { icon: Users, label: 'Youths', href: '/youths' },
    { icon: Layers, label: 'Departments', href: '/departments' },
    { icon: CalendarCheck, label: 'Attendance', href: '/attendance' },
    { icon: Calendar, label: 'Events', href: '/events' },
    { icon: Wallet, label: 'Finance', href: '/finance' },
    { icon: BarChart3, label: 'Analytics', href: '/analytics' },
    { icon: Bell, label: 'Notifications', href: '/notifications' },
  ],
  BRANCH_COORDINATOR: [
    { icon: LayoutDashboard, label: 'Overview', href: '/overview' },
    { icon: Users, label: 'Youths', href: '/youths' },
    { icon: Layers, label: 'Departments', href: '/departments' },
    { icon: CalendarCheck, label: 'Attendance', href: '/attendance' },
    { icon: Calendar, label: 'Events', href: '/events' },
    { icon: Wallet, label: 'Finance', href: '/finance' },
    { icon: BarChart3, label: 'Analytics', href: '/analytics' },
  ],
  DEPARTMENT_LEADER: [
    { icon: LayoutDashboard, label: 'Overview', href: '/overview' },
    { icon: Users, label: 'Members', href: '/departments' },
    { icon: CalendarCheck, label: 'Attendance', href: '/attendance' },
    { icon: Calendar, label: 'Events', href: '/events' },
  ],
  YOUTH_MEMBER: [
    { icon: UserCircle, label: 'My Profile', href: '/my-profile' },
    { icon: CalendarCheck, label: 'My Attendance', href: '/my-attendance' },
    { icon: Calendar, label: 'Events', href: '/events' },
    { icon: Bell, label: 'Notifications', href: '/notifications' },
    { icon: BookOpen, label: 'Bible AI', href: '/ai-bible' },
  ],
}
```

---

## 3. Key Component Implementations

### RoleGuard Component

```tsx
// components/shared/RoleGuard.tsx
'use client'
import { useAuthStore } from '@/stores/auth.store'

interface RoleGuardProps {
  allowedRoles: UserRole[]
  children: React.ReactNode
  fallback?: React.ReactNode
}

export function RoleGuard({ allowedRoles, children, fallback = null }: RoleGuardProps) {
  const user = useAuthStore((state) => state.user)
  if (!user || !allowedRoles.includes(user.role)) {
    return <>{fallback}</>
  }
  return <>{children}</>
}

// Usage:
// <RoleGuard allowedRoles={['SUPER_ADMIN']}>
//   <DeleteBranchButton />
// </RoleGuard>
```

### StatCard Component

```tsx
// components/shared/StatCard.tsx
interface StatCardProps {
  title: string
  value: string | number
  change?: number        // % change vs previous period
  icon: LucideIcon
  trend?: 'up' | 'down' | 'neutral'
  href?: string
}

export function StatCard({ title, value, change, icon: Icon, trend, href }: StatCardProps) {
  return (
    <Card className="hover:shadow-md transition-shadow">
      <CardHeader className="flex flex-row items-center justify-between pb-2">
        <CardTitle className="text-sm font-medium text-muted-foreground">{title}</CardTitle>
        <div className="rounded-full bg-primary/10 p-2">
          <Icon className="h-4 w-4 text-primary" />
        </div>
      </CardHeader>
      <CardContent>
        <div className="text-2xl font-bold">{value}</div>
        {change !== undefined && (
          <p className={cn("text-xs mt-1", trend === 'up' ? 'text-green-600' : 'text-red-600')}>
            {trend === 'up' ? '↑' : '↓'} {Math.abs(change)}% from last period
          </p>
        )}
      </CardContent>
    </Card>
  )
}
```

### AI Floating Button

```tsx
// components/features/ai/AIFloatingButton.tsx
'use client'
import { useState } from 'react'
import { useUIStore } from '@/stores/ui.store'
import { AIChatPanel } from './AIChatPanel'

export function AIFloatingButton() {
  const { aiPanelOpen, toggleAIPanel } = useUIStore()

  return (
    <>
      <button
        onClick={toggleAIPanel}
        className={cn(
          "fixed bottom-6 right-6 z-50",
          "w-14 h-14 rounded-full shadow-lg",
          "bg-gradient-to-br from-blue-600 to-purple-600",
          "flex items-center justify-center",
          "hover:scale-110 transition-transform",
          "text-white"
        )}
        aria-label="Open AI Assistant"
      >
        <Sparkles className="h-6 w-6" />
      </button>

      <AIChatPanel open={aiPanelOpen} onClose={() => toggleAIPanel()} />
    </>
  )
}
```

### DataTable Component (TanStack Table)

```tsx
// components/shared/DataTable.tsx
'use client'
import {
  useReactTable, getCoreRowModel, getSortedRowModel,
  flexRender, ColumnDef, SortingState
} from '@tanstack/react-table'

interface DataTableProps<TData> {
  data: TData[]
  columns: ColumnDef<TData>[]
  isLoading?: boolean
  onRowClick?: (row: TData) => void
}

export function DataTable<TData>({ data, columns, isLoading, onRowClick }: DataTableProps<TData>) {
  const [sorting, setSorting] = useState<SortingState>([])

  const table = useReactTable({
    data,
    columns,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
  })

  if (isLoading) return <TableSkeleton columns={columns.length} rows={10} />

  return (
    <div className="rounded-md border">
      <Table>
        <TableHeader>
          {table.getHeaderGroups().map(headerGroup => (
            <TableRow key={headerGroup.id}>
              {headerGroup.headers.map(header => (
                <TableHead key={header.id}>
                  {flexRender(header.column.columnDef.header, header.getContext())}
                </TableHead>
              ))}
            </TableRow>
          ))}
        </TableHeader>
        <TableBody>
          {table.getRowModel().rows.map(row => (
            <TableRow
              key={row.id}
              onClick={() => onRowClick?.(row.original)}
              className={onRowClick ? 'cursor-pointer hover:bg-muted/50' : ''}
            >
              {row.getVisibleCells().map(cell => (
                <TableCell key={cell.id}>
                  {flexRender(cell.column.columnDef.cell, cell.getContext())}
                </TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}
```

---

## 4. State Management Pattern

### TanStack Query Setup

```tsx
// components/providers/QueryProvider.tsx
'use client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { ReactQueryDevtools } from '@tanstack/react-query-devtools'
import { useState } from 'react'

export function QueryProvider({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(() => new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 60 * 1000,          // 1 minute
        retry: 1,
        refetchOnWindowFocus: false,
      },
    },
  }))

  return (
    <QueryClientProvider client={queryClient}>
      {children}
      <ReactQueryDevtools initialIsOpen={false} />
    </QueryClientProvider>
  )
}
```

### Custom Hook Pattern

```typescript
// hooks/useYouths.ts
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { youthsApi } from '@/lib/api/youths.api'

const QUERY_KEY = 'youths'

export function useYouths(params?: YouthsParams) {
  return useQuery({
    queryKey: [QUERY_KEY, params],
    queryFn: () => youthsApi.list(params),
  })
}

export function useYouth(id: string) {
  return useQuery({
    queryKey: [QUERY_KEY, id],
    queryFn: () => youthsApi.getById(id),
    enabled: !!id,
  })
}

export function useCreateYouth() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: youthsApi.create,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [QUERY_KEY] })
    },
  })
}
```

---

## 5. Form Validation Pattern (Zod + React Hook Form)

```typescript
// lib/validations/youth.schema.ts
import { z } from 'zod'

export const youthFormSchema = z.object({
  fullname: z.string().min(2, 'Full name must be at least 2 characters').max(150),
  email: z.string().email('Invalid email').optional().or(z.literal('')),
  phone: z.string().regex(/^\+?[0-9]{10,15}$/, 'Invalid phone number').optional(),
  gender: z.enum(['MALE', 'FEMALE']),
  date_of_birth: z.string().optional(),
  address: z.string().max(500).optional(),
  branch_id: z.string().uuid('Invalid branch'),
  department_id: z.string().uuid().optional(),
  is_baptized: z.boolean().default(false),
  is_born_again: z.boolean().default(false),
  is_worker: z.boolean().default(false),
  membership_status: z.enum(['ACTIVE', 'INACTIVE', 'SUSPENDED', 'TRANSFERRED']).default('ACTIVE'),
})

export type YouthFormValues = z.infer<typeof youthFormSchema>
```

```tsx
// components/features/youths/YouthForm.tsx
const form = useForm<YouthFormValues>({
  resolver: zodResolver(youthFormSchema),
  defaultValues: { membership_status: 'ACTIVE', is_baptized: false, ... }
})
```

---

## 6. Theme Configuration (Glass UI Dark/Light Mode)

```tsx
// app/layout.tsx
import { ThemeProvider } from '@/components/providers/ThemeProvider'

export default function RootLayout({ children }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <ThemeProvider attribute="class" defaultTheme="system" enableSystem>
          <QueryProvider>
            {children}
          </QueryProvider>
        </ThemeProvider>
      </body>
    </html>
  )
}
```

```css
/* app/globals.css — CSS Variables for theme */
:root {
  --background: 0 0% 100%;
  --foreground: 222.2 84% 4.9%;
  --primary: 221.2 83.2% 53.3%;
  --primary-foreground: 210 40% 98%;
  --brand-gold: 43 74% 53%;
  --brand-purple: 263 70% 50%;
}

.dark {
  --background: 222.2 84% 4.9%;
  --foreground: 210 40% 98%;
  --primary: 217.2 91.2% 59.8%;
}
```

---

## 7. Environment Variables (Frontend)

```bash
# .env.local
NEXT_PUBLIC_API_URL=https://api.abundancezone.org
NEXT_PUBLIC_SUPABASE_URL=https://xxx.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=xxx
NEXT_PUBLIC_APP_URL=https://app.abundancezone.org

# Not exposed to client
NEXTAUTH_SECRET=xxx  # If using NextAuth
```
