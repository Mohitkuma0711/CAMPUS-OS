import { ArrowRight, Sparkles } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import CareerHero3D from '../features/hero/CareerHero3D.jsx'

const destinations = {
  resume: '/resume',
  interview: '/interview',
  test: '/tests',
  mentorship: '/mentorship',
  match: '/opportunities',
}

export default function HeroPage() {
  const navigate = useNavigate()
  const goTo = (section) => navigate(destinations[section] || '/resume')

  return <main className="content"><section className="career-hero"><div className="hero-copy"><div className="eyebrow"><Sparkles size={15} /> Welcome to CareerOS</div><h1>Build your next<br /><em>career move.</em></h1><p>Shape your resume, practice the conversation, and turn your progress into opportunities.</p><div className="hero-actions"><button className="primary-button" onClick={() => goTo('resume')}>Start your resume <ArrowRight size={16} /></button><span>Your resume draft is saved locally in this browser.</span></div></div><CareerHero3D onSelect={goTo} /></section></main>
}
