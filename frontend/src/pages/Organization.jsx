import { useState } from 'react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts'
import { useGet, useAct, downloadFile } from '../api'
import { Shell, Card, Badge, LevelBadge, Stat, Empty } from '../ui'
import { api, errMsg } from '../api'
import { useQueryClient } from '@tanstack/react-query'
const NAV = [['overview', 'Overview'], ['offerings', 'Offerings'], ['upload', 'Upload records'], ['records', 'Records'], ['requests', 'Review claims'], ['staff', 'Staff accounts'], ['candidates', 'Search candidates']]
const KIND_LABEL = { degree: 'Degree', certificate: 'Certificate', experience: 'Experience' }
const HINT = { degree: 'certificate/matric number, full name, qualification level (must match an approved offering), programme title, year', certificate: 'certificate ID, full name, course/certificate title, year completed', experience: 'staff ID, full name, role, duration (e.g. "6 months")' }
const SAMPLE = { degree: 'NGU/21/0301, Ifeoma Nwankwo, BSc, Accounting, 2025', certificate: 'ACA/2025/0101, Sani Lawal, Web Development Bootcamp, 2025', experience: 'LDL-0099, Amaka Uche, Support Engineer, 8 months' }

function Req({ q, act }) {
  const [duration, setDuration] = useState(q.duration || ''), [note, setNote] = useState('')
  return (
    <div className="border-t py-3 first:border-0">
      <div className="font-semibold">{q.student} <Badge t="pending">{KIND_LABEL[q.kind]}</Badge></div>
      <div className="text-sm text-slate-600">{q.ext_id && `ID ${q.ext_id} · `}{q.level ? `${q.level} ` : ''}{q.title}{q.year ? ` · ${q.year}` : ''}{q.duration ? ` · ${q.duration}` : ''}</div>
      <div className="mt-2 grid gap-2 sm:grid-cols-2">
        {q.kind === 'experience' && <input className="inp" placeholder="Confirmed duration" value={duration} onChange={e => setDuration(e.target.value)} />}
        <input className="inp" placeholder="Note (optional)" value={note} onChange={e => setNote(e.target.value)} />
      </div>
      <div className="mt-2 flex gap-2">
        <button className="btn" onClick={() => act.mutate({ url: `/org/requests/${q.id}/approve`, body: { duration, note } })}>Approve</button>
        <button className="btn-outline" onClick={() => act.mutate({ url: `/org/requests/${q.id}/decline`, body: { note } })}>Decline</button>
      </div>
    </div>)
}

