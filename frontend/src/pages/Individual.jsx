import { useEffect, useState } from 'react'
import { QRCodeSVG } from 'qrcode.react'
import { useGet, useAct, downloadFile, api, API_URL } from '../api'
import { Shell, Card, Badge, LevelBadge, Stat, AddForm, Empty } from '../ui'
const NAV = [['edu', 'Education'], ['certs', 'Certifications'], ['skills', 'Skills & evidence'], ['projects', 'Projects'], ['exp', 'Experience'], ['files', 'Evidence files'], ['cert', 'My SkillPass Certificate'], ['settings', 'Privacy & settings']]

function OrgCheck({ name, type }) {
  const [state, setState] = useState(null)
  useEffect(() => {
    if (!name || name.trim().length < 3) { setState(null); return }
    const t = setTimeout(() => api.get('/orgs/check', { params: { name, org_type: type } }).then(r => setState(r.data.status)).catch(() => setState(null)), 400)
    return () => clearTimeout(t)
  }, [name, type])
  if (!state || state === 'empty') return null
  if (state === 'approved') return <p className="text-sm font-medium text-emerald-700">✓ This organization is registered with SkillPass — pick it from the list above instead of typing it.</p>
  if (state === 'not_found') return <p className="text-sm font-medium text-red-600">✕ This organization is not yet registered with SkillPass. Your claim will be saved, but it can't be automatically matched.</p>
  return <p className="text-sm font-medium text-amber-700">⚠ This organization has registered but is still awaiting SkillPass approval.</p>
}
function DeleteBtn({ onClick, label = 'Remove' }) { return <button type="button" onClick={onClick} className="text-xs text-red-600 underline">{label}</button> }

