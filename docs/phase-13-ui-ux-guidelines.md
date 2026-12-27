# Phase 13 — UI/UX Guidelines

> **Abundance Zone Youth Management Platform**
> Design System: Tailwind CSS v4 + ShadCN Glass UI | Theme: Ministry Aesthetic | Fonts: Inter + Playfair Display

---

## 1. Design Philosophy

| Principle                | Implementation                                                        |
| ------------------------ | --------------------------------------------------------------------- |
| **Ministry-first** | Warm, welcoming tones (gold/amber accents) — not cold corporate blue |
| **Data clarity**   | Charts and stats front-and-center on dashboards                       |
| **Mobile-first**   | Most coordinators use phones — every view works on 375px+            |
| **Accessible**     | WCAG AA contrast ratios, keyboard navigation, screen reader labels    |
| **Consistent**     | Every card, table, and form follows the same pattern across modules   |

---

## 2. Color System

```css
/* frontend/src/app/globals.css */

:root {
  /* ── Brand Colors ── */
  --brand-gold:         #D4A843;   /* Primary accent — warmth, excellence */
  --brand-gold-light:   #F5D98C;
  --brand-gold-dark:    #A07A25;

  --brand-purple:       #5B21B6;   /* Secondary accent — spirituality */
  --brand-purple-light: #8B5CF6;
  --brand-purple-dark:  #3B0764;

  /* ── Semantic Colors (Light Mode) ── */
  --background:         0 0% 100%;
  --foreground:         224 71% 4%;

  --card:               0 0% 100%;
  --card-foreground:    224 71% 4%;

  --primary:            43 74% 49%;         /* brand-gold */
  --primary-foreground: 0 0% 100%;

  --secondary:          263 70% 50%;        /* brand-purple */
  --secondary-foreground: 0 0% 100%;

  --muted:              220 14% 96%;
  --muted-foreground:   220 9% 46%;

  --accent:             43 74% 95%;
  --accent-foreground:  43 74% 25%;

  --destructive:        0 84% 60%;
  --destructive-foreground: 0 0% 100%;

  --border:             220 13% 91%;
  --input:              220 13% 91%;
  --ring:               43 74% 49%;

  /* Status Colors */
  --success:            142 71% 45%;
  --warning:            45 96% 58%;
  --info:               199 89% 48%;

  /* ── Chart Colors ── */
  --chart-1:  43 74% 49%;    /* gold */
  --chart-2:  263 70% 50%;   /* purple */
  --chart-3:  142 71% 45%;   /* green */
  --chart-4:  199 89% 48%;   /* blue */
  --chart-5:  0 84% 60%;     /* red */

  --radius: 0.625rem;
}

.dark {
  --background:         224 71% 4%;
  --foreground:         210 20% 98%;

  --card:               224 71% 8%;
  --card-foreground:    210 20% 98%;

  --primary:            43 74% 55%;
  --primary-foreground: 224 71% 4%;

  --muted:              215 28% 17%;
  --muted-foreground:   217 11% 65%;

  --accent:             43 74% 15%;
  --accent-foreground:  43 74% 80%;

  --border:             215 28% 17%;
  --input:              215 28% 17%;
}
```

---

## 3. Typography

```css
/* Font imports in layout.tsx */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=Playfair+Display:wght@700&display=swap');

:root {
  --font-sans: 'Inter', system-ui, sans-serif;
  --font-heading: 'Playfair Display', Georgia, serif;
}
```

| Usage                         | Font             | Weight | Size           |
| ----------------------------- | ---------------- | ------ | -------------- |
| Body text                     | Inter            | 400    | 14px / 1rem    |
| Labels, captions              | Inter            | 400    | 12px / 0.75rem |
| UI elements (buttons, inputs) | Inter            | 500    | 14px           |
| Section headings (h3, h4)     | Inter            | 600    | 18–20px       |
| Page titles (h1, h2)          | Inter            | 700    | 24–30px       |
| Dashboard hero stats          | Inter            | 700    | 36–48px       |
| Module/brand headings         | Playfair Display | 700    | 28–36px       |

