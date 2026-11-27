import { NavLink, Outlet, Route, Routes } from 'react-router-dom'
import { BriefcaseBusiness, Home, Sparkles, Target } from 'lucide-react'
import HeroPage from './pages/HeroPage.jsx'
import ComingSoon from './pages/ComingSoon.jsx'
import NotFound from './pages/NotFound.jsx'
import ResumeBuilder from './features/resume/ResumeBuilder.jsx'
import OpportunitiesPage from './features/opportunities/OpportunitiesPage.jsx'

const navItems = [
  { to: '/', label: 'Home', icon: Home },
  { to: '/resume', label: 'Resume builder', icon: Sparkles },
  { to: '/opportunities', label: 'Opportunities', icon: BriefcaseBusiness },
]

function AppShell() {
  return (
    <div className="app-shell">
      <aside>
        <NavLink className="brand" to="/hero" aria-label="CareerOS home">
          <span>CO</span>
          <strong>Career<span>OS</span></strong>
        </NavLink>
        <p className="welcome">Your career workspace</p>
        <nav>
          {navItems.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} end={to === '/'}>
              <Icon size={18} />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-note">
          <Target size={18} />
          <p>Your resume draft stays in this browser.</p>
        </div>
        <div className="user-chip">
          <div className="avatar">CO</div>
          <div>
            <strong>Local workspace</strong>
            <small>Saved on this device</small>
          </div>
        </div>
      </aside>
      <div className="page">
        <header>
          <span className="date">CareerOS</span>
          <div className="header-actions">
            <span className="sync-label">Local drafts</span>
          </div>
        </header>
        <Outlet />
      </div>
    </div>
  )
}

function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route path="/" element={<HeroPage />} />
        <Route path="/hero" element={<HeroPage />} />
        <Route path="/resume" element={<ResumeBuilder />} />
        <Route path="/ats" element={<ComingSoon moduleId="ats" />} />
        <Route path="/opportunities" element={<OpportunitiesPage />} />
        <Route path="/interview" element={<ComingSoon moduleId="interview" />} />
        <Route path="/interview/:sessionId" element={<ComingSoon moduleId="interview" />} />
        <Route path="/tests" element={<ComingSoon moduleId="tests" />} />
        <Route path="/mentorship" element={<ComingSoon moduleId="mentorship" />} />
        <Route path="/explore" element={<ComingSoon moduleId="explore" />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}

export default App
