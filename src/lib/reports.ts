import type { Car } from '../api'

type Entry = { label: string; amount: number }

const DEBT_PATTERN = /loan|floor|credit|financ|borrow|line of|lender|bank|note/i

const sum = (entries?: Entry[]) =>
  (entries ?? []).reduce((total, entry) => total + Number(entry.amount || 0), 0)

const day = (value?: string) => (value ? value.slice(0, 10) : '')

export const round2 = (n: number) => Math.round((n + Number.EPSILON) * 100) / 100

export interface CarAmounts {
  purchase: number
  maintenance: number
  added: number
  revenue: number
  total: number
  debt: number
  owner: number
}

export function carAmounts(car: Car): CarAmounts {
  const purchase = Number(car.purchasePrice ?? 0)
  const maintenance = sum(car.maintenanceCosts) || Number(car.maintenance ?? car.maintenence ?? 0)
  const added = sum(car.addedCosts) || Number(car.addedCost ?? 0)
  const revenue = Number(car.salePrice ?? car.price ?? 0)
  const total = purchase + maintenance + added
  const funding: Entry[] = car.fundingSources ?? car.fundingSourceEntries ?? []
  const debtRaw = funding
    .filter((entry) => DEBT_PATTERN.test(entry.label))
    .reduce((t, entry) => t + Number(entry.amount || 0), 0)
  const debt = Math.min(Math.max(debtRaw, 0), total)
  return { purchase, maintenance, added, revenue, total, debt, owner: total - debt }
}

export interface PlRow extends CarAmounts {
  car: Car
  profit: number
}

export interface ProfitAndLoss {
  rows: PlRow[]
  units: number
  revenue: number
  purchase: number
  maintenance: number
  added: number
  cogs: number
  grossProfit: number
  netIncome: number
  undatedSold: number
}

export function profitAndLoss(cars: Car[], from: string, to: string): ProfitAndLoss {
  const rows: PlRow[] = []
  let undatedSold = 0

  for (const car of cars) {
    if (car.status !== 'sold') continue
    const soldOn = day(car.soldDate)
    if (!soldOn) {
      undatedSold++
      continue
    }
    if ((from && soldOn < from) || (to && soldOn > to)) continue
    const amounts = carAmounts(car)
    rows.push({ car, ...amounts, profit: amounts.revenue - amounts.total })
  }

  const total = (pick: (r: PlRow) => number) => rows.reduce((t, r) => t + pick(r), 0)
  const revenue = total((r) => r.revenue)
  const purchase = total((r) => r.purchase)
  const maintenance = total((r) => r.maintenance)
  const added = total((r) => r.added)
  const cogs = purchase + maintenance + added
  const grossProfit = revenue - cogs

  return {
    rows,
    units: rows.length,
    revenue,
    purchase,
    maintenance,
    added,
    cogs,
    grossProfit,
    netIncome: grossProfit,
    undatedSold
  }
}

export interface BalanceSheet {
  asOf: string
  inventory: number
  inventoryUnits: number
  cash: number
  totalAssets: number
  debt: number
  totalLiabilities: number
  ownerContributed: number
  retainedEarnings: number
  totalEquity: number
  undatedSold: number
}

export function balanceSheet(cars: Car[], asOf: string): BalanceSheet {
  let inventory = 0
  let inventoryUnits = 0
  let cash = 0
  let debt = 0
  let ownerContributed = 0
  let retainedEarnings = 0
  let undatedSold = 0

  for (const car of cars) {
    const purchasedOn = day(car.purchaseDate)
    if (purchasedOn && asOf && purchasedOn > asOf) continue

    const amounts = carAmounts(car)
    const soldOn = day(car.soldDate)
    const isSold = car.status === 'sold'
    if (isSold && !soldOn) undatedSold++
    const soldByAsOf = isSold && (!soldOn || !asOf || soldOn <= asOf)

    ownerContributed += amounts.owner

    if (soldByAsOf) {
      cash += amounts.revenue - amounts.debt
      retainedEarnings += amounts.revenue - amounts.total
    } else {
      inventory += amounts.total
      inventoryUnits++
      debt += amounts.debt
    }
  }

  const totalAssets = inventory + cash
  const totalEquity = ownerContributed + retainedEarnings

  return {
    asOf,
    inventory,
    inventoryUnits,
    cash,
    totalAssets,
    debt,
    totalLiabilities: debt,
    ownerContributed,
    retainedEarnings,
    totalEquity,
    undatedSold
  }
}
