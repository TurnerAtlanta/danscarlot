import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { getCars, type Car } from '../api'
import { balanceSheet, profitAndLoss } from '../lib/reports'

function formatCurrency(value: number) {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 0
  }).format(value || 0)
}

function Line({ label, value, strong }: { label: string; value: number; strong?: boolean }) {
  return (
    <div className={`flex justify-between py-1 text-sm ${strong ? 'mt-1 border-t border-slate-700 font-semibold' : ''}`}>
      <span>{label}</span>
      <span className={value < 0 ? 'text-red-400' : ''}>{formatCurrency(value)}</span>
    </div>
  )
}

export default function Reports() {
  const today = new Date().toISOString().slice(0, 10)
  const [fromDate, setFromDate] = useState(`${today.slice(0, 4)}-01-01`)
  const [toDate, setToDate] = useState(today)

  const { data: cars = [], isLoading, isError } = useQuery<Car[]>({
    queryKey: ['cars'],
    queryFn: getCars
  })

  const pl = useMemo(() => profitAndLoss(cars, fromDate, toDate), [cars, fromDate, toDate])
  const bs = useMemo(() => balanceSheet(cars, toDate), [cars, toDate])
  const balanced = Math.abs(bs.totalAssets - (bs.totalLiabilities + bs.totalEquity)) < 0.01

  if (isLoading) return <p className="text-sm text-slate-400">Loading reports...</p>
  if (isError) return <p className="text-sm text-red-400">Could not load vehicles.</p>

  return (
    <>
      <style>{`@media print { .no-print { display: none !important; } }`}</style>
      <div className="space-y-6">
        <div className="flex items-center justify-between gap-3">
          <div>
            <h1 className="text-lg font-semibold">Profit &amp; Loss and Balance Sheet</h1>
            <p className="text-sm text-slate-400">Built from your vehicle purchase, sale, cost and funding records</p>
          </div>
          <div className="no-print flex gap-2">
            <Link to="/financials" className="rounded-md border border-slate-700 px-3 py-2 text-sm text-slate-200 hover:bg-slate-800">Per-vehicle detail</Link>
            <button type="button" onClick={() => window.print()} className="rounded-md bg-brand px-3 py-2 text-sm font-medium text-white">Print</button>
          </div>
        </div>

        <div className="no-print grid gap-3 rounded-lg border border-slate-800 bg-slate-900/70 p-3 md:grid-cols-2">
          <label className="text-xs text-slate-400">From (sold date)
            <input type="date" value={fromDate} onChange={(e) => setFromDate(e.target.value)} className="input mt-1 w-full" />
          </label>
          <label className="text-xs text-slate-400">To / balance sheet as of
            <input type="date" value={toDate} onChange={(e) => setToDate(e.target.value)} className="input mt-1 w-full" />
          </label>
        </div>

        {(pl.undatedSold > 0 || bs.undatedSold > 0) && (
          <p className="rounded-md border border-amber-500/40 bg-amber-500/10 p-3 text-sm text-amber-200">
            {Math.max(pl.undatedSold, bs.undatedSold)} sold vehicle(s) have no sold date. They are left out of the P&amp;L and treated as sold on the balance sheet. Add a sold date on each car's edit page.
          </p>
        )}

        <section className="rounded-lg border border-slate-800 bg-slate-900/70 p-4">
          <h2 className="text-base font-semibold">Profit &amp; Loss</h2>
          <p className="mb-2 text-xs text-slate-400">{fromDate || 'Start'} to {toDate || 'today'} - {pl.units} vehicle(s) sold</p>
          <Line label="Vehicle sales revenue" value={pl.revenue} strong />
          <Line label="Vehicle purchase cost" value={pl.purchase} />
          <Line label="Maintenance and repairs" value={pl.maintenance} />
          <Line label="Other added costs" value={pl.added} />
          <Line label="Total cost of vehicles sold" value={pl.cogs} strong />
          <Line label="Gross profit" value={pl.grossProfit} strong />
          <Line label="Net income" value={pl.netIncome} strong />
          <p className="mt-2 text-xs text-slate-500">Lot-level overhead (rent, payroll, insurance) is not tracked yet, so net income equals gross profit.</p>
        </section>

        <section className="rounded-lg border border-slate-800 bg-slate-900/70 p-4">
          <h2 className="text-base font-semibold">Balance Sheet</h2>
          <p className="mb-2 text-xs text-slate-400">As of {bs.asOf || 'today'}</p>
          <h3 className="mt-2 text-sm font-medium text-slate-300">Assets</h3>
          <Line label={`Vehicle inventory at cost (${bs.inventoryUnits} units)`} value={bs.inventory} />
          <Line label="Cash from vehicle sales, net of loan payoffs" value={bs.cash} />
          <Line label="Total assets" value={bs.totalAssets} strong />
          <h3 className="mt-3 text-sm font-medium text-slate-300">Liabilities</h3>
          <Line label="Vehicle financing outstanding" value={bs.debt} />
          <Line label="Total liabilities" value={bs.totalLiabilities} strong />
          <h3 className="mt-3 text-sm font-medium text-slate-300">Equity</h3>
          <Line label="Owner funded purchases and costs" value={bs.ownerContributed} />
          <Line label="Retained earnings (profit on sold vehicles)" value={bs.retainedEarnings} />
          <Line label="Total equity" value={bs.totalEquity} strong />
          <Line label="Total liabilities + equity" value={bs.totalLiabilities + bs.totalEquity} strong />
          <p className={`mt-2 text-xs ${balanced ? 'text-emerald-400' : 'text-red-400'}`}>
            {balanced ? 'Balanced: assets equal liabilities plus equity.' : 'Out of balance - check vehicle funding entries.'}
          </p>
          <p className="mt-1 text-xs text-slate-500">Funding entries labeled loan, floor plan, credit, finance, bank or note count as debt, repaid when the car sells. Anything else is owner funded. Costs are dated to the purchase date.</p>
        </section>

        {pl.rows.length > 0 && (
          <div className="overflow-x-auto rounded-lg border border-slate-800 bg-slate-900/70">
            <table className="min-w-full text-left text-sm">
              <thead className="border-b border-slate-800 bg-slate-950/60 text-slate-300">
                <tr>
                  <th className="px-3 py-2 font-medium">Vehicle sold</th>
                  <th className="px-3 py-2 font-medium">Sold</th>
                  <th className="px-3 py-2 font-medium">Revenue</th>
                  <th className="px-3 py-2 font-medium">Total cost</th>
                  <th className="px-3 py-2 font-medium">Profit</th>
                </tr>
              </thead>
              <tbody>
                {pl.rows.map((row) => (
                  <tr key={row.car.id} className="border-b border-slate-800 last:border-b-0">
                    <td className="px-3 py-2">{row.car.year} {row.car.make} {row.car.model}</td>
                    <td className="px-3 py-2">{row.car.soldDate?.slice(0, 10)}</td>
                    <td className="px-3 py-2">{formatCurrency(row.revenue)}</td>
                    <td className="px-3 py-2">{formatCurrency(row.total)}</td>
                    <td className={`px-3 py-2 font-medium ${row.profit >= 0 ? 'text-brand' : 'text-red-400'}`}>{formatCurrency(row.profit)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  )
}
