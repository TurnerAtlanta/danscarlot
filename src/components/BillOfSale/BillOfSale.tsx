import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import toast from 'react-hot-toast'
import { getCar, updateCar, type BillOfSale as BOS, type Car } from '../../api'

type SigId = 's1' | 's2' | 'b1' | 'b2'
const SIGS: { id: SigId; label: string }[] = [
  { id: 's1', label: 'Seller (primary)' },
  { id: 's2', label: 'Seller (secondary)' },
  { id: 'b1', label: 'Buyer (primary)' },
  { id: 'b2', label: 'Buyer (secondary)' }
]

const DEALER_KEY = 'danscarlot.dealerDefaults'
const DEALER_FIELDS = [
  'sellerName', 'sellerStreet', 'sellerCity', 'sellerState', 'sellerZip',
  'sellerCounty', 'sellerTaxId', 'sellerSalesTax'
] as const

const blank: BOS = {
  odometer: '', saleDate: '', price: '',
  sellerName: '', sellerName2: '', sellerStreet: '', sellerCity: '', sellerState: 'GA',
  sellerZip: '', sellerCounty: '', sellerTaxId: '', sellerSalesTax: '', courtCase: '',
  buyerName: '', buyerName2: '', buyerStreet: '', buyerCity: '', buyerState: 'GA',
  buyerZip: '', buyerCounty: '',
  lienName: '', lienStreet: '', lienCity: '', lienState: '', lienZip: '', lienPhone: ''
}

const fmtDate = (d: string) => {
  if (!d) return ''
  const [y, m, day] = d.split('-')
  return `${m}/${day}/${y}`
}
const money = (p: string) =>
  p === '' ? '' : Number(p).toLocaleString('en-US', { style: 'currency', currency: 'USD' })

function SignaturePad({ onChange }: { onChange: (png: string | null) => void }) {
  const ref = useRef<HTMLCanvasElement>(null)
  const drawing = useRef(false)

  useEffect(() => {
    const x = ref.current!.getContext('2d')!
    x.lineWidth = 3
    x.lineCap = 'round'
    x.strokeStyle = '#000'
  }, [])

  const pos = (e: React.PointerEvent<HTMLCanvasElement>): [number, number] => {
    const c = ref.current!
    const r = c.getBoundingClientRect()
    return [((e.clientX - r.left) * c.width) / r.width, ((e.clientY - r.top) * c.height) / r.height]
  }

  return (
    <div className="space-y-1">
      <canvas
        ref={ref}
        width={600}
        height={180}
        className="h-24 w-full touch-none rounded-md border border-dashed border-slate-600 bg-white"
        onPointerDown={(e) => {
          drawing.current = true
          e.currentTarget.setPointerCapture(e.pointerId)
          const x = ref.current!.getContext('2d')!
          x.beginPath()
          x.moveTo(...pos(e))
        }}
        onPointerMove={(e) => {
          if (!drawing.current) return
          const x = ref.current!.getContext('2d')!
          x.lineTo(...pos(e))
          x.stroke()
        }}
        onPointerUp={() => {
          if (!drawing.current) return
          drawing.current = false
          onChange(ref.current!.toDataURL('image/png'))
        }}
        onPointerCancel={() => {
          drawing.current = false
        }}
      />
      <button
        type="button"
        onClick={() => {
          const c = ref.current!
          c.getContext('2d')!.clearRect(0, 0, c.width, c.height)
          onChange(null)
        }}
        className="rounded border border-slate-700 px-2 py-0.5 text-xs text-slate-300 hover:bg-slate-800"
      >
        Clear
      </button>
    </div>
  )
}

const Cell = ({ label, value, span = 1 }: { label: string; value: string; span?: number }) => (
  <div className="min-h-[2rem] border border-slate-300 px-1.5 py-1" style={{ gridColumn: `span ${span}` }}>
    <div className="text-[8px] font-bold uppercase text-slate-600">{label}</div>
    <div className="text-xs">{value || '\u00A0'}</div>
  </div>
)

const SecBar = ({ children }: { children: React.ReactNode }) => (
  <div className="mt-3 bg-slate-700 px-2 py-1 text-xs font-bold text-white">{children}</div>
)

