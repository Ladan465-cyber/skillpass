import axios from 'axios'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
export const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/+$/, '')
export const api = axios.create({ baseURL: API_URL })
api.interceptors.request.use(c => { const t = localStorage.getItem('sp_token'); if (t) c.headers.Authorization = `Bearer ${t}`; return c })
export const errMsg = e => e?.response?.data?.detail || e?.message || 'Something went wrong'
export const useGet = (path, enabled = true) => useQuery({ queryKey: [path], queryFn: () => api.get(path).then(r => r.data), enabled })
export const useAct = (invalidate = [], onDone) => {
  const qc = useQueryClient()
  return useMutation({
    // method defaults to POST — callers must pass method: 'delete' or 'patch' explicitly; never inferred from body,
    // since a POST with no body (e.g. an approve action) must not accidentally become a DELETE.
    mutationFn: ({ url, body, params, method = 'post' }) => {
      if (method === 'delete') return api.delete(url, { params }).then(r => r.data)
      if (method === 'patch') return api.patch(url, body, { params }).then(r => r.data)
      return api.post(url, body, { params }).then(r => r.data)
    },
    onSuccess: d => { invalidate.forEach(k => qc.invalidateQueries({ queryKey: [k] })); onDone?.(d) },
    onError: e => alert(errMsg(e))
  })
}
export const downloadFile = async (id, name) => {
  const r = await api.get('/files/' + id, { responseType: 'blob' })
  const a = document.createElement('a'); a.href = URL.createObjectURL(r.data); a.download = name; a.click(); URL.revokeObjectURL(a.href)
}
