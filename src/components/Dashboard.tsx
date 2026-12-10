import { useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { getCars, type Car } from '../api'
import { buildDashboard } from '../lib/dashboard'

const money = (value: number) =>
  new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 0
  }).format(value || 0)

function Card({ label, value, tone, hint }: { label: string; value: string; tone?: 'good' | 'bad'; hint?: string }) {
  const color = tone === 'good' ? 'text-brand' : tone === 'bad' ? 'text-red-400' : ''
  return (
    <div className="rounded-lg border border-slate-800 bg-slate-900/70 p-3">
      <div className="text-xs text-slate-400">{label}</div>
      <div className={`mt-1 text-xl font-semibold ${color}`}>{value}</div>
      {hint && <div className="mt-1 text-xs text-slate-500">{hint}</div>}
    </div>
  )
}

export default function Dashboard() {
  const { data: cars = [], isLoading, isError } = useQuery<Car[]>({
    queryKey: ['cars'],
    queryFn: getCars
  })
  const d = useMemo(() => buildDashboard(cars), [cars])

  if (isLoading) return <p className="text-sm text-slate-400">Loading dashboard...</p>
  if (isError) return <p className="text-sm text-red-400">Could not load vehicles.</p>

  const maxUnits = Math.max(1, ...d.buckets.map((b) => b.units))
  const maxProfit = Math.max(1, ...d.months.map((m) => Math.abs(m.profit)))
  const alertRows = [
    { count: d.alerts.missingPurchaseDate, text: 'inventory vehicle(s) have no purchase date, so their age is unknown' },
    { count: d.alerts.missingPurchasePrice, text: 'inventory vehicle(s) have no purchase price, so cost is understated' },
    { count: d.alerts.soldWithoutDate, text: 'sold vehicle(s) have no sold date and are excluded from sales figures' },
    { count: d.alerts.pricedBelowCost, text: 'inventory vehicle(s) are priced below total cost' }
  ].filter((row) => row.count > 0)

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold">Dashboard</h1>
          <p className="text-sm text-slate-400">Lot snapshot as of today</p>
        </div>
        <div className="flex gap-2">
          <Link to="/add" className="rounded-md bg-brand px-3 py-2 text-sm font-medium text-white">Add car</Link>
          <Link to="/reports" className="rounded-md border border-slate-700 px-3 py-2 text-sm text-slate-200 hover:bg-slate-800">Reports</Link>
        </div>
      </div>

      {alertRows.length > 0 && (
        <div className="rounded-md border border-amber-500/40 bg-amber-500/10 p-3 text-sm text-amber-200">
          {alertRows.map((row) => (
            <div key={row.text}>{row.count} {row.text}.</div>
          ))}
        </div>
      )}

      <div className="grid gap-3 md:grid-cols-4">
        <Card label="Cars in stock" value={String(d.inventoryUnits)} hint={`${d.soldUnits} sold all time`} />
        <Card label="Inventory cost" value={money(d.inventoryCost)} hint="Purchase + maintenance + added" />
        <Card label="Asking value" value={money(d.askingValue)} />
        <Card label="Potential gross" value={money(d.potentialGross)} tone={d.potentialGross >= 0 ? 'good' : 'bad'} />
        <Card label="Avg days in stock" value={d.avgDaysInStock === null ? '-' : String(d.avgDaysInStock)} />
        <Card label="Sold last 30 days" value={String(d.last30Units)} hint={money(d.last30Profit)} />
        <Card label="Sold this year" value={String(d.ytdUnits)} hint={`Revenue ${money(d.ytdRevenue)}`} />
        <Card label="Profit this year" value={money(d.ytdProfit)} tone={d.ytdProfit >= 0 ? 'good' : 'bad'} />
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <section className="rounded-lg border border-slate-800 bg-slate-900/70 p-4">
          <h2 className="mb-3 text-base font-semibold">Inventory aging</h2>
          <div className="space-y-2">
            {d.buckets.map((bucket) => (
              <div key={bucket.label} className="text-sm">
                <div className="flex justify-between">
                  <span>{bucket.label}</span>
                  <span className="text-slate-400">{bucket.units} units - {money(bucket.cost)}</span>
                </div>
                <div className="mt-1 h-2 rounded bg-slate-800">
                  <div className="h-2 rounded bg-brand" style={{ width: `${(bucket.units / maxUnits) * 100}%` }} />
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="rounded-lg border border-slate-800 bg-slate-900/70 p-4">
          <h2 className="mb-3 text-base font-semibold">Profit by month</h2>
          <div className="space-y-2">
            {d.months.map((month) => (
              <div key={month.key} className="text-sm">
                <div className="flex justify-between">
                  <span>{month.label} ({month.units} sold)</span>
                  <span className={month.profit < 0 ? 'text-red-400' : ''}>{money(month.profit)}</span>
                </div>
                <div className="mt-1 h-2 rounded bg-slate-800">
                  <div
                    className={`h-2 rounded ${month.profit < 0 ? 'bg-red-400' : 'bg-brand'}`}
                    style={{ width: `${(Math.abs(month.profit) / maxProfit) * 100}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </section>
      </div>

      <section className="rounded-lg border border-slate-800 bg-slate-900/70 p-4">
        <h2 className="mb-3 text-base font-semibold">Oldest inventory</h2>
        {d.oldest.length === 0 ? (
          <p className="text-sm text-slate-400">No dated inventory yet.</p>
        ) : (
          <table className="min-w-full text-left text-sm">
            <thead className="text-slate-400">
              <tr>
                <th className="py-1 font-medium">Vehicle</th>
                <th className="py-1 font-medium">Days</th>
                <th className="py-1 font-medium">Cost</th>
                <th className="py-1 font-medium">Asking</th>
              </tr>
            </thead>
            <tbody>
              {d.oldest.map(({ car, days, cost }) => (
                <tr key={car.id} className="border-t border-slate-800">
                  <td className="py-1"><Link to={`/cars/${car.id}`} className="text-brand">{car.year} {car.make} {car.model}</Link></td>
                  <td className={`py-1 ${days > 90 ? 'text-red-400' : ''}`}>{days}</td>
                  <td className="py-1">{money(cost)}</td>
                  <td className="py-1">{money(Number(car.price || 0))}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </div>
  )
}
