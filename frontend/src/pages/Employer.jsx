import { useState } from 'react'
import { useGet, useAct } from '../api'
import { Shell, Card, Badge, Empty } from '../ui'
const NAV = [['search', 'Quick search'], ['match', 'Match a job requirement'], ['profile', 'Candidate profile']]
const LEVELS = ['Low', 'Medium', 'High']

export default function Employer() {
  const [q, setQ] = useState(''), [sel, setSel] = useState(null)
  const { data: cands = [] } = useGet('/employer/candidates?q=' + encodeURIComponent(q))
  const { data: p } = useGet('/employer/candidates/' + sel, !!sel)
  const [reqs, setReqs] = useState([{ name: '', min_level: 'Low' }]), [matched, setMatched] = useState(null)
  const matchAct = useAct([], setMatched)
  const setReq = (i, k, v) => setReqs(reqs.map((r, idx) => idx === i ? { ...r, [k]: v } : r))
  const runMatch = e => { e.preventDefault(); matchAct.mutate({ url: '/employer/match', body: { skills: reqs.filter(r => r.name.trim()) } }) }
  const view = id => { setSel(id); location.hash = 'profile' }
  return (
    <Shell nav={NAV} title="Employer">
      <h1 className="text-2xl font-extrabold text-brand-dark">Find evidence-backed talent</h1>
      <p className="text-sm text-slate-600">No verification is needed to search — SkillPass has already checked each candidate's qualifications, certificates and experience.</p>
      <Card id="search" title="Quick search by one skill">
        <input className="inp" placeholder="Try Python, SQL, Cybersecurity…" value={q} onChange={e => setQ(e.target.value)} />
        <div className="mt-3 grid gap-3 sm:grid-cols-2">{cands.map(c => (
          <button key={c.id} onClick={() => view(c.id)} className="rounded-xl border border-emerald-100 bg-white/70 p-3 text-left transition hover:border-brand">
            <div className="font-semibold">{c.name} <span className="text-xs font-normal text-slate-500">{c.state}</span></div>
            <div className="mt-1 flex flex-wrap gap-1">{c.skills.map(s => <Badge key={s.skill} t={s.level}>{s.skill}: {s.level}</Badge>)}</div>
            <div className="mt-1 text-xs text-slate-500">{c.verified_degrees} verified degree(s)</div></button>))}
          {!cands.length && <Empty>No matches yet — try another skill.</Empty>}</div>
      </Card>
      <Card id="match" title="Match a full job requirement" subtitle="Add every skill the role needs and a minimum evidence level; candidates are ranked by how many they meet.">
        <form onSubmit={runMatch} className="space-y-2">
          {reqs.map((r, i) => <div key={i} className="flex gap-2">
            <input className="inp" placeholder="Required skill" value={r.name} onChange={e => setReq(i, 'name', e.target.value)} />
            <select className="inp w-40" value={r.min_level} onChange={e => setReq(i, 'min_level', e.target.value)}>{LEVELS.map(l => <option key={l} value={l}>Min: {l}</option>)}</select>
            {reqs.length > 1 && <button type="button" className="text-red-600 text-sm" onClick={() => setReqs(reqs.filter((_, idx) => idx !== i))}>✕</button>}
          </div>)}
          <div className="flex gap-2"><button type="button" className="btn-outline" onClick={() => setReqs([...reqs, { name: '', min_level: 'Low' }])}>+ Add another skill</button><button className="btn">Find matches</button></div>
        </form>
        {matched && <div className="mt-4 space-y-2">{matched.length ? matched.map(c => (
          <button key={c.id} onClick={() => view(c.id)} className="block w-full rounded-xl border border-emerald-100 bg-white/70 p-3 text-left transition hover:border-brand">
            <div className="flex items-center justify-between"><span className="font-semibold">{c.name}</span><Badge t="verified">{c.match_count}/{c.required} required skills</Badge></div>
            <div className="mt-1 flex flex-wrap gap-1">{c.skills.map(s => <Badge key={s.skill} t={s.level}>{s.skill}: {s.level}</Badge>)}</div>
          </button>)) : <Empty>No one currently meets any of these requirements.</Empty>}</div>}
      </Card>
      <Card id="profile" title="Candidate profile">
        {p ? <>
          <div className="text-lg font-bold">{p.user.name}</div>
          {p.degrees.map(e => <div key={e.id} className="mt-1 flex flex-wrap gap-2 text-sm">{e.level} {e.title} · {e.organization || e.issuer} <Badge t={e.status} /></div>)}
          {p.certifications.map(c => <div key={c.id} className="mt-1 flex flex-wrap gap-2 text-sm">{c.title || c.issuer} <Badge t={c.status} /></div>)}
          {p.experience.map(x => <div key={x.id} className="mt-1 flex flex-wrap gap-2 text-sm">{x.title}, {x.organization || x.issuer} <Badge t={x.status} /></div>)}
        </> : <Empty>Select a candidate above to see their evidence.</Empty>}
      </Card>
    </Shell>)
}
