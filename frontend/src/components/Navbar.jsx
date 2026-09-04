import { Link, useNavigate, useLocation } from 'react-router-dom'
import { Shield, Menu, X, LogOut, LayoutDashboard, Upload, Settings } from 'lucide-react'
import { useState } from 'react'
import { useAuth } from '../context/AuthContext'

export default function Navbar() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [menuOpen, setMenuOpen] = useState(false)

  const handleLogout = () => {
    logout()
    navigate('/')
    setMenuOpen(false)
  }

  const isActive = (path) => location.pathname === path

  return (
    <header className="bg-white border-b border-gray-200 sticky top-0 z-40">
      <div className="max-w-7xl mx-auto px-4 sm:px-6">
        <div className="flex items-center justify-between h-16">
          {/* Logo */}
          <Link to="/" className="flex items-center gap-2.5 group">
            <div className="w-8 h-8 bg-brand-600 rounded-lg flex items-center justify-center group-hover:bg-brand-700 transition-colors">
              <Shield className="w-4.5 h-4.5 text-white" strokeWidth={2.5} size={18} />
            </div>
            <span className="font-bold text-gray-900 text-lg tracking-tight">
              Doc<span className="text-brand-600">Guard</span>
            </span>
          </Link>

          {/* Desktop nav */}
          <nav className="hidden md:flex items-center gap-1">
            {user ? (
              <>
                <NavLink to="/dashboard" active={isActive('/dashboard')} icon={<LayoutDashboard size={16} />}>
                  Dashboard
                </NavLink>
                <NavLink to="/upload" active={isActive('/upload')} icon={<Upload size={16} />}>
                  Verify Document
                </NavLink>
                {user.role === 'admin' && (
                  <NavLink to="/admin" active={isActive('/admin')} icon={<Settings size={16} />}>
                    Admin
                  </NavLink>
                )}
                <div className="ml-2 pl-2 border-l border-gray-200 flex items-center gap-3">
                  <span className="text-sm text-gray-600 font-medium">{user.name}</span>
                  <button
                    onClick={handleLogout}
                    className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-red-600 transition-colors px-2 py-1.5 rounded-md hover:bg-red-50"
                  >
                    <LogOut size={15} />
                    Sign out
                  </button>
                </div>
              </>
            ) : (
              <>
                <Link to="/login" className="text-sm font-medium text-gray-600 hover:text-gray-900 px-3 py-2 rounded-md transition-colors">
                  Sign in
                </Link>
                <Link to="/register" className="btn-primary text-sm py-2 px-4">
                  Get started
                </Link>
              </>
            )}
          </nav>

          {/* Mobile menu button */}
          <button
            className="md:hidden p-2 rounded-md text-gray-500 hover:bg-gray-100 transition-colors"
            onClick={() => setMenuOpen(!menuOpen)}
          >
            {menuOpen ? <X size={20} /> : <Menu size={20} />}
          </button>
        </div>
      </div>

      {/* Mobile menu */}
      {menuOpen && (
        <div className="md:hidden border-t border-gray-100 bg-white px-4 py-3 space-y-1 animate-fade-in">
          {user ? (
            <>
              <MobileNavLink to="/dashboard" onClick={() => setMenuOpen(false)}>Dashboard</MobileNavLink>
              <MobileNavLink to="/upload" onClick={() => setMenuOpen(false)}>Verify Document</MobileNavLink>
              {user.role === 'admin' && (
                <MobileNavLink to="/admin" onClick={() => setMenuOpen(false)}>Admin</MobileNavLink>
              )}
              <button
                onClick={handleLogout}
                className="w-full text-left px-3 py-2 text-sm text-red-600 rounded-md hover:bg-red-50 transition-colors"
              >
                Sign out
              </button>
            </>
          ) : (
            <>
              <MobileNavLink to="/login" onClick={() => setMenuOpen(false)}>Sign in</MobileNavLink>
              <MobileNavLink to="/register" onClick={() => setMenuOpen(false)}>Get started</MobileNavLink>
            </>
          )}
        </div>
      )}
    </header>
  )
}

function NavLink({ to, active, icon, children }) {
  return (
    <Link
      to={to}
      className={`flex items-center gap-1.5 px-3 py-2 rounded-md text-sm font-medium transition-colors ${
        active
          ? 'bg-brand-50 text-brand-700'
          : 'text-gray-600 hover:text-gray-900 hover:bg-gray-100'
      }`}
    >
      {icon}
      {children}
    </Link>
  )
}

function MobileNavLink({ to, children, onClick }) {
  return (
    <Link
      to={to}
      onClick={onClick}
      className="block px-3 py-2 text-sm font-medium text-gray-700 rounded-md hover:bg-gray-100 transition-colors"
    >
      {children}
    </Link>
  )
}