```typescript
// tailwind.config.ts typography scale
fontFamily: {
  sans: ["var(--font-sans)"],
  heading: ["var(--font-heading)"],
},
fontSize: {
  "display-lg": ["3rem",    { lineHeight: "1.15", letterSpacing: "-0.02em" }],
  "display":    ["2.25rem", { lineHeight: "1.2",  letterSpacing: "-0.01em" }],
  "h1":         ["1.875rem",{ lineHeight: "1.3" }],
  "h2":         ["1.5rem",  { lineHeight: "1.35" }],
  "h3":         ["1.25rem", { lineHeight: "1.4" }],
  "h4":         ["1.125rem",{ lineHeight: "1.4" }],
},
```

---

## 4. Spacing & Layout Grid

```
Mobile:   375px  — 1 column, 16px horizontal padding
Tablet:   768px  — 2 columns, 24px padding
Desktop:  1024px — sidebar (240px) + content area, 32px padding
Wide:     1280px — sidebar (280px) + content area

Spacing scale (Tailwind defaults + custom):
  4px  = space-1
  8px  = space-2
  12px = space-3
  16px = space-4  ← standard card padding
  20px = space-5
  24px = space-6  ← section gaps
  32px = space-8  ← page section gaps
  48px = space-12 ← major section dividers
```

---

## 5. Dashboard Card Patterns

### Stat Card (KPI)

```tsx
// src/components/shared/StatCard.tsx
interface StatCardProps {
  title: string;
  value: string | number;
  change?: { value: number; label: string };
  icon: React.ComponentType<{ className?: string }>;
  variant?: "default" | "gold" | "purple" | "success" | "warning";
  loading?: boolean;
}

export function StatCard({ title, value, change, icon: Icon, variant = "default", loading }: StatCardProps) {
  const variantStyles = {
    default: "border-border",
    gold: "border-amber-300 bg-amber-50 dark:bg-amber-950/30",
    purple: "border-purple-300 bg-purple-50 dark:bg-purple-950/30",
    success: "border-green-300 bg-green-50 dark:bg-green-950/30",
    warning: "border-orange-300 bg-orange-50 dark:bg-orange-950/30",
  };

  return (
    <Card className={cn("relative overflow-hidden border-l-4", variantStyles[variant])}>
      <CardContent className="p-6">
        <div className="flex items-center justify-between">
          <div className="space-y-1">
            <p className="text-sm font-medium text-muted-foreground">{title}</p>
            {loading ? (
              <Skeleton className="h-8 w-24" />
            ) : (
              <p className="text-3xl font-bold tracking-tight">{value}</p>
            )}
          </div>
          <div className={cn("rounded-full p-3", variantStyles[variant])}>
            <Icon className="h-6 w-6" />
          </div>
        </div>
        {change && !loading && (
          <div className={cn("mt-3 flex items-center gap-1 text-sm",
            change.value >= 0 ? "text-green-600" : "text-red-500"
          )}>
            {change.value >= 0 ? <TrendingUp className="h-3 w-3" /> : <TrendingDown className="h-3 w-3" />}
            <span>{Math.abs(change.value)}% {change.label}</span>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
```

---

## 6. Table Design Pattern

All data tables use **TanStack Table v8** with consistent styling:

```tsx
// Standard table features expected on every data table:
// - Column sorting (click header)
// - Global search input (top-left)
// - Pagination (bottom: "Showing 1-10 of 45 records")
// - Row actions (dropdown: Edit, View, Delete)
// - Bulk selection with bulk action toolbar
// - Loading skeleton (5 placeholder rows)
// - Empty state (icon + message + optional CTA)

const columnHelper = createColumnHelper<Youth>();

const columns = [
  columnHelper.display({
    id: "select",
    header: ({ table }) => (
      <Checkbox
        checked={table.getIsAllPageRowsSelected()}
        onCheckedChange={(v) => table.toggleAllPageRowsSelected(!!v)}
        aria-label="Select all"
      />
    ),
    cell: ({ row }) => (
      <Checkbox
        checked={row.getIsSelected()}
        onCheckedChange={(v) => row.toggleSelected(!!v)}
        aria-label="Select row"
      />
    ),
  }),
  columnHelper.accessor("fullname", {
    header: "Name",
    cell: ({ row }) => (
      <div className="flex items-center gap-3">
        <Avatar className="h-8 w-8">
          <AvatarImage src={row.original.profile_image_url} />
          <AvatarFallback>{row.original.fullname.slice(0, 2).toUpperCase()}</AvatarFallback>
        </Avatar>
        <div>
          <p className="font-medium">{row.original.fullname}</p>
          <p className="text-xs text-muted-foreground">{row.original.phone}</p>
        </div>
      </div>
    ),
  }),
  // ... more columns
  columnHelper.display({
    id: "actions",
    cell: ({ row }) => (
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button variant="ghost" className="h-8 w-8 p-0">
            <MoreHorizontal className="h-4 w-4" />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          <DropdownMenuItem onClick={() => onView(row.original.id)}>View Profile</DropdownMenuItem>
          <DropdownMenuItem onClick={() => onEdit(row.original.id)}>Edit</DropdownMenuItem>
          <DropdownMenuSeparator />
          <DropdownMenuItem className="text-destructive" onClick={() => onDelete(row.original.id)}>
            Delete
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    ),
  }),
];
```