function ClaimDegree({ institutions, onAdd }) {
  const [mode, setMode] = useState('org'), [orgId, setOrgId] = useState(''), [extId, setExtId] = useState(''), [level, setLevel] = useState('')
  const [title, setTitle] = useState(''), [year, setYear] = useState(''), [issuer, setIssuer] = useState('')
  const org = institutions.find(o => String(o.id) === String(orgId))
  const submit = e => {
    e.preventDefault()
    onAdd(mode === 'org' ? { kind: 'degree', org_id: +orgId, ext_id: extId, level, title, year: +year } : { kind: 'degree', issuer, title, level, year: +year })
    setExtId(''); setLevel(''); setTitle(''); setYear(''); setIssuer('')
  }
  return (
    <form onSubmit={submit} className="mt-3 grid gap-2 sm:grid-cols-2">
      <div className="flex gap-3 text-sm sm:col-span-2">
        <label className="flex items-center gap-1.5"><input type="radio" checked={mode === 'org'} onChange={() => setMode('org')} /> My institution is on SkillPass</label>
        <label className="flex items-center gap-1.5"><input type="radio" checked={mode === 'other'} onChange={() => setMode('other')} /> It isn't listed</label>
      </div>
      {mode === 'org' ? <>
        <select className="inp" required value={orgId} onChange={e => { setOrgId(e.target.value); setLevel('') }}>
          <option value="">Choose institution</option>{institutions.map(o => <option key={o.id} value={o.id}>{o.name}</option>)}
        </select>
        {org && <div className="text-sm font-medium text-emerald-700 sm:col-span-2">✓ {org.name} is registered with SkillPass</div>}
        <select className="inp" required disabled={!org} value={level} onChange={e => setLevel(e.target.value)}>
          <option value="">{org ? 'Choose qualification' : 'Choose institution first'}</option>{org?.offerings.map(q => <option key={q} value={q}>{q}</option>)}
        </select>
        {org && org.offerings.length === 0 && <p className="text-xs text-amber-700 sm:col-span-2">This institution has not been approved for any qualification level yet.</p>}
        <input className="inp" placeholder="Matric / registration number" required value={extId} onChange={e => setExtId(e.target.value)} />
      </> : <>
        <div className="sm:col-span-2"><input className="inp" placeholder="Institution name" required value={issuer} onChange={e => setIssuer(e.target.value)} /><OrgCheck name={issuer} type="institution" /></div>
        <input className="inp" placeholder="Qualification level (e.g. BSc)" required value={level} onChange={e => setLevel(e.target.value)} />
        <p className="text-xs text-slate-500 sm:col-span-2">This will be saved as self-reported (no ID to match) and shown as unverified until your institution joins SkillPass.</p>
      </>}
      <input className="inp" placeholder="Programme (e.g. Computer Science)" required value={title} onChange={e => setTitle(e.target.value)} />
      <input className="inp" placeholder="Graduation year" type="number" required value={year} onChange={e => setYear(e.target.value)} />
      <button className="btn sm:col-span-2">Claim degree</button>
    </form>)
}
function ClaimCert({ orgs, onAdd }) {
  const [mode, setMode] = useState('org'), [orgId, setOrgId] = useState(''), [extId, setExtId] = useState(''), [title, setTitle] = useState(''), [year, setYear] = useState(''), [skill, setSkill] = useState('')
  const [issuer, setIssuer] = useState(''), [url, setUrl] = useState('')
  const org = orgs.find(o => String(o.id) === String(orgId))
  const submit = e => { e.preventDefault(); onAdd(mode === 'org' ? { kind: 'certificate', org_id: +orgId, ext_id: extId, title, year: +year, skill } : { kind: 'certificate', issuer, title, url, skill })
    setExtId(''); setTitle(''); setYear(''); setSkill(''); setIssuer(''); setUrl('') }
  return (
    <form onSubmit={submit} className="mt-3 grid gap-2 sm:grid-cols-2">
      <div className="flex gap-3 text-sm sm:col-span-2">
        <label className="flex items-center gap-1.5"><input type="radio" checked={mode === 'org'} onChange={() => setMode('org')} /> Issuer is on SkillPass</label>
        <label className="flex items-center gap-1.5"><input type="radio" checked={mode === 'other'} onChange={() => setMode('other')} /> It isn't listed</label>
      </div>
      {mode === 'org' ? <>
        <select className="inp" required value={orgId} onChange={e => setOrgId(e.target.value)}><option value="">Choose organization</option>{orgs.map(o => <option key={o.id} value={o.id}>{o.name}</option>)}</select>
        {org && <div className="text-sm font-medium text-emerald-700 sm:col-span-2">✓ {org.name} is registered with SkillPass</div>}
        {org?.offerings?.length > 0
          ? <select className="inp" required value={title} onChange={e => setTitle(e.target.value)}><option value="">Choose course / certificate</option>{org.offerings.map(o => <option key={o} value={o}>{o}</option>)}<option value="__other">Other (type below)</option></select>
          : <input className="inp" placeholder="Certificate / course title" required value={title} onChange={e => setTitle(e.target.value)} />}
        {title === '__other' && <input className="inp" placeholder="Course / certificate title" required onChange={e => setTitle(e.target.value)} />}
        <input className="inp" placeholder="Certificate ID / serial number" required value={extId} onChange={e => setExtId(e.target.value)} />
        <input className="inp" placeholder="Year completed" type="number" value={year} onChange={e => setYear(e.target.value)} />
      </> : <>
        <div className="sm:col-span-2"><input className="inp" placeholder="Issuer (e.g. Coursera)" required value={issuer} onChange={e => setIssuer(e.target.value)} /><OrgCheck name={issuer} type="" /></div>
        <input className="inp" placeholder="Certificate title" required value={title} onChange={e => setTitle(e.target.value)} />
        <input className="inp" placeholder="Link to the certificate (optional)" value={url} onChange={e => setUrl(e.target.value)} />
      </>}
      <input className="inp" placeholder="Related skill (optional)" value={skill} onChange={e => setSkill(e.target.value)} />
      <button className="btn sm:col-span-2">Claim certificate</button>
      {mode === 'other' && <p className="text-xs text-slate-500 sm:col-span-2">Not choosing a registered issuer means this only counts as link-provided (L1), not verified.</p>}
    </form>)
}
function ClaimExp({ orgs, onAdd }) {
  const [mode, setMode] = useState('org'), [orgId, setOrgId] = useState(''), [extId, setExtId] = useState(''), [organization, setOrganization] = useState(''), [title, setTitle] = useState(''), [duration, setDuration] = useState(''), [skill, setSkill] = useState('')
  const org = orgs.find(o => String(o.id) === String(orgId))
  const submit = e => { e.preventDefault(); onAdd(mode === 'org' ? { kind: 'experience', org_id: +orgId, ext_id: extId, title, duration, skill } : { kind: 'experience', issuer: organization, title, duration, skill })
    setExtId(''); setOrganization(''); setTitle(''); setDuration(''); setSkill('') }
  return (
    <form onSubmit={submit} className="mt-3 grid gap-2 sm:grid-cols-2">
      <div className="flex gap-3 text-sm sm:col-span-2">
        <label className="flex items-center gap-1.5"><input type="radio" checked={mode === 'org'} onChange={() => setMode('org')} /> Organization is on SkillPass</label>
        <label className="flex items-center gap-1.5"><input type="radio" checked={mode === 'other'} onChange={() => setMode('other')} /> It isn't listed</label>
      </div>
      {mode === 'org' ? <>
        <select className="inp" required value={orgId} onChange={e => setOrgId(e.target.value)}><option value="">Choose organization</option>{orgs.map(o => <option key={o.id} value={o.id}>{o.name}</option>)}</select>
        {org && <div className="text-sm font-medium text-emerald-700 sm:col-span-2">✓ {org.name} is registered with SkillPass</div>}
        <input className="inp" placeholder="Staff ID" required value={extId} onChange={e => setExtId(e.target.value)} />
      </> : <div className="sm:col-span-2"><input className="inp" placeholder="Organization name" required value={organization} onChange={e => setOrganization(e.target.value)} /><OrgCheck name={organization} type="" /></div>}
      <input className="inp" placeholder="Role" required value={title} onChange={e => setTitle(e.target.value)} />
      <input className="inp" placeholder="Duration (e.g. 6 months)" required value={duration} onChange={e => setDuration(e.target.value)} />
      <input className="inp" placeholder="Main skill used (optional)" value={skill} onChange={e => setSkill(e.target.value)} />
      <button className="btn sm:col-span-2">Add experience</button>
      {mode === 'other' && <p className="text-xs text-slate-500 sm:col-span-2">After adding, you can ask a supervisor to vouch for it by email link.</p>}
    </form>)
}

