import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, LineChart, Line, CartesianGrid, Legend } from 'recharts'
import { useGet, useAct } from '../api'
import { Shell, Card, Badge, Stat, COLORS } from '../ui'
import GovMap from '../GovMap'
const NAV = [['stats', 'Overview'], ['orgs', 'Organization approvals'], ['analytics', 'Workforce analytics'], ['users', 'Users'], ['audit', 'Audit log']]
const KIND = { institution: 'Educational institution', academy: 'Training academy', company: 'Company' }
export default function Admin() {
  const { data: s } = useGet('/admin/stats'), { data: orgs = [] } = useGet('/admin/organizations'), { data: users = [] } = useGet('/admin/users')
  const { data: audit = [] } = useGet('/admin/audit'), { data: an } = useGet('/admin/analytics')
  const act = useAct(['/admin/organizations', '/admin/stats', '/admin/audit'])
  const off = useAct(['/admin/organizations'])
  const go = (id, d) => act.mutate({ url: `/admin/organizations/${id}/${d}`, body: {} })
  const editOrg = (id, cur) => { const website = prompt('Website', cur.website || ''); if (website === null) return; act.mutate({ url: `/admin/organizations/${id}`, method: 'patch', body: { website } }) }
  return (
    <Shell nav={NAV} title="Administrator">
      <h1 className="text-2xl font-extrabold text-brand-dark">Platform administration</h1>
      <div id="stats" className="grid gap-4 sm:grid-cols-4"><Stat label="Users" value={s?.users} /><Stat label="Organizations" value={s?.organizations} /><Stat label="Awaiting approval" value={s?.pending} /><Stat label="Verified credentials" value={s?.credentials} /></div>

      <Card id="orgs" title="Organization approvals" subtitle="Approve only organizations with a credible registration and an email on their own domain.">
        {orgs.map(i => <div key={i.id} className="border-t py-3 first:border-0">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div><b>{i.name}</b> <Badge t={i.status} /> <Badge t="pending">{KIND[i.org_type]}</Badge> {i.flag && <Badge t="Medium">{i.flag}</Badge>}
              <div className="text-xs text-slate-600">{i.website} · {i.official_email} · {i.accreditation}</div></div>
            <span className="flex gap-2">
              {i.status === 'pending' && <><button className="btn" onClick={() => go(i.id, 'approve')}>Approve</button><button className="btn-outline" onClick={() => go(i.id, 'reject')}>Reject</button></>}
              {i.status === 'approved' && <button className="btn-outline" onClick={() => go(i.id, 'suspend')}>Suspend</button>}
              {(i.status === 'suspended' || i.status === 'rejected') && <button className="btn" onClick={() => go(i.id, 'approve')}>Reinstate</button>}
              <button className="btn-outline" onClick={() => editOrg(i.id, i)}>Edit website</button>
            </span></div>
          {i.offerings.length > 0 && <div className="mt-2 flex flex-wrap gap-1.5">{i.offerings.map(x => (
            <button key={x.id} onClick={() => off.mutate({ url: `/admin/offerings/${x.id}/${x.approved ? 'revoke' : 'approve'}`, body: {} })}
              className={`rounded-full border px-2.5 py-1 text-xs ${x.approved ? 'border-brand bg-brand text-white' : 'border-amber-300 bg-amber-50 text-amber-800'}`}>{x.label} {x.approved ? '✓' : '(click to approve)'}</button>))}</div>}
        </div>)}
      </Card>

      <Card id="analytics" title="Workforce analytics" subtitle="Aggregated statistics only — no personal or credential-level data.">
        {an && <>
          <div className="grid gap-4 sm:grid-cols-3 mb-4"><Stat label="People on platform" value={an.totals.people} /><Stat label="Verified credentials" value={an.totals.verified_credentials} /><Stat label="Approved organizations" value={an.totals.organizations} /></div>
          <GovMap regions={an.regions} />
          <div className="mt-4 grid gap-5 lg:grid-cols-2">
            <div><h3 className="mb-2 font-semibold">Top skills</h3><div className="h-56"><ResponsiveContainer><BarChart data={an.skills} layout="vertical"><XAxis type="number" allowDecimals={false} /><YAxis type="category" dataKey="name" width={110} /><Tooltip /><Bar dataKey="count" fill="#008751" radius={[0, 6, 6, 0]} /></BarChart></ResponsiveContainer></div></div>
            <div><h3 className="mb-2 font-semibold">Talent by state</h3><div className="h-56"><ResponsiveContainer><PieChart><Pie data={an.regions} dataKey="count" nameKey="name" outerRadius={80} label>{an.regions.map((_, i) => <Cell key={i} fill={COLORS[i % 5]} />)}</Pie><Tooltip /><Legend /></PieChart></ResponsiveContainer></div></div>
            <div><h3 className="mb-2 font-semibold">Verified graduates by year</h3><div className="h-56"><ResponsiveContainer><LineChart data={an.education_trend}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="year" /><YAxis allowDecimals={false} /><Tooltip /><Line dataKey="count" stroke="#008751" strokeWidth={3} /></LineChart></ResponsiveContainer></div></div>
            <div><h3 className="mb-2 font-semibold">Industry demand index (illustrative)</h3><div className="h-56"><ResponsiveContainer><BarChart data={an.demand}><XAxis dataKey="industry" /><YAxis /><Tooltip /><Bar dataKey="index" fill="#006241" radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer></div></div>
          </div></>}
      </Card>
      <Card id="users" title="Users"><div className="max-h-72 overflow-auto"><table className="w-full text-left text-sm"><tbody>{users.map(u => <tr key={u.id} className="border-t"><td className="py-1.5">{u.name}</td><td>{u.email}</td><td><Badge>{u.role}</Badge></td></tr>)}</tbody></table></div></Card>
      <Card id="audit" title="Audit log"><div className="max-h-72 overflow-auto text-sm">{audit.map(a => <div key={a.id} className="border-t py-1.5"><b>{a.action}</b> <span className="text-slate-500">{a.detail} · user {a.actor ?? '–'} · {a.at.slice(0, 19).replace('T', ' ')}</span></div>)}</div></Card>
    </Shell>)
}
