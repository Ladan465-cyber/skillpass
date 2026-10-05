import { useState } from 'react'
import { useAuth } from './auth'
export const COLORS = ['#008751', '#006241', '#3aa876', '#86cfa9', '#1F2937']
const tone = { verified: 'green', High: 'green', approved: 'green', confirmed: 'green', pending: 'amber', Medium: 'amber', unverified: 'amber', revoked: 'red', rejected: 'red', suspended: 'red', declined: 'red', Low: 'slate' }
const cls = { green: 'bg-emerald-100 text-emerald-800', amber: 'bg-amber-100 text-amber-800', red: 'bg-red-100 text-red-700', slate: 'bg-slate-100 text-slate-600' }
export const Badge = ({ t, children }) => <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-semibold ${cls[tone[t] || 'slate']}`}>{children ?? t}</span>
const LVL = ['Self-reported', 'Link provided', 'Vouched by a person', 'Vouched by a company', 'Issued by the institution/academy']
const LCLS = ['bg-slate-100 text-slate-600', 'bg-amber-100 text-amber-800', 'bg-sky-100 text-sky-800', 'bg-emerald-100 text-emerald-800', 'bg-emerald-200 text-emerald-900']
export const LevelBadge = ({ level, by }) => <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-semibold ${LCLS[level] || LCLS[0]}`}>L{level} · {LVL[level] || LVL[0]}{by ? ` · ${by}` : ''}</span>
export const Card = ({ id, title, subtitle, children, right }) => (
  <section id={id} className="glass rise scroll-mt-6 rounded-2xl p-5 sm:p-6">
    <div className="mb-3 flex items-start justify-between gap-3">
      <div><h2 className="text-lg font-bold text-brand-dark">{title}</h2>{subtitle && <p className="mt-0.5 text-xs text-slate-500">{subtitle}</p>}</div>{right}
    </div>{children}
  </section>)
export const Stat = ({ label, value, accent }) => (
  <div className="glass rise rounded-2xl p-4">
    <div className={`text-3xl font-extrabold ${accent || 'text-brand'}`}>{value ?? '–'}</div>
    <div className="text-sm text-slate-600">{label}</div>
  </div>)
export function Shell({ nav, children, title }) {
  const { user, logout } = useAuth()
  return (
    <div className="min-h-screen bg-gradient-to-br from-brand-light via-white to-brand-light md:flex">
      <aside className="flex gap-1 overflow-x-auto bg-gradient-to-b from-brand-dark to-[#003f29] p-3 text-white md:sticky md:top-0 md:h-screen md:w-64 md:flex-col md:p-5">
        <div className="mb-4 hidden md:block">
          <div className="text-xl font-extrabold tracking-tight">SkillPass<span className="text-brand-light/70">.</span></div>
          <div className="text-xs font-medium uppercase tracking-wide opacity-60">{title || user.role}</div>
        </div>
        {nav.map(([id, label]) => <a key={id} href={'#' + id} className="whitespace-nowrap rounded-lg px-3 py-2 text-sm font-medium transition hover:bg-white/10">{label}</a>)}
        <div className="hidden text-xs opacity-70 md:mt-auto md:block">{user.name}</div>
        <button onClick={logout} className="whitespace-nowrap rounded-lg bg-white/10 px-3 py-2 text-left text-sm font-medium transition hover:bg-white/20">Sign out</button>
      </aside>
      <main className="mx-auto w-full max-w-6xl flex-1 space-y-5 p-4 md:p-8">{children}</main>
    </div>)
}
export function AddForm({ fields, onSubmit, label = 'Add' }) {
  const [v, setV] = useState({})
  return (
    <form className="mt-3 grid gap-2 sm:grid-cols-2" onSubmit={e => { e.preventDefault(); onSubmit(Object.fromEntries(Object.entries(v).filter(([, x]) => x !== ''))); setV({}) }}>
      {fields.map(([k, ph, type, opts]) => opts
        ? <select key={k} required={!ph.includes('optional')} className="inp" value={v[k] || ''} onChange={e => setV({ ...v, [k]: e.target.value })}><option value="">{ph}</option>{opts.map(([val, lab]) => <option key={val} value={val}>{lab}</option>)}</select>
        : <input key={k} className="inp" type={type || 'text'} placeholder={ph} required={!ph.includes('optional')} value={v[k] || ''} onChange={e => setV({ ...v, [k]: e.target.value })} />)}
      <button className="btn sm:col-span-2">{label}</button>
    </form>)
}
export const Empty = ({ children }) => <p className="text-sm text-slate-500">{children}</p>