export default function Individual() {
  const { data: p } = useGet('/me/profile'), { data: files = [] } = useGet('/me/files')
  const { data: allOrgs = [] } = useGet('/orgs')
  const institutions = allOrgs.filter(o => o.org_type === 'institution')
  const [label, setLabel] = useState(''), [file, setFile] = useState(null), [link, setLink] = useState('')
  const act = useAct(['/me/profile']), filesAct = useAct(['/me/files'], () => { setLabel(''); setFile(null) })
  const attest = useAct(['/me/profile'], d => d.sent ? null : setLink(location.origin + d.link))
  const settingsAct = useAct(['/me/profile'])
  const add = body => act.mutate({ url: '/me/claims', body })
  const del = id => { if (confirm('Remove this claim?')) act.mutate({ url: `/me/claims/${id}`, method: 'delete' }) }
  const upload = e => { e.preventDefault(); const fd = new FormData(); fd.append('label', label); fd.append('file', file); filesAct.mutate({ url: '/me/files', body: fd }) }
  const vouch = id => { const email = window.prompt('Email of someone who can confirm this (a supervisor or manager):'); if (email) attest.mutate({ url: `/me/claims/${id}/attest`, body: {}, params: { email } }) }
  const appeal = id => act.mutate({ url: `/me/claims/${id}/appeal` })
  if (!p) return <div className="p-10">Loading…</div>
  const verifiedCount = [...p.degrees, ...p.certifications].filter(x => x.status === 'verified').length
  return (
    <Shell nav={NAV}>
      <h1 className="text-2xl font-extrabold text-brand-dark">Welcome, {p.user.name}</h1>
      <div className="grid gap-4 sm:grid-cols-4">
        <Stat label="Verified credentials" value={verifiedCount} /><Stat label="Skills" value={p.skills.length} />
        <Stat label="Projects" value={p.projects.length} /><Stat label="High-evidence skills" value={p.skills.filter(s => s.level === 'High').length} />
      </div>
      {link && <div className="rounded-xl bg-sky-50 p-4 text-sm text-sky-900" role="status">Demo mode: no email service is configured, so nothing was sent. Give this link to your referee, it works once and expires in 7 days:<br />
        <a className="break-all font-semibold underline" href={link} target="_blank" rel="noreferrer">{link}</a> <button className="ml-2 underline" onClick={() => navigator.clipboard?.writeText(link)}>Copy</button></div>}

      <Card id="edu" title="Education" subtitle="Select your institution and qualification, then match it against their own records.">
        {p.degrees.length ? p.degrees.map(e => (
          <div key={e.id} className="flex flex-wrap items-center justify-between gap-3 border-t py-3 first:border-0">
            <div><div className="font-semibold">{e.level} {e.title} · {e.year}</div><div className="text-sm text-slate-600">{e.organization || e.issuer}{e.credential_code && e.status === 'verified' && <> · ID {e.credential_code}</>}</div>
              {e.status === 'unverified' && e.organization && <div className="text-xs text-amber-700">No matching institutional record yet. The institution has been asked to review it.</div>}
              {e.status === 'rejected' && e.can_appeal && <button className="text-xs underline text-brand-dark" onClick={() => appeal(e.id)}>Appeal this decision</button>}</div>
            <div className="flex items-center gap-3"><Badge t={e.status} />{e.status === 'verified' && <div className="rounded bg-white p-1"><QRCodeSVG size={64} value={`${location.origin}/verify/${e.credential_code}`} /></div>}<DeleteBtn onClick={() => del(e.id)} /></div>
          </div>)) : <Empty>Claim your first qualification below.</Empty>}
        <ClaimDegree institutions={institutions} onAdd={add} />
      </Card>

      <Card id="certs" title="Certifications" subtitle="Claim from an academy on SkillPass, or add one from any other provider.">
        {p.certifications.length ? p.certifications.map(c => (
          <div key={c.id} className="flex flex-wrap items-center justify-between gap-3 border-t py-3 first:border-0">
            <div><div className="font-semibold">{c.title || c.issuer} {c.skill && <span className="text-sm font-normal text-slate-500">({c.skill})</span>}</div>
              <div className="text-sm text-slate-600">{c.organization || c.issuer}{c.credential_code && c.status === 'verified' && <> · ID {c.credential_code}</>}{c.url && <> · <a className="underline" href={c.url} target="_blank" rel="noreferrer">link</a></>}</div>
              {c.status === 'unverified' && c.organization && <div className="text-xs text-amber-700">No matching record yet. The academy has been asked to review it.</div>}
              {c.status === 'rejected' && c.can_appeal && <button className="text-xs underline text-brand-dark" onClick={() => appeal(c.id)}>Appeal this decision</button>}</div>
            <div className="flex items-center gap-3 text-right"><div><Badge t={c.status} /><div className="mt-1"><LevelBadge level={c.assurance} by={c.vouched_by} /></div></div>
              {c.status === 'verified' && c.credential_code && <div className="rounded bg-white p-1"><QRCodeSVG size={56} value={`${location.origin}/verify/${c.credential_code}`} /></div>}<DeleteBtn onClick={() => del(c.id)} /></div>
          </div>)) : <Empty>No certificates yet.</Empty>}
        <ClaimCert orgs={allOrgs} onAdd={add} />
      </Card>

      <Card id="skills" title="Skills & evidence strength" subtitle="Certificates, experience and projects all count — projects are supporting evidence, not credentials on their own.">
        <div className="grid gap-3 sm:grid-cols-2">{p.skills.map(s => (
          <div key={s.skill} className="rounded-xl border border-emerald-100 bg-white/70 p-3">
            <div className="flex justify-between font-semibold">{s.skill}<Badge t={s.level}>Evidence: {s.level}</Badge></div>
            <div className="mt-1 text-sm text-slate-600">{s.certificates} certificates · {s.experience} experience · {s.projects} supporting projects</div>
            <div className="mt-2 h-1.5 rounded bg-emerald-100"><div className="h-1.5 rounded bg-brand" style={{ width: Math.min(100, s.score * 10) + '%' }} /></div>
            <button className="mt-2 text-xs text-red-600 underline" onClick={() => confirm(`Remove ${s.skill}?`) && act.mutate({ url: `/me/skills/${s.id}`, method: 'delete' })}>Remove</button>
          </div>))}</div>
        <AddForm label="Add skill" onSubmit={b => act.mutate({ url: '/me/skills', body: b })} fields={[['name', 'Skill name (e.g. Python)']]} />
        <p className="mt-2 text-xs text-slate-500">High needs 8+ points, two kinds of evidence, and at least one item vouched for by someone else.</p>
      </Card>

      <Card id="projects" title="Projects" subtitle="Projects back up a skill's evidence — they are not their own credential.">
        {p.projects.map(x => <div key={x.id} className="flex items-center justify-between gap-2 border-t py-2 first:border-0">
          <div><b>{x.title}</b> <span className="text-sm text-slate-500">{x.technologies}{x.skill && ` · backs "${x.skill}"`}</span><div className="text-sm">{x.description} {x.github_url && <a className="text-brand-dark underline" href={x.github_url} target="_blank" rel="noreferrer">GitHub</a>}</div></div>
          <DeleteBtn onClick={() => confirm('Remove this project?') && act.mutate({ url: `/me/projects/${x.id}`, method: 'delete' })} /></div>)}
        <AddForm onSubmit={b => act.mutate({ url: '/me/projects', body: b })} fields={[['title', 'Title'], ['technologies', 'Technologies (comma separated)'], ['skill', 'Which skill this backs up (optional)'], ['description', 'Description (optional)'], ['github_url', 'GitHub URL (optional)'], ['demo_url', 'Demo URL (optional)']]} />
      </Card>

      <Card id="exp" title="Experience" subtitle="Confirmed by a company on SkillPass, or vouched for by a named person.">
        {p.experience.map(x => <div key={x.id} className="flex flex-wrap items-start justify-between gap-2 border-t py-2 first:border-0">
          <div>{x.title} · {x.organization || x.issuer} · {x.duration}{x.note && <div className="text-xs text-slate-600">Note: {x.note}</div>}
            {x.status === 'rejected' && x.can_appeal && <div><button className="text-xs underline text-brand-dark" onClick={() => appeal(x.id)}>Appeal this decision</button></div>}</div>
          <div className="text-right"><Badge t={x.status} /><div className="mt-1"><LevelBadge level={x.assurance} by={x.vouched_by} /></div>
            {!x.organization && x.assurance === 0 && x.status !== 'pending' && <button className="text-xs underline" onClick={() => vouch(x.id)}>Ask someone to vouch</button>}
            <div><DeleteBtn onClick={() => del(x.id)} /></div></div></div>)}
        <ClaimExp orgs={allOrgs} onAdd={add} />
      </Card>

      <Card id="files" title="Evidence files">
        {files.length ? files.map(f => <div key={f.id} className="flex items-center justify-between gap-2 border-t py-2 first:border-0"><span>{f.label} <span className="text-xs text-slate-500">{f.filename} · {Math.round(f.size / 1024)} KB</span></span><span><button className="text-sm underline mr-2" onClick={() => downloadFile(f.id, f.filename)}>Download</button><DeleteBtn onClick={() => confirm('Remove this file?') && filesAct.mutate({ url: `/me/files/${f.id}`, method: 'delete' })} /></span></div>) : <Empty>No files yet.</Empty>}
        <form onSubmit={upload} className="mt-3 grid gap-2 sm:grid-cols-2">
          <input className="inp" placeholder="What is this file?" required value={label} onChange={e => setLabel(e.target.value)} />
          <input className="inp" type="file" accept=".pdf,.png,.jpg,.jpeg" required key={files.length} onChange={e => setFile(e.target.files[0])} />
          <button className="btn sm:col-span-2">Upload file</button>
        </form>
        <p className="mt-2 text-xs text-slate-500">PDF, PNG or JPG, up to 5 MB. Supports a claim but does not raise its level.</p>
      </Card>

      <Card id="cert" title="My SkillPass Certificate" subtitle="Updates automatically as more of your qualifications, certificates and experience are verified.">
        <p className="text-sm text-slate-600">Lists every verified qualification, certificate and experience item, plus your skills and their evidence.</p>
        <a className="btn mt-3 inline-block" href={`${API_URL}/public/certificate/${p.user.public_slug}.pdf`} target="_blank" rel="noreferrer">Download PDF certificate</a>
        <a className="btn-outline ml-2 mt-3 inline-block" href={`/p/${p.user.public_slug}`} target="_blank" rel="noreferrer">View public profile</a>
      </Card>

      <Card id="settings" title="Privacy & settings">
        <SearchToggle searchable={p.user.searchable} onChange={v => settingsAct.mutate({ url: '/me/settings', method: 'patch', body: { searchable: v } })} />
        <p className="mt-2 text-xs text-slate-500">Your public profile link (above) and credential IDs always work when shared directly. This only controls whether you show up in employer and organization skill searches.</p>
      </Card>
    </Shell>)
}
function SearchToggle({ searchable, onChange }) {
  const [v, setV] = useState(searchable)
  return <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={v} onChange={e => { setV(e.target.checked); onChange(e.target.checked) }} /> Show my profile in employer and organization searches</label>
}
