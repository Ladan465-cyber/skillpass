import { createContext, useContext, useEffect, useState } from 'react'
import { api } from './api'
const Ctx = createContext()
export const useAuth = () => useContext(Ctx)
export function AuthProvider({ children }) {
  const [user, setUser] = useState(null), [ready, setReady] = useState(false)
  useEffect(() => {
    if (!localStorage.getItem('sp_token')) { setReady(true); return }
    api.get('/auth/me').then(r => setUser(r.data)).catch(() => localStorage.removeItem('sp_token')).finally(() => setReady(true))
  }, [])
  const login = async (email, password) => {
    const { data } = await api.post('/auth/login', new URLSearchParams({ username: email, password }))
    localStorage.setItem('sp_token', data.access_token); setUser(data.user); return data.user
  }
  const register = async b => { await api.post('/auth/register', b); return login(b.email, b.password) }
  const logout = () => { localStorage.removeItem('sp_token'); setUser(null) }
  return <Ctx.Provider value={{ user, ready, login, register, logout }}>{children}</Ctx.Provider>
}
