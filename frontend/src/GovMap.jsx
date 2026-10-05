import { STATES, normState } from './states'
const W = 520, H = 470
const X = lo => 20 + (lo - 2.6) / (14.8 - 2.6) * (W - 40)
const Y = la => H - 20 - (la - 4.2) / (13.95 - 4.2) * (H - 40)
export default function GovMap({ regions }) {
  const totals = {}; let other = 0
  regions.forEach(r => { const k = normState(r.name); if (k) totals[k] = (totals[k] || 0) + r.count; else other += r.count })
  const max = Math.max(1, ...Object.values(totals))
  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} className="mx-auto w-full max-w-xl" role="img" aria-label="Bubble map of talent by state">
        <rect width={W} height={H} rx="16" fill="#E8F5E9" />
        {STATES.map(([n, la, lo]) => {
          const c = totals[n] || 0
          return (
            <g key={n}>
              <circle cx={X(lo)} cy={Y(la)} r={c ? 7 + 24 * Math.sqrt(c / max) : 3} fill={c ? '#008751' : '#9ca3af'} fillOpacity={c ? 0.55 : 0.5} stroke={c ? '#006241' : 'none'}><title>{n}: {c} people</title></circle>
              {c > 0 && <text x={X(lo)} y={Y(la) + 4} textAnchor="middle" fontSize="11" fontWeight="700" fill="#1F2937">{n}</text>}
            </g>)
        })}
      </svg>
      <p className="mt-2 text-center text-xs text-slate-500">Bubble size shows the number of people per state (approximate positions){other > 0 && `; ${other} not matched to a state`}.</p>
    </div>)
}