export default function Organization() {
  const qc = useQueryClient()
  const { data: o } = useGet('/org/me'), { data: reqs = [] } = useGet('/org/requests'), { data: staff = [] } = useGet('/org/staff')
  const { data: quals = [] } = useGet('/meta/qualifications')
  const [kind, setKind] = useState('certificate'), [csv, setCsv] = useState(SAMPLE.certificate), [tag, setTag] = useState('')
  const [q, setQ] = useState(''), [sel, setSel] = useState(null), [staffForm, setStaffForm] = useState({ name: '', email: '', password: '' })
  const [xfile, setXfile] = useState(null), [uploadMsg, setUploadMsg] = useState('')
  const { data: cands = [] } = useGet('/org/candidates?q=' + encodeURIComponent(q))
  const { data: p } = useGet('/org/candidates/' + sel, !!sel)
  const act = useAct(['/org/me', '/org/requests'])
  const offAct = useAct(['/org/me'])
  const staffAct = useAct(['/org/staff'], () => setStaffForm({ name: '', email: '', password: '' }))
  if (!o) return <div className="p-10">Loading…</div>
  const t = o.organization.org_type
  const kinds = t === 'institution' ? ['degree', 'certificate', 'experience'] : ['certificate', 'experience']
  const setK = k => { setKind(k); setCsv(SAMPLE[k]) }
  const bulkUpload = () => {
    const rows = csv.split('\n').filter(l => l.trim()).map(l => {
      const parts = l.split(',').map(s => s.trim())
      if (kind === 'degree') { const [ext_id, holder_name, level, title, year] = parts; return { ext_id, holder_name, level, title, year: +year } }
      if (kind === 'certificate') { const [ext_id, holder_name, title, year] = parts; return { ext_id, holder_name, title, year: +year } }
      const [ext_id, holder_name, title, duration] = parts; return { ext_id, holder_name, title, duration }
    })
    act.mutate({ url: `/org/records?kind=${kind}`, body: rows })
  }
  const fileUpload = async e => {
    e.preventDefault(); if (!xfile) return
    const fd = new FormData(); fd.append('file', xfile)
    try { const r = await api.post(`/org/records/upload?kind=${kind}`, fd); setUploadMsg(`Added ${r.data.added} record(s).`); qc.invalidateQueries({ queryKey: ['/org/me'] }) }
    catch (err) { setUploadMsg(errMsg(err)) }
    setXfile(null)
  }
  const ok = o.organization.status === 'approved'
  return (
    <Shell nav={NAV} title={{ institution: 'Educational institution', academy: 'Training academy', company: 'Company' }[t]}>
      <h1 className="text-2xl font-extrabold text-brand-dark">{o.organization.name} <Badge t={o.organization.status} /></h1>
      {!ok && <p className="rounded-lg bg-amber-100 p-3 text-sm text-amber-800">Awaiting approval by the SkillPass administrator. Uploads and confirmations unlock once approved.</p>}
      <div id="overview" className="grid gap-4 sm:grid-cols-3"><Stat label="Records on file" value={o.records} /><Stat label="Credentials issued" value={o.issued} /><Stat label="Pending reviews" value={o.pending} /></div>
      {o.by_year.length > 0 && <Card title="Records by year"><div className="h-56"><ResponsiveContainer><BarChart data={o.by_year}><XAxis dataKey="year" /><YAxis allowDecimals={false} /><Tooltip /><Bar dataKey="count" fill="#008751" radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer></div></Card>}

      {t !== 'company' && <Card id="offerings" title={t === 'institution' ? 'Qualifications you can award' : 'Course / certificate categories'} subtitle="Only admin-approved offerings appear to individuals when they claim from you.">
        {o.offerings.map(x => <div key={x.id} className="flex items-center justify-between border-t py-2 first:border-0"><span>{x.label}</span><Badge t={x.approved ? 'approved' : 'pending'}>{x.approved ? 'Approved' : 'Awaiting admin approval'}</Badge></div>)}
        {t === 'institution'
          ? <div className="mt-3"><select className="inp" onChange={e => e.target.value && offAct.mutate({ url: '/org/offerings', body: { label: e.target.value } })} defaultValue=""><option value="" disabled>Request another qualification level…</option>{quals.filter(x => !o.offerings.some(y => y.label === x)).map(x => <option key={x} value={x}>{x}</option>)}</select></div>
          : <div className="mt-3 flex gap-2"><input className="inp" placeholder="Add a course category" value={tag} onChange={e => setTag(e.target.value)} /><button className="btn-outline" onClick={() => { if (tag.trim()) offAct.mutate({ url: '/org/offerings', body: { label: tag.trim() } }); setTag('') }}>Add</button></div>}
      </Card>}

      <Card id="upload" title="Upload records" subtitle="Only individuals with a matching ID and name are auto-verified; everything else waits for your review.">
        <div className="mb-2 flex gap-2">{kinds.map(k => <button key={k} className={`rounded-full border px-3 py-1 text-xs ${kind === k ? 'border-brand bg-brand text-white' : 'border-emerald-300'}`} onClick={() => setK(k)}>{KIND_LABEL[k]}</button>)}</div>
        <p className="mb-2 text-xs text-slate-500">One per line: {HINT[kind]}</p>
        <textarea className="inp h-28 font-mono" value={csv} onChange={e => setCsv(e.target.value)} />
        <button className="btn mt-2 disabled:opacity-50" disabled={!ok} onClick={bulkUpload}>Upload {KIND_LABEL[kind].toLowerCase()} records</button>
        <div className="mt-4 border-t pt-3">
          <p className="mb-2 text-xs text-slate-500">Or upload a real CSV / Excel (.xlsx) file with a header row: {HINT[kind]}</p>
          <form onSubmit={fileUpload} className="flex flex-wrap items-center gap-2">
            <input type="file" accept=".csv,.xlsx,.xlsm" onChange={e => setXfile(e.target.files[0])} key={uploadMsg} />
            <button className="btn-outline disabled:opacity-50" disabled={!ok || !xfile}>Upload file</button>
          </form>
          {uploadMsg && <p className="mt-1 text-xs text-slate-600">{uploadMsg}</p>}
        </div>
      </Card>

      <Card id="records" title="Verification requests waiting for you">
        {reqs.length ? reqs.map(r => <Req key={r.id} q={r} act={act} />) : <Empty>Nothing is waiting for review.</Empty>}
      </Card>
      <div id="requests" />

      <Card id="staff" title="Staff accounts" subtitle="Anyone with a staff login can upload records and review claims on behalf of this organization.">
        {staff.map(x => <div key={x.id} className="flex items-center justify-between border-t py-2 first:border-0"><span>{x.name} <span className="text-xs text-slate-500">{x.email}</span></span>
          <button className="text-xs text-red-600 underline" onClick={() => staffAct.mutate({ url: `/org/staff/${x.id}`, method: 'delete' })}>Remove</button></div>)}
        <form className="mt-3 grid gap-2 sm:grid-cols-3" onSubmit={e => { e.preventDefault(); staffAct.mutate({ url: '/org/staff', body: staffForm }) }}>
          <input className="inp" placeholder="Name" required value={staffForm.name} onChange={e => setStaffForm({ ...staffForm, name: e.target.value })} />
          <input className="inp" placeholder="Email" type="email" required value={staffForm.email} onChange={e => setStaffForm({ ...staffForm, email: e.target.value })} />
          <input className="inp" placeholder="Temporary password" required value={staffForm.password} onChange={e => setStaffForm({ ...staffForm, password: e.target.value })} />
          <button className="btn sm:col-span-3">Add staff member</button>
        </form>
      </Card>

      <Card id="candidates" title="Search candidates by skill">
        <input className="inp" placeholder="Try Python, SQL, Cybersecurity…" value={q} onChange={e => setQ(e.target.value)} />
        <div className="mt-3 grid gap-3 sm:grid-cols-2">{cands.map(c => (
          <button key={c.id} onClick={() => setSel(c.id)} className="rounded-xl border border-emerald-100 bg-white/70 p-3 text-left transition hover:border-brand">
            <div className="font-semibold">{c.name} <span className="text-xs font-normal text-slate-500">{c.state}</span></div>
            <div className="mt-1 flex flex-wrap gap-1">{c.skills.map(s => <Badge key={s.skill} t={s.level}>{s.skill}: {s.level}</Badge>)}</div>
          </button>))}</div>
        {p && <div className="mt-4 rounded-xl border border-emerald-100 bg-white/70 p-4">
          <div className="text-lg font-bold">{p.user.name}</div>
          {p.degrees.map(e => <div key={e.id} className="mt-1 flex flex-wrap gap-2 text-sm">{e.level} {e.title} · {e.organization} <Badge t={e.status} /></div>)}
          {p.certifications.map(c => <div key={c.id} className="mt-1 flex flex-wrap gap-2 text-sm">{c.title} <LevelBadge level={c.assurance} by={c.vouched_by} /></div>)}
          {p.experience.map(x => <div key={x.id} className="mt-1 flex flex-wrap gap-2 text-sm">{x.title}, {x.organization || x.issuer} <LevelBadge level={x.assurance} by={x.vouched_by} /></div>)}
          <div className="h-44 mt-3"><ResponsiveContainer><BarChart data={p.skills}><XAxis dataKey="skill" /><YAxis allowDecimals={false} /><Tooltip /><Bar dataKey="score" fill="#008751" radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer></div>
          {p.files?.map(f => <button key={f.id} className="mt-1 block text-sm underline" onClick={() => downloadFile(f.id, f.filename)}>{f.label} ({f.filename})</button>)}
        </div>}
      </Card>
    </Shell>)
}