---

## 7. Form Design Patterns

All forms follow this structure:

```tsx
// Consistent form layout pattern
<Form {...form}>
  <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-6">

    {/* Section with optional divider */}
    <div className="space-y-4">
      <h3 className="font-semibold text-base">Personal Information</h3>
      <Separator />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <FormField
          control={form.control}
          name="fullname"
          render={({ field }) => (
            <FormItem>
              <FormLabel>Full Name <span className="text-destructive">*</span></FormLabel>
              <FormControl>
                <Input placeholder="e.g. Emmanuel Okonkwo" {...field} />
              </FormControl>
              <FormMessage />  {/* Zod error message */}
            </FormItem>
          )}
        />
        {/* More fields... */}
      </div>
    </div>

    {/* Submit row */}
    <div className="flex items-center justify-end gap-3 pt-2">
      <Button type="button" variant="outline" onClick={onCancel}>
        Cancel
      </Button>
      <Button type="submit" disabled={form.formState.isSubmitting}>
        {form.formState.isSubmitting && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
        {isEditing ? "Save Changes" : "Create Youth"}
      </Button>
    </div>

  </form>
</Form>
```

---

## 8. Attendance Heatmap Visual Design

```tsx
// The heatmap shows 12 weeks × 7 days attendance pattern
// Each cell represents one event day

type HeatmapValue = 0 | 1 | 2;  // 0=absent, 1=late, 2=present

const CELL_COLORS: Record<HeatmapValue, string> = {
  0: "bg-muted border border-border",                         // Absent
  1: "bg-amber-200 dark:bg-amber-900 border border-amber-300", // Late
  2: "bg-green-500 dark:bg-green-600 border border-green-600", // Present
};

// Cell size: 14px × 14px on desktop, 10px × 10px on mobile
// Gap between cells: 2px
// Month labels above columns
// Day labels (M T W T F S S) on left
```

---

## 9. Chart Standards (Recharts)

```tsx
// Consistent chart configuration across all analytics views

// ── Bar Chart (Attendance per Week) ──
<ResponsiveContainer width="100%" height={280}>
  <BarChart data={data} margin={{ top: 4, right: 4, left: -20, bottom: 0 }}>
    <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
    <XAxis
      dataKey="week"
      tick={{ fontSize: 12, fill: "hsl(var(--muted-foreground))" }}
      tickLine={false}
      axisLine={false}
    />
    <YAxis
      tick={{ fontSize: 12, fill: "hsl(var(--muted-foreground))" }}
      tickLine={false}
      axisLine={false}
    />
    <Tooltip
      contentStyle={{
        backgroundColor: "hsl(var(--card))",
        border: "1px solid hsl(var(--border))",
        borderRadius: "6px",
        fontSize: "12px",
      }}
    />
    <Bar dataKey="present" fill="hsl(var(--chart-1))" radius={[4, 4, 0, 0]} />
  </BarChart>
</ResponsiveContainer>

// ── Pie Chart (Gender/Status Distribution) ──
const CHART_COLORS = [
  "hsl(var(--chart-1))",
  "hsl(var(--chart-2))",
  "hsl(var(--chart-3))",
  "hsl(var(--chart-4))",
  "hsl(var(--chart-5))",
];
```

---

## 10. Loading States & Skeletons

