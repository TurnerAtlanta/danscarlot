// Same-origin API: the Worker serves both the SPA and /api/* from one domain.
const API_BASE = '/api'

export interface FinancialEntry {
  label: string
  amount: number
}

export interface Car {
  id: string
  make: string
  model: string
  year: number
  price: number
  mileage: number
  image?: string
  images?: string[]
  vin: string
  description?: string
  trim?: string
  trimLevel?: string
  status?: 'inventory' | 'sold'
  purchaseDate?: string
  soldDate?: string
  purchasePrice?: number
  salePrice?: number
  fundingSource?: string
  fundingSourceEntries?: FinancialEntry[]
  fundingSources?: FinancialEntry[]
  maintenance?: number
  maintenence?: number
  maintenanceCosts?: FinancialEntry[]
  maintenenceCosts?: FinancialEntry[]
  addedCost?: number
  addedCosts?: FinancialEntry[]
}

async function failure(res: Response, fallback: string): Promise<Error> {
  const body = (await res.json().catch(() => null)) as { error?: string } | null
  return new Error(body?.error || fallback)
}

export async function getCars(): Promise<Car[]> {
  const res = await fetch(`${API_BASE}/cars`)
  if (!res.ok) throw await failure(res, 'Failed to fetch cars')
  return res.json()
}

export async function getCar(id: string): Promise<Car> {
  const res = await fetch(`${API_BASE}/cars/${id}`)
  if (!res.ok) throw await failure(res, 'Failed to fetch car')
  return res.json()
}

export async function addCar(car: Omit<Car, 'id'>): Promise<Car> {
  const res = await fetch(`${API_BASE}/cars`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(car)
  })
  if (!res.ok) throw await failure(res, 'Failed to add car')
  return res.json()
}

export async function updateCar(car: Car): Promise<Car> {
  const res = await fetch(`${API_BASE}/cars/${car.id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(car)
  })
  if (!res.ok) throw await failure(res, 'Failed to update car')
  return res.json()
}

export async function deleteCar(id: string): Promise<void> {
  const res = await fetch(`${API_BASE}/cars/${id}`, { method: 'DELETE' })
  if (!res.ok) throw await failure(res, 'Failed to delete car')
}
