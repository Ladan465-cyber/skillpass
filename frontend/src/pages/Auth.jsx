import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth'
import { useGet, errMsg, api } from '../api'
const DEMO = [['Individual', 'habib@skillpass.ng'], ['University', 'registrar@newgate.edu.ng'], ['Academy', 'academy@abujacode.ng'], ['Company', 'hr@company.ng'], ['Employer', 'recruit@company.ng'], ['Admin', 'admin@skillpass.ng']]
const ORG_LABEL = { institution: 'university, polytechnic, college of education, school of health, etc.', academy: 'training academy or bootcamp', company: 'company or employer that hires staff' }

export default function Auth({ register: isReg }) {
  const { login, register } = useAuth(), nav = useNavigate()
  const { data: quals = [] } = useGet('/meta/qualifications', isReg)
  const [f, setF] = useState({ role: 'individual', org_type: 'institution', offerings: [], email: '', password: '' }), [tag, setTag] = useState(''), [err, setErr] = useState('')
  const set = k => e => setF({ ...f, [k]: e.target.value })
  const toggleQual = q => setF({ ...f, offerings: f.offerings.includes(q) ? f.offerings.filter(x => x !== q) : [...f.offerings, q] })
  const addTag = () => { const t = tag.trim(); if (t && !f.offerings.includes(t)) setF({ ...f, offerings: [...f.offerings, t] }); setTag('') }
  const submit = async e => {
    e.preventDefault(); setErr('')
    try { const u = isReg ? await register(f) : await login(f.email, f.password); nav('/' + u.role) } catch (x) { setErr(errMsg(x)) }
  }
  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="relative flex flex-col justify-center overflow-hidden bg-gradient-to-br from-brand-dark via-brand to-[#00a862] p-10 text-white">
        <div className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-white/10 blur-2xl" />
        <div className="pointer-events-none absolute -bottom-24 left-10 h-64 w-64 rounded-full bg-white/10 blur-2xl" />
        <h1 className="relative text-5xl font-extrabold tracking-tight">SkillPass<br />Nigeria</h1>
        <p className="relative mt-4 max-w-md text-lg opacity-90">Trusted Credentials. Verified Skills. Better Opportunities.</p>
        <p className="relative mt-6 max-w-md text-sm opacity-75">Evidence, not claims: every qualification, certificate and role is checked against the issuing organization's own records, matched by ID — not just by name.</p>
      </div>
      <div className="flex items-center justify-center p-6">
        <form onSubmit={submit} className="glass w-full max-w-md space-y-3 rounded-2xl p-6">
          <h2 className="text-2xl font-bold text-brand-dark">{isReg ? 'Create your account' : 'Sign in'}</h2>
          {isReg && <>
            <select className="inp" value={f.role} onChange={set('role')}>
              <option value="individual">Individual</option><option value="organization">Organization (institution / academy / company)</option><option value="employer">Employer (recruiter)</option>
            </select>
            <input className="inp" placeholder="Full name" required onChange={set('name')} />
            {f.role === 'individual' && <input className="inp" placeholder="State (e.g. Lagos)" onChange={set('state')} />}
            {f.role === 'employer' && <input className="inp" placeholder="Company you recruit for" required onChange={set('company')} />}
            {f.role === 'organization' && <>
              <select className="inp" value={f.org_type} onChange={e => setF({ ...f, org_type: e.target.value, offerings: [] })}>
                <option value="institution">Educational institution</option><option value="academy">Training academy</option><option value="company">Company</option>
              </select>
              <p className="text-xs text-slate-500">{ORG_LABEL[f.org_type]}</p>
              <input className="inp" placeholder="Organization name" required onChange={set('org_name')} />
              <input className="inp" placeholder="Official website" onChange={set('website')} />
              <input className="inp" placeholder="Registration info (CAC or accreditation number)" onChange={set('accreditation')} />
              {f.org_type === 'institution' && <div>
                <p className="mb-1 text-xs font-semibold text-slate-600">Qualifications you award (admin will approve which of these you can issue):</p>
                <div className="flex flex-wrap gap-1.5">{quals.map(q => <button type="button" key={q} onClick={() => toggleQual(q)} className={`rounded-full border px-2.5 py-1 text-xs ${f.offerings.includes(q) ? 'border-brand bg-brand text-white' : 'border-emerald-300 bg-white'}`}>{q}</button>)}</div>
              </div>}
              {f.org_type === 'academy' && <div>
                <p className="mb-1 text-xs font-semibold text-slate-600">Course / certificate categories you teach:</p>
                <div className="flex gap-2"><input className="inp" placeholder="e.g. Data Analysis" value={tag} onChange={e => setTag(e.target.value)} onKeyDown={e => e.key === 'Enter' && (e.preventDefault(), addTag())} /><button type="button" className="btn-outline" onClick={addTag}>Add</button></div>
                <div className="mt-1.5 flex flex-wrap gap-1.5">{f.offerings.map(o => <span key={o} className="rounded-full bg-brand-light px-2.5 py-1 text-xs text-brand-dark">{o} <button type="button" className="ml-1 text-red-600" onClick={() => toggleQual(o)}>×</button></span>)}</div>
              </div>}
              {f.org_type === 'company' && <p className="rounded-lg bg-sky-50 p-2 text-xs text-sky-800">Companies don't need to list offerings. Once approved, you can confirm employees' experience and, if you wish, issue internal certificates.</p>}
            </>}
          </>}
          <input className="inp" type="email" placeholder={isReg && f.role !== 'individual' ? "Official email (your organization's own domain)" : 'Email'} required value={f.email} onChange={set('email')} />
          <input className="inp" type="password" placeholder="Password (8+ characters)" required value={f.password} onChange={set('password')} />
          {err && <p role="alert" className="text-sm text-red-600">{err}</p>}
          <button className="btn w-full">{isReg ? 'Create account' : 'Sign in'}</button>
          <p className="text-center text-sm">{isReg ? <Link className="text-brand-dark underline" to="/login">Already registered? Sign in</Link> : <><Link className="text-brand-dark underline" to="/register">New here? Create an account</Link> · <Link className="text-brand-dark underline" to="/forgot-password">Forgot password?</Link></>}</p>
          {!isReg && <div className="border-t pt-3"><p className="mb-2 text-xs text-slate-500">Demo accounts (password: Skillpass@2026)</p>
            <div className="flex flex-wrap gap-2">{DEMO.map(([l, e]) => <button type="button" key={e} className="rounded-full border border-emerald-300 px-3 py-1 text-xs hover:bg-brand-light" onClick={() => setF({ ...f, email: e, password: 'Skillpass@2026' })}>{l}</button>)}</div></div>}
        </form>
      </div>
    </div>)
}
