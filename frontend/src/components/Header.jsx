import { motion } from 'framer-motion'
import { Brain, Sparkles } from 'lucide-react'
import './Header.css'

function Header() {
  return (
    <motion.header 
      className="header"
      initial={{ opacity: 0, y: -20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5 }}
    >
      <div className="header-content">
        <div className="logo-section">
          <motion.div 
            className="logo-icon"
            animate={{ 
              rotate: [0, 360],
              scale: [1, 1.1, 1]
            }}
            transition={{ 
              duration: 20, 
              repeat: Infinity,
              ease: "linear" 
            }}
          >
            <Brain size={32} />
          </motion.div>
          <div className="logo-text">
            <h1>RAG ASISTENTE</h1>
            <p className="subtitle">Ingeniería de Prompts</p>
          </div>
        </div>

        <motion.div 
          className="status-indicator"
          animate={{ 
            boxShadow: [
              '0 0 20px rgba(0, 229, 255, 0.5)',
              '0 0 40px rgba(0, 229, 255, 0.8)',
              '0 0 20px rgba(0, 229, 255, 0.5)'
            ]
          }}
          transition={{ duration: 2, repeat: Infinity }}
        >
          <Sparkles size={16} />
          <span>Sistema Activo</span>
        </motion.div>
      </div>
      
      <div className="header-line"></div>
    </motion.header>
  )
}

export default Header
