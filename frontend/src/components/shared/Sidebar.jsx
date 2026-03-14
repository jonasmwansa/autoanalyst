import { Link } from 'react-router-dom'
import { useAuthStore } from '../../store/authStore'

export default function Sidebar() {
  const logout = useAuthStore((s) => s.logout)

  return (
    <div className="w-64 bg-gray-900 text-white h-screen p-6 flex flex-col">
      <h1 className="text-xl font-bold mb-8">AutoAnalyst</h1>
      <nav className="flex-1 space-y-4">
        <Link to="/dashboard" className="block p-3 hover:bg-gray-800 rounded">Dashboard</Link>
        <Link to="/pipeline/new" className="block p-3 hover:bg-gray-800 rounded">New Pipeline</Link>
        <Link to="/connectors" className="block p-3 hover:bg-gray-800 rounded">Data Sources</Link>
        <Link to="/settings" className="block p-3 hover:bg-gray-800 rounded">Settings</Link>
      </nav>
      <button
        onClick={logout}
        className="w-full bg-red-600 p-3 rounded hover:bg-red-700 transition"
      >
        Logout
      </button>
    </div>
  )
}
