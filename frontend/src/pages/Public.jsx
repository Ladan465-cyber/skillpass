import { useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { useGet, useAct, API_URL, api, errMsg } from '../api'
import { Badge, LevelBadge } from '../ui'
const Frame = ({ children }) => <div className="min-h-screen bg-gradient-to-br from-brand-light to-white p-6"><div className="mx-auto max-w-2xl"><Link to="/login" className="mb-4 block text-xl font-extrabold text-brand-dark">SkillPass Nigeria</Link>{children}</div></div>
export function Verify() {
  const { code } = useParams(), { data: v, error, isLoading } = useGet('/verify/' + code)
  const ok = v?.status === 'verified'
  return (
    <Frame><div className="glass rise rounded-2xl p-6 text-center">
      {isLoading ? 'Checking…' : error ? <><div className="text-5xl">✕</div><h1 className="mt-2 text-2xl font-bold text-red-700">No matching credential</h1><p className="text-sm text-slate-600">Treat this claim as unverified.</p></>
        : <><div className={`text-5xl ${ok ? 'text-brand' : 'text-red-600'}`}>{ok ? '✓' : '✕'}</div>
          <h1 className="mt-2 text-2xl font-bold">{ok ? `Verified ${v.kind.toLowerCase()}` : `${v.kind} ${v.status}`}</h1>
          <p className="mt-3 text-lg font-semibold">{v.level ? `${v.level} ` : ''}{v.title}{v.year ? ` · ${v.year}` : ''}</p><p>{v.holder}</p><p className="text-slate-600">Issued by {v.issuer}</p>
          <p className="mt-3 text-xs text-slate-500">Checked live against the issuer's own records.</p></>}
    </div></Frame>)
}
export function PublicProfile() {
  const { id } = useParams(), { data: p, error } = useGet('/public/profile/' + id)
  if (error) return <Frame>Profile not found.</Frame>
  if (!p) return <Frame>Loading…</Frame>
  return (
    <Frame><div className="glass rise space-y-3 rounded-2xl p-6">
      <div className="flex items-center justify-between"><h1 className="text-2xl font-extrabold text-brand-dark">{p.user.name}</h1>
        <a className="btn-outline" href={`${API_URL}/public/certificate/${id}.pdf`} target="_blank" rel="noreferrer">Download certificate</a></div>
      {p.degrees.map(e => <div key={e.id}>{e.level} {e.title} · {e.organization} · {e.year} <Badge t={e.status} /></div>)}
      {p.certifications.map(c => <div key={c.id} className="text-sm">{c.title || c.issuer} <LevelBadge level={c.assurance} by={c.vouched_by} /></div>)}
      {p.experience.map(x => <div key={x.id} className="text-sm">{x.title}, {x.organization || x.issuer} <LevelBadge level={x.assurance} by={x.vouched_by} /></div>)}
      <div className="grid gap-2 sm:grid-cols-2">{p.skills.map(s => <div key={s.skill} className="rounded-xl border border-emerald-100 bg-white/70 p-3"><b>{s.skill}</b> <Badge t={s.level}>{s.level}</Badge><div className="text-sm text-slate-600">{s.certificates} certificates · {s.experience} experience · {s.projects} projects</div></div>)}</div>
    </div></Frame>)
}
export function Attest() {
  const { token } = useParams(), [name, setName] = useState(''), [done, setDone] = useState('')
  const { data: a, error } = useGet('/attest/' + token)
  const act = useAct([], d => setDone(d.status))
  const send = d => act.mutate({ url: `/attest/${token}/${d}`, body: { name } })
  return (
    <Frame><div className="glass rise space-y-3 rounded-2xl p-6">
      <h1 className="text-xl font-bold text-brand-dark">Vouch for a SkillPass claim</h1>
      {error ? <p className="text-red-700">This link is not valid.</p> : !a ? 'Loading…' : done ? <p className="font-semibold">Thank you. Your response was recorded ({done}).</p>
        : a.status !== 'pending' ? <p>This request is <b>{a.status}</b>.</p>
        : <>
          <p><b>{a.claimant}</b> says: {a.summary}</p>
          <p className="text-sm text-slate-600">Only confirm this if you know first-hand that it is true. Your name and email will be shown next to the claim.</p>
          <input className="inp" placeholder="Your full name" value={name} onChange={e => setName(e.target.value)} />
          <div className="flex gap-2"><button className="btn" onClick={() => send('confirm')}>Yes, this is accurate</button><button className="btn-outline" onClick={() => send('decline')}>No, I can't confirm this</button></div></>}
    </div></Frame>)
}

export function ForgotPassword() {
  const [email, setEmail] = useState(''), [msg, setMsg] = useState(''), [link, setLink] = useState('')
  const submit = async e => {
    e.preventDefault()
    try { const { data } = await api.post('/auth/forgot-password', { email }); setMsg('If that email is registered, a reset link has been sent.'); if (data.demo_link) setLink(data.demo_link) }
    catch (err) { setMsg(errMsg(err)) }
  }
  return (
    <Frame><form onSubmit={submit} className="glass rise space-y-3 rounded-2xl p-6">
      <h1 className="text-xl font-bold text-brand-dark">Reset your password</h1>
      <input className="inp" type="email" placeholder="Your account email" required value={email} onChange={e => setEmail(e.target.value)} />
      <button className="btn w-full">Send reset link</button>
      {msg && <p className="text-sm text-slate-700">{msg}</p>}
      {link && <div className="rounded-xl bg-sky-50 p-3 text-sm text-sky-900">Demo mode: no email service is configured, so here is the link directly:<br /><a className="break-all font-semibold underline" href={link}>{link}</a></div>}
      <Link className="block text-center text-sm text-brand-dark underline" to="/login">Back to sign in</Link>
    </form></Frame>)
}
export function ResetPassword() {
  const { token } = useParams(), [password, setPassword] = useState(''), [done, setDone] = useState(false), [err, setErr] = useState('')
  const submit = async e => {
    e.preventDefault(); setErr('')
    try { await api.post('/auth/reset-password', { token, password }); setDone(true) } catch (x) { setErr(errMsg(x)) }
  }
  return (
    <Frame><div className="glass rise space-y-3 rounded-2xl p-6">
      <h1 className="text-xl font-bold text-brand-dark">Choose a new password</h1>
      {done ? <p className="font-semibold">Password updated. <Link className="underline" to="/login">Sign in</Link></p> : <form onSubmit={submit} className="space-y-3">
        <input className="inp" type="password" placeholder="New password (8+ characters)" required value={password} onChange={e => setPassword(e.target.value)} />
        {err && <p className="text-sm text-red-600">{err}</p>}
        <button className="btn w-full">Update password</button>
      </form>}
    </div></Frame>)
}
