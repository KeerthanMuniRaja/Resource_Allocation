import { useState } from 'react'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import ResourceManager from './views/ResourceManager'
import DeliveryLead from './views/DeliveryLead'
import CommercialTeam from './views/CommercialTeam'
import HRPlanning from './views/HRPlanning'
import EmployeeSelfService from './views/EmployeeSelfService'

const TABS = [
  { id: 'rm', label: 'Resource Manager', icon: '⚡', path: '/' },
  { id: 'dl', label: 'Delivery Lead', icon: '📊', path: '/delivery' },
  { id: 'ct', label: 'Commercial Team', icon: '🎯', path: '/commercial' },
  { id: 'hr', label: 'HR Planning', icon: '👥', path: '/hr' },
  { id: 'es', label: 'Employee Self-Service', icon: '👤', path: '/employee' },
]

export default function App() {
  const [activeTab, setActiveTab] = useState('rm')

  return (
    <BrowserRouter>
      <div className="app-container">
        {/* Top Navigation Bar */}
        <header className="top-nav">
          <div className="logo">
            <div className="logo-icon">J</div>
            <span className="logo-text">JMAN RMS</span>
          </div>
          <div className="nav-status">
            <span className="status-dot"></span>
            <span>System Online</span>
          </div>
        </header>

        {/* Tab Navigation */}
        <nav className="tab-nav">
          {TABS.map(tab => (
            <button
              key={tab.id}
              id={`tab-${tab.id}`}
              className={`tab-btn ${activeTab === tab.id ? 'active' : ''}`}
              onClick={() => {
                setActiveTab(tab.id)
                window.history.pushState(null, '', tab.path)
              }}
            >
              <span className="tab-icon">{tab.icon}</span>
              {tab.label}
            </button>
          ))}
        </nav>

        {/* Main Content */}
        <main className="main-content">
          <div className="view-enter" key={activeTab}>
            {activeTab === 'rm' && <ResourceManager />}
            {activeTab === 'dl' && <DeliveryLead />}
            {activeTab === 'ct' && <CommercialTeam />}
            {activeTab === 'hr' && <HRPlanning />}
            {activeTab === 'es' && <EmployeeSelfService />}
          </div>
        </main>
      </div>
    </BrowserRouter>
  )
}