```tsx
// Every data-dependent view must show skeleton while loading

// Stat cards loading
<div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
  {Array.from({ length: 4 }).map((_, i) => (
    <Card key={i} className="p-6">
      <Skeleton className="h-4 w-24 mb-3" />
      <Skeleton className="h-8 w-16 mb-2" />
      <Skeleton className="h-3 w-20" />
    </Card>
  ))}
</div>

// Table loading
<div className="space-y-2">
  {Array.from({ length: 5 }).map((_, i) => (
    <Skeleton key={i} className="h-14 w-full rounded-md" />
  ))}
</div>
```

---

## 11. Empty States

```tsx
// EmptyState component for all zero-data scenarios
interface EmptyStateProps {
  icon: React.ComponentType<{ className?: string }>;
  title: string;
  description: string;
  action?: { label: string; onClick: () => void };
}

export function EmptyState({ icon: Icon, title, description, action }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center py-16 text-center">
      <div className="mb-4 rounded-full bg-muted p-4">
        <Icon className="h-8 w-8 text-muted-foreground" />
      </div>
      <h3 className="mb-1 text-lg font-semibold">{title}</h3>
      <p className="mb-4 max-w-sm text-sm text-muted-foreground">{description}</p>
      {action && (
        <Button onClick={action.onClick} size="sm">
          {action.label}
        </Button>
      )}
    </div>
  );
}

// Usage examples:
// <EmptyState icon={Users} title="No youths registered" description="Add your first youth member to get started." action={{ label: "Add Youth", onClick: () => setOpen(true) }} />
// <EmptyState icon={CalendarDays} title="No attendance recorded" description="Attendance records will appear here once added." />
```

---

## 12. Notification Badge Design

```tsx
// Notification bell with unread count badge
<Button variant="ghost" size="icon" className="relative">
  <Bell className="h-5 w-5" />
  {unreadCount > 0 && (
    <span className={cn(
      "absolute -right-0.5 -top-0.5 flex h-4 w-4 items-center justify-center",
      "rounded-full bg-destructive text-[10px] font-bold text-white",
      unreadCount > 99 && "h-5 w-5 text-[9px]"
    )}>
      {unreadCount > 99 ? "99+" : unreadCount}
    </span>
  )}
</Button>
```

---

## 13. AI Chat Panel Design

```tsx
// AI floating button + slide-over panel

// Floating button (bottom-right, always visible for authorized roles)
<div className="fixed bottom-6 right-6 z-50">
  <Button
    onClick={() => setOpen(true)}
    className="h-14 w-14 rounded-full shadow-lg bg-brand-gold hover:bg-brand-gold-dark"
  >
    <Sparkles className="h-6 w-6" />
    <span className="sr-only">Open AI Assistant</span>
  </Button>
</div>

// Chat message bubbles
// User message: right-aligned, brand-gold background
// AI message: left-aligned, card background with subtle border
// Timestamp shown on hover

// Chat input area:
// - Textarea (auto-expanding, max 4 rows)
// - Send button (disabled when empty or loading)
// - Quick action chips: "Attendance Summary", "Show Top Departments", "Bible Verse"
```

---

## 14. Accessibility Guidelines

| Rule           | Implementation                                                          |
| -------------- | ----------------------------------------------------------------------- |
| Color contrast | All text meets WCAG AA (4.5:1 for body, 3:1 for large text)             |
| Focus visible  | ShadCN provides`:focus-visible` rings on all interactive elements     |
| Screen readers | All icons have`aria-label` or `sr-only` text                        |
| Form labels    | Every input has an associated`<label>` via `FormLabel`              |
| Tables         | `<thead>` with `scope="col"`, `aria-label` on sortable columns    |
| Modals         | Focus trapped inside dialog,`aria-modal="true"`, Escape closes        |
| Loading        | `aria-busy="true"` on loading containers, skeleton has `aria-label` |
| Images         | `alt` text on all meaningful images; decorative images get `alt=""` |

---

## 15. Responsive Breakpoints Summary

```
Base (0px+):  Stack all columns, full-width cards, collapsed sidebar
sm (640px+):  2-column stat cards
md (768px+):  2-column form grids, wider tables
lg (1024px+): Sidebar visible (fixed), main content area begins
xl (1280px+): Wider sidebar (280px), more table columns visible
2xl (1536px+): Max-width content container (1400px)
```

```typescript
// tailwind.config.ts — screens match ShadCN defaults
screens: {
  sm: "640px",
  md: "768px",
  lg: "1024px",
  xl: "1280px",
  "2xl": "1536px",
},
```
