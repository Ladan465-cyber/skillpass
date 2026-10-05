import { Routes, Route, Navigate } from 'react-router-dom'
import { useAuth } from './auth'
import Auth from './pages/Auth'
import Individual from './pages/Individual'
import Organization from './pages/Organization'
import Employer from './pages/Employer'
import Admin from './pages/Admin'
import { Verify, PublicProfile, Attest, ForgotPassword, ResetPassword } from './pages/Public'

function Guard({ role, children }) {
  const { user, ready } = useAuth()
  if (!ready) return null
  if (!user) return <Navigate to="/login" replace />
  return user.role === role ? children : <Navigate to={'/' + user.role} replace />
}
export default function App() {
  const { user } = useAuth()
  const roles = { individual: Individual, organization: Organization, employer: Employer, admin: Admin }
  return (
    <Routes>
      <Route path="/login" element={<Auth />} />
      <Route path="/register" element={<Auth register />} />
      <Route path="/verify/:code" element={<Verify />} />
      <Route path="/attest/:token" element={<Attest />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />
      <Route path="/reset-password/:token" element={<ResetPassword />} />
      <Route path="/p/:id" element={<PublicProfile />} />
      {Object.entries(roles).map(([r, C]) => <Route key={r} path={'/' + r} element={<Guard role={r}><C /></Guard>} />)}
      <Route path="*" element={<Navigate to={user ? '/' + user.role : '/login'} replace />} />
    </Routes>)
}
