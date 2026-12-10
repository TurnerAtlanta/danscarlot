import type { Car } from '../api'
import { carAmounts } from './reports'

const DAY_MS = 86400000
const day = (value?: string) => (value ? value.slice(0, 10) : '')

export function daysSince(date: string, now: Date): number {
  const time = new Date(`${date}T00:00:00Z`).getTime()
  if (Number.isNaN(time)) return 0
  return Math.max(0, Math.floor((now.getTime() - time) / DAY_MS))
}

export interface AgingBucket {
  label: string
  units: number
  cost: number
}

export interface MonthlyPoint {
  key: string
  label: string
  units: number
  profit: number
}

export interface OldestUnit {
  car: Car
  days: number
  cost: number
}

export interface DashboardData {
  inventoryUnits: number
  soldUnits: number
  inventoryCost: number
  askingValue: number
  potentialGross: number
  avgDaysInStock: number | null
  buckets: AgingBucket[]
  oldest: OldestUnit[]
  ytdUnits: number
  ytdRevenue: number
  ytdProfit: number
  last30Units: number
  last30Profit: number
  months: MonthlyPoint[]
  alerts: {
    missingPurchaseDate: number
    missingPurchasePrice: number
    soldWithoutDate: number
    pricedBelowCost: number
  }
}

export function buildDashboard(cars: Car[], now: Date = new Date()): DashboardData {
  const inventory = cars.filter((car) => car.status !== 'sold')
  const sold = cars.filter((car) => car.status === 'sold')

  const buckets: AgingBucket[] = [
    { label: '0-30 days', units: 0, cost: 0 },
    { label: '31-60 days', units: 0, cost: 0 },
    { label: '61-90 days', units: 0, cost: 0 },
    { label: '90+ days', units: 0, cost: 0 },
    { label: 'No purchase date', units: 0, cost: 0 }
  ]

  let inventoryCost = 0
  let askingValue = 0
  let ageTotal = 0
  let ageCount = 0
  const oldest: OldestUnit[] = []
  const alerts = { missingPurchaseDate: 0, missingPurchasePrice: 0, soldWithoutDate: 0, pricedBelowCost: 0 }

  for (const car of inventory) {
    const amounts = carAmounts(car)
    const asking = Number(car.price || 0)
    inventoryCost += amounts.total
    askingValue += asking
    if (!car.purchasePrice) alerts.missingPurchasePrice++
    if (asking > 0 && asking < amounts.total) alerts.pricedBelowCost++

    const purchasedOn = day(car.purchaseDate)
    let index = 4
    if (purchasedOn) {
      const days = daysSince(purchasedOn, now)
      ageTotal += days
      ageCount++
      index = days <= 30 ? 0 : days <= 60 ? 1 : days <= 90 ? 2 : 3
      oldest.push({ car, days, cost: amounts.total })
    } else {
      alerts.missingPurchaseDate++
    }
    buckets[index].units++
    buckets[index].cost += amounts.total
  }

  oldest.sort((a, b) => b.days - a.days)

  const yearStart = `${now.getFullYear()}-01-01`
  const last30Start = new Date(now.getTime() - 30 * DAY_MS).toISOString().slice(0, 10)
  let ytdUnits = 0
  let ytdRevenue = 0
  let ytdProfit = 0
  let last30Units = 0
  let last30Profit = 0

  const months: MonthlyPoint[] = []
  for (let i = 5; i >= 0; i--) {
    const d = new Date(now.getFullYear(), now.getMonth() - i, 1)
    months.push({
      key: `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`,
      label: d.toLocaleString('en-US', { month: 'short' }),
      units: 0,
      profit: 0
    })
  }

  for (const car of sold) {
    const soldOn = day(car.soldDate)
    if (!soldOn) {
      alerts.soldWithoutDate++
      continue
    }
    const amounts = carAmounts(car)
    const profit = amounts.revenue - amounts.total
    if (soldOn >= yearStart) {
      ytdUnits++
      ytdRevenue += amounts.revenue
      ytdProfit += profit
    }
    if (soldOn >= last30Start) {
      last30Units++
      last30Profit += profit
    }
    const month = months.find((m) => m.key === soldOn.slice(0, 7))
    if (month) {
      month.units++
      month.profit += profit
    }
  }

  return {
    inventoryUnits: inventory.length,
    soldUnits: sold.length,
    inventoryCost,
    askingValue,
    potentialGross: askingValue - inventoryCost,
    avgDaysInStock: ageCount ? Math.round(ageTotal / ageCount) : null,
    buckets,
    oldest: oldest.slice(0, 5),
    ytdUnits,
    ytdRevenue,
    ytdProfit,
    last30Units,
    last30Profit,
    months,
    alerts
  }
}