export default function BillOfSale() {
  const { id } = useParams<{ id: string }>()
  const queryClient = useQueryClient()
  const [f, setF] = useState<BOS>(blank)
  const [sigs, setSigs] = useState<Partial<Record<SigId, string>>>({})
  const [sigDates, setSigDates] = useState<Partial<Record<SigId, string>>>({})
  const [loaded, setLoaded] = useState(false)

  const { data: car, isLoading, isError } = useQuery<Car>({
    queryKey: ['cars', id],
    queryFn: () => getCar(id!)
  })

  useEffect(() => {
    if (!car || loaded) return
    const saved = localStorage.getItem(DEALER_KEY)
    const dealer = saved ? (JSON.parse(saved) as Partial<BOS>) : {}
    const today = new Date().toISOString().slice(0, 10)
    setF({
      ...blank,
      ...dealer,
      odometer: car.mileage != null ? String(car.mileage) : '',
      saleDate: car.soldDate ?? today,
      price: String(car.salePrice ?? car.price ?? ''),
      ...(car.billOfSale ?? {})
    })
    setLoaded(true)
  }, [car, loaded])

  const saveMutation = useMutation({
    mutationFn: (updated: Car) => updateCar(updated),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['cars'] })
      toast.success('Bill of sale saved')
      window.print()
    },
    onError: (err: Error) => toast.error(err.message)
  })

  if (!id) return <p>Missing car ID.</p>
  if (isLoading) return <p>Loading car…</p>
  if (isError || !car) return <p>Car not found.</p>

  const set = (k: keyof BOS) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setF({ ...f, [k]: e.target.value })

  const input = (k: keyof BOS, label: string, type = 'text', extra = '') => (
    <div className={extra}>
      <label className="mb-1 block text-[10px] font-medium uppercase tracking-wide text-slate-400">{label}</label>
      <input className="input" type={type} value={(f[k] as string) ?? ''} onChange={set(k)} />
    </div>
  )

  const age = new Date().getFullYear() - Number(car.year || 0)
  const needsBill = !car.billOfSale?.completedAt
  const lien = f.lienName
    ? [f.lienName, f.lienStreet, f.lienCity, f.lienState, f.lienZip].filter(Boolean).join(', ')
    : 'NONE'

  const handleSave = () => {
    const errors: string[] = []
    if (car.vin.trim().length !== 17) errors.push('VIN must be exactly 17 characters')
    if (!f.odometer.trim()) errors.push('Odometer is required (or "exempt" for 20+ year vehicles)')
    else if (!/^\d+$/.test(f.odometer.trim()) && !(age >= 20 && f.odometer.trim().toLowerCase() === 'exempt'))
      errors.push('Odometer must be a whole number (no tenths)')
    if (!f.saleDate || !f.price) errors.push('Sale date and price are required')
    if (!f.sellerName || !f.sellerStreet || !f.sellerCity || !f.sellerZip) errors.push('Seller name and address are required')
    if (!f.sellerTaxId || !f.sellerSalesTax) errors.push('Georgia Tax ID and Sales Tax No. are required for a business seller')
    if (!f.buyerName || !f.buyerStreet || !f.buyerCity || !f.buyerZip || !f.buyerCounty)
      errors.push('Purchaser name, address and county are required')
    if (!sigs.s1 || !sigs.b1) errors.push('Primary seller and primary buyer must sign')
    if (errors.length) {
      toast.error(errors[0])
      return
    }

    const dealer: Partial<BOS> = {}
    DEALER_FIELDS.forEach((k) => {
      dealer[k] = f[k]
    })
    localStorage.setItem(DEALER_KEY, JSON.stringify(dealer))

    saveMutation.mutate({
      ...car,
      soldDate: f.saleDate,
      billOfSale: { ...f, completedAt: new Date().toISOString() }
    })
  }

  const SigBlock = ({ id: sid, label }: { id: SigId; label: string }) => (
    <div className="mt-4">
      {sigs[sid] ? <img src={sigs[sid]} alt={`${label} signature`} className="h-10" /> : <div className="h-10" />}
      <div className="border-t border-black pt-0.5 text-[9px]">
        {label} &nbsp; Date: {fmtDate(sigDates[sid] ?? '')}
      </div>
    </div>
  )

  return (
    <div className="space-y-4">
      <style>{`@media print{header,footer,.no-print{display:none!important}main{max-width:none!important;padding:0!important}body,#root,div{background:#fff!important}}`}</style>

      <div className="no-print flex items-center justify-between">
        <Link to={`/cars/${car.id}`} className="text-sm text-slate-300 hover:text-white">← Back to car</Link>
        <h1 className="text-lg font-semibold">Bill of Sale (Georgia T-7)</h1>
        <span className={`rounded-full px-2.5 py-1 text-xs font-medium ${needsBill ? 'bg-red-500/20 text-red-300' : 'bg-emerald-500/20 text-emerald-300'}`}>
          {needsBill ? 'Bill of sale needed' : 'Completed'}
        </span>
      </div>

      {car.status === 'sold' && needsBill && (
        <div className="no-print rounded-md border border-amber-500/50 bg-amber-500/10 p-3 text-sm text-amber-200">
          A Georgia T-7 Bill of Sale is required to complete this sale. Fill it in, sign it and print.
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-[420px_1fr]">
        <form className="no-print space-y-3" onSubmit={(e) => e.preventDefault()}>
          <fieldset className="space-y-2 rounded-lg border border-slate-800 bg-slate-900/70 p-3">
            <legend className="px-1 text-sm font-semibold">A. Vehicle</legend>
            <div className="text-xs text-slate-300">
              {car.year} {car.make} {car.model} · VIN {car.vin}
            </div>
            <div className="grid grid-cols-3 gap-2">
              {input('odometer', 'Odometer', 'text', 'col-span-1')}
              {input('saleDate', 'Date of sale', 'date')}
              {input('price', 'Price ($)', 'number')}
            </div>
            {age >= 20 && (
              <p className="text-xs text-amber-300">Vehicle is 20+ model years old: you may enter "exempt" for odometer.</p>
            )}
          </fieldset>

          <fieldset className="space-y-2 rounded-lg border border-slate-800 bg-slate-900/70 p-3">
            <legend className="px-1 text-sm font-semibold">B. Seller (dealership)</legend>
            <div className="grid grid-cols-2 gap-2">
              {input('sellerName', 'Primary seller')}
              {input('sellerName2', 'Secondary seller')}
            </div>
            {input('sellerStreet', 'Street')}
            <div className="grid grid-cols-4 gap-2">
              {input('sellerCity', 'City', 'text', 'col-span-2')}
              {input('sellerState', 'State')}
              {input('sellerZip', 'ZIP')}
            </div>
            {input('sellerCounty', 'County')}
            <div className="grid grid-cols-2 gap-2">
              {input('sellerTaxId', 'GA Tax ID No.')}
              {input('sellerSalesTax', 'GA Sales Tax No.')}
            </div>
            {input('courtCase', 'Court order case no. (if court-ordered)')}
          </fieldset>

          <fieldset className="space-y-2 rounded-lg border border-slate-800 bg-slate-900/70 p-3">
            <legend className="px-1 text-sm font-semibold">C. Purchaser</legend>
            <div className="grid grid-cols-2 gap-2">
              {input('buyerName', 'Primary purchaser')}
              {input('buyerName2', 'Secondary purchaser')}
            </div>
            {input('buyerStreet', 'Street')}
            <div className="grid grid-cols-4 gap-2">
              {input('buyerCity', 'City', 'text', 'col-span-2')}
              {input('buyerState', 'State')}
              {input('buyerZip', 'ZIP')}
            </div>
            {input('buyerCounty', 'County of residence')}
          </fieldset>

          <fieldset className="space-y-2 rounded-lg border border-slate-800 bg-slate-900/70 p-3">
            <legend className="px-1 text-sm font-semibold">D. Lienholder (blank if none)</legend>
            {input('lienName', 'Name')}
            {input('lienStreet', 'Street')}
            <div className="grid grid-cols-4 gap-2">
              {input('lienCity', 'City', 'text', 'col-span-2')}
              {input('lienState', 'State')}
              {input('lienZip', 'ZIP')}
            </div>
            {input('lienPhone', 'Telephone')}
          </fieldset>

          <fieldset className="space-y-3 rounded-lg border border-slate-800 bg-slate-900/70 p-3">
            <legend className="px-1 text-sm font-semibold">E. Signatures</legend>
            {SIGS.map(({ id: sid, label }) => (
              <div key={sid} className="space-y-1">
                <div className="text-xs text-slate-300">{label}</div>
                <SignaturePad
                  onChange={(png) =>
                    setSigs((s) => {
                      const n = { ...s }
                      if (png) n[sid] = png
                      else delete n[sid]
                      return n
                    })
                  }
                />
                <input
                  type="date"
                  className="input"
                  value={sigDates[sid] ?? ''}
                  onChange={(e) => setSigDates({ ...sigDates, [sid]: e.target.value })}
                />
              </div>
            ))}
          </fieldset>

          <button
            type="button"
            onClick={handleSave}
            disabled={saveMutation.isPending}
            className="inline-flex items-center rounded-md bg-brand px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-500 disabled:opacity-60"
          >
            {saveMutation.isPending ? 'Saving…' : 'Save & Print'}
          </button>
        </form>

        <div className="bg-white p-6 text-black">
          <h2 className="text-center text-base font-bold">
            Georgia Department of Revenue - Motor Vehicle Division<br />Bill of Sale
          </h2>
          <p className="mb-2 text-center text-[10px]">T-7 (Revised 9-2022) data sheet</p>

          <SecBar>A  VEHICLE INFORMATION</SecBar>
          <div className="grid grid-cols-4">
            <Cell label="VIN" value={car.vin.toUpperCase()} span={4} />
            <Cell label="Year" value={String(car.year)} />
            <Cell label="Make" value={car.make} />
            <Cell label="Model" value={car.model} span={2} />
            <Cell label="Odometer (no tenths)" value={f.odometer} />
            <Cell label="Date of sale/transfer" value={fmtDate(f.saleDate)} />
            <Cell label="Purchase price" value={money(f.price)} span={2} />
          </div>

          <SecBar>B  SELLER(S) / TRANSFEROR(S)</SecBar>
          <div className="grid grid-cols-4">
            <Cell label="Court order case no." value={f.courtCase} />
            <Cell label="Georgia Tax ID no." value={f.sellerTaxId} />
            <Cell label="Georgia Sales Tax no." value={f.sellerSalesTax} span={2} />
            <Cell label="Primary seller" value={f.sellerName} span={2} />
            <Cell label="Secondary seller" value={f.sellerName2} span={2} />
            <Cell label="Mailing address" value={f.sellerStreet} span={4} />
            <Cell label="City" value={f.sellerCity} />
            <Cell label="State" value={f.sellerState} />
            <Cell label="ZIP" value={f.sellerZip} />
            <Cell label="County" value={f.sellerCounty} />
          </div>

          <SecBar>C  PURCHASER(S) / TRANSFEREE(S)</SecBar>
          <div className="grid grid-cols-4">
            <Cell label="Primary purchaser" value={f.buyerName} span={2} />
            <Cell label="Secondary purchaser" value={f.buyerName2} span={2} />
            <Cell label="Mailing address" value={f.buyerStreet} span={4} />
            <Cell label="City" value={f.buyerCity} />
            <Cell label="State" value={f.buyerState} />
            <Cell label="ZIP" value={f.buyerZip} />
            <Cell label="County" value={f.buyerCounty} />
          </div>

          <SecBar>D  LIENHOLDER OR SECURITY INTEREST HOLDER</SecBar>
          <div className="grid grid-cols-4">
            <Cell label="Name / address" value={lien} span={3} />
            <Cell label="Telephone" value={f.lienPhone} />
          </div>

          <SecBar>E  CERTIFICATION</SecBar>
          <p className="mt-2 text-[11px] leading-snug">
            I/we, the seller(s)/transferor(s) named in Section B, sold or transferred the vehicle described herein to the
            buyer(s)/transferee(s) named in Section C. I/we hereby certify that to the best of my/our knowledge the odometer
            reading reflects the total actual mileage of the vehicle unless otherwise indicated. I/we further state that
            there are no liens, security interests, or encumbrances on this vehicle except as listed in Section D.
          </p>
          <div className="grid grid-cols-2 gap-6">
            <div>
              <SigBlock id="s1" label="Seller primary" />
              <SigBlock id="s2" label="Seller secondary" />
            </div>
            <div>
              <SigBlock id="b1" label="Buyer primary" />
              <SigBlock id="b2" label="Buyer secondary" />
            </div>
          </div>
          <p className="mt-4 text-[9px]">
            Submit with the title (1986+ vehicles) and TAVT to the tag office in the primary purchaser's county. Any
            correction or alteration voids the official T-7.
          </p>
        </div>
      </div>
    </div>
  )
}
